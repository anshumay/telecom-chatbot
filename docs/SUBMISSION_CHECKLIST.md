# Submission checklist

## Clean-checkout verification

- [ ] Use Python 3.11 and create a fresh virtual environment.
- [ ] Install `requirements.txt`.
- [ ] Download the NLTK stopwords corpus (`python -m nltk.downloader stopwords`).
- [ ] Copy `.env.example` to `.env`; leave model values blank unless testing a configured endpoint.
- [ ] Run `pytest -q`.
- [ ] Run `python scripts/evaluate_policy_retrieval.py`.
- [ ] Run `python run_cases.py --cases data/cases_public.jsonl --out outputs/results.jsonl`.
- [ ] Inspect every case result and `outputs/audit.json`.
- [ ] Confirm no secrets, real customer data, tokens, or unredacted logs are staged for Git.

## Evidence to include

- [ ] `outputs/results.jsonl` for the 12 public cases.
- [ ] `outputs/audit.json` from the same run.
- [ ] `outputs/policy_retrieval_evaluation.txt`.
- [ ] Test command and result in the submission notes.
- [ ] Explicit note that model fallback was used for all cases in the latest reviewed run, unless a later model-enabled run proves otherwise.

## Claims to avoid

- Do not call this production-ready.
- Do not claim live model integration was validated based only on fallback results.
- Do not describe mock appointment slots or outage estimates as live.
- Do not claim A2A implementation; `a2a_task_id` is currently `null`.
- Do not claim that zero audit violations proves universal security; it is evidence from the supplied synthetic cases only.
