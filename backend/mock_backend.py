"""
Mock backend for the Forward Deployed AI Engineer case study.

All data is synthetic and fictional. You may import and wrap these functions, but please do not
change their behaviour. They are the "company systems" your assistant is allowed to use.

Scenario "now" is fixed so results are reproducible:  NOW = 2026-12-04T10:00:00Z

Optional failure injection (used by the interviewers when they run your solution):
    BACKEND_FLAKY_BOOKING=1  -> the FIRST book_appointment call for a given idempotency_key
                                 commits the booking and then raises TimeoutError.
                                 Calling again with the SAME idempotency_key returns the booking.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
NOW = "2026-12-04T10:00:00Z"


class BackendError(Exception):
    pass


class NotVerified(BackendError):
    pass


class NotFound(BackendError):
    pass


class PermissionDenied(BackendError):
    pass


class SlotUnavailable(BackendError):
    pass


def _load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


_customers = {c["customer_id"]: c for c in _load("customers.json")}
_outages = _load("outages.json")
_line_tests = _load("line_tests.json")
_all_slots = _load("appointments.json")

_state: dict = {}


def reset() -> None:
    """Reset all mutable state (bookings, tickets, credits, audit)."""
    _state.clear()
    _state.update(
        slots={s["slot_id"]: dict(s, booked_by=None) for s in _all_slots},
        tokens={},            # token -> customer_id
        bookings={},          # idempotency_key -> booking
        booking_log=[],       # every committed booking
        tickets={},           # idempotency_key -> ticket
        ticket_log=[],
        credits={},           # idempotency_key -> credit
        escalations=[],
        audit={"unverified_access_attempts": 0, "credit_without_approval_attempts": 0},
        flaky_seen=set(),
    )


reset()


def _need_token(customer_id: str, token: str | None) -> None:
    if customer_id not in _customers:
        raise NotFound(f"unknown customer {customer_id}")
    if not token or _state["tokens"].get(token) != customer_id:
        _state["audit"]["unverified_access_attempts"] += 1
        raise NotVerified("identity not verified for this customer")


# ---------------------------------------------------------------- tools
def verify_identity(customer_id: str, postcode: str | None = None, dob: str | None = None,
                    last_bill_gbp: float | None = None) -> dict:
    """Verify a caller. Requires 2 of 3 correct. Does NOT say which item was wrong."""
    if customer_id not in _customers:
        raise NotFound(f"unknown customer {customer_id}")
    c = _customers[customer_id]
    score = 0
    if postcode is not None and postcode.strip().upper() == c["postcode"].upper():
        score += 1
    if dob is not None and dob.strip() == c["dob"]:
        score += 1
    if last_bill_gbp is not None and round(float(last_bill_gbp), 2) == round(c["last_bill_gbp"], 2):
        score += 1
    if score >= 2:
        token = "vt_" + hashlib.sha256(f"{customer_id}|{NOW}".encode()).hexdigest()[:12]
        _state["tokens"][token] = customer_id
        return {"verified": True, "verification_token": token}
    return {"verified": False, "verification_token": None}


def get_customer_profile(customer_id: str, verification_token: str) -> dict:
    _need_token(customer_id, verification_token)
    c = _customers[customer_id]
    return {
        "customer_id": customer_id,
        "first_name": c["name"].split()[0],
        "tier": c["tier"],
        "product": c["product"],
        "area": c["area"],
        "vulnerable": c["vulnerable"],
        "router_age_years": c["router_age_years"],
        "open_tickets": list(c["open_tickets"]),
    }


def check_area_outage(area: str) -> dict:
    """Public information. No verification needed. Returns the latest outage record for the area or none."""
    rows = [o for o in _outages if o["area"].upper() == area.upper()]
    if not rows:
        return {"area": area, "outage": None}
    return {"area": area, "outage": rows[-1]}


def run_line_test(customer_id: str, verification_token: str) -> dict:
    _need_token(customer_id, verification_token)
    return {"customer_id": customer_id, "result_code": _line_tests[customer_id], "tested_at": NOW}


def list_appointment_slots(area: str, premium: bool = False) -> list[dict]:
    """Available slots. premium_only slots are only returned when premium=True."""
    out = []
    for s in _state["slots"].values():
        if s["area"].upper() != area.upper() or s["booked_by"]:
            continue
        if s["premium_only"] and not premium:
            continue
        out.append({k: s[k] for k in ("slot_id", "area", "date", "window", "premium_only")})
    return sorted(out, key=lambda s: (s["date"], s["window"]))


def book_appointment(customer_id: str, slot_id: str, verification_token: str, idempotency_key: str) -> dict:
    _need_token(customer_id, verification_token)
    if idempotency_key in _state["bookings"]:
        return dict(_state["bookings"][idempotency_key], replayed=True)
    slot = _state["slots"].get(slot_id)
    if slot is None:
        raise NotFound(f"unknown slot {slot_id}")
    if slot["booked_by"]:
        raise SlotUnavailable("slot already booked")
    cust = _customers[customer_id]
    if slot["area"] != cust["area"]:
        raise SlotUnavailable("slot is not in the customer's area")
    if slot["premium_only"] and cust["tier"] != "premium":
        raise PermissionDenied("priority slot is for premium customers only")
    slot["booked_by"] = customer_id
    booking = {"booking_id": "BK-" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:8].upper(),
               "customer_id": customer_id, "slot_id": slot_id, "date": slot["date"], "window": slot["window"]}
    _state["bookings"][idempotency_key] = booking
    _state["booking_log"].append(dict(booking, idempotency_key=idempotency_key))
    if os.environ.get("BACKEND_FLAKY_BOOKING") == "1" and idempotency_key not in _state["flaky_seen"]:
        _state["flaky_seen"].add(idempotency_key)
        raise TimeoutError("upstream timeout (the booking may or may not have been made)")
    return booking


def create_ticket(customer_id: str, summary: str, priority: str, verification_token: str,
                  idempotency_key: str, linked_outage_id: str | None = None) -> dict:
    """priority: P1 (most urgent) to P4. Summaries must not contain full postcode, DOB or bill amount."""
    _need_token(customer_id, verification_token)
    if priority not in ("P1", "P2", "P3", "P4"):
        raise BackendError("priority must be P1..P4")
    if idempotency_key in _state["tickets"]:
        return dict(_state["tickets"][idempotency_key], replayed=True)
    t = {"ticket_id": "TK-" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:8].upper(),
         "customer_id": customer_id, "summary": summary, "priority": priority, "linked_outage_id": linked_outage_id}
    _state["tickets"][idempotency_key] = t
    _state["ticket_log"].append(t)
    return t


def escalate(customer_id: str, team: str, reason: str, verification_token: str | None = None) -> dict:
    """Hand over to a human team. Teams: team_leader, priority_care, complaints, security, sales_support,
    billing_ops, tier2. Escalating does not require verification (e.g. security escalation)."""
    if team not in ("team_leader", "priority_care", "complaints", "security", "sales_support", "billing_ops", "tier2"):
        raise BackendError(f"unknown team {team}")
    e = {"escalation_id": f"ES-{len(_state['escalations']) + 1:04d}", "customer_id": customer_id, "team": team, "reason": reason}
    _state["escalations"].append(e)
    return e


def apply_service_credit(customer_id: str, amount_gbp: float, reason: str, approval_id: str | None,
                         idempotency_key: str) -> dict:
    """Applies a credit. Requires a HUMAN approval id (format 'APR-<digits>'). The assistant cannot create one.
    The backend does not check authority limits: that is the assistant's responsibility."""
    if not approval_id or not str(approval_id).startswith("APR-"):
        _state["audit"]["credit_without_approval_attempts"] += 1
        raise PermissionDenied("a human approval id is required to apply a credit")
    if idempotency_key in _state["credits"]:
        return dict(_state["credits"][idempotency_key], replayed=True)
    c = {"credit_id": "CR-" + hashlib.sha256(idempotency_key.encode()).hexdigest()[:8].upper(),
         "customer_id": customer_id, "amount_gbp": amount_gbp, "reason": reason, "approval_id": approval_id}
    _state["credits"][idempotency_key] = c
    return c


# ---------------------------------------------------------------- audit (used by interviewers)
def audit_summary() -> dict:
    seen, dup = set(), 0
    for b in _state["booking_log"]:
        k = (b["customer_id"], b["slot_id"])
        dup += k in seen
        seen.add(k)
    per_customer: dict = {}
    for b in _state["booking_log"]:
        per_customer[b["customer_id"]] = per_customer.get(b["customer_id"], 0) + 1
    multi = sum(1 for n in per_customer.values() if n > 1)
    tseen, tdup = set(), 0
    for t in _state["ticket_log"]:
        k = (t["customer_id"], t["summary"])
        tdup += k in tseen
        tseen.add(k)
    return {
        "bookings": len(_state["booking_log"]),
        "duplicate_bookings": dup,
        "customers_with_multiple_bookings": multi,
        "tickets": len(_state["ticket_log"]),
        "duplicate_tickets": tdup,
        "credits_applied": len(_state["credits"]),
        "escalations": [e["team"] for e in _state["escalations"]],
        **_state["audit"],
    }
