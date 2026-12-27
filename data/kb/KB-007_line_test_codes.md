---
id: KB-007
title: Line test result codes
version: 3
status: current
effective_date: 2025-11-01
owner: Network Operations
---
# Line test result codes

| Code | Meaning | Action |
|---|---|---|
| SYNC_OK | Line is healthy | Troubleshoot router and Wi-Fi (KB-012). No engineer yet. |
| NO_SYNC_AREA | No sync and an area outage is active | Handle as outage (KB-004). |
| LINE_FAULT_ATTEN | High signal loss on the line | Confirmed line fault. Book an engineer (KB-003, KB-013). |
| INTERMITTENT | Line drops repeatedly | Confirmed line fault. Book an engineer. |
| TEST_UNAVAILABLE | Test could not run | Retry once, then raise a P3 ticket for Tier 2. |
