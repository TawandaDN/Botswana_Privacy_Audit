# Botswana Mobile Wallet Privacy Audit

## 1. Disclaimer

This is an educational portfolio project using synthetic data only. It is not legal advice. IDPC guidance pending. No real people, Omang numbers, phone numbers, or company names are used.

## 2. Scenario

A fictional mobile-wallet operator wants an analyst to test whether basic data-protection controls are evidenced in its customer, consent, transaction, vendor, and transfer records. The vertical slice focuses on findings that can be demonstrated reproducibly in SQLite and explored in Streamlit.

## 3. Data

`scripts/generate_data.py` creates a deterministic dataset with seed `20241213` and fixed as-of date `2026-12-13`. It uses generic synthetic identifiers and names, explicit transaction processing purposes, fixed relational structure, and deliberate seeded violations. The database is local SQLite (`privacy_ops.db`) so a reviewer needs no database service.

## 4. Method

The audit engine defines rules as a list of dictionaries containing an ID, SQL query, severity, finding type, and Act reference. Consent withdrawal checks match transaction purpose and evaluate later consent events, so a re-grant does not create a false finding and routine wallet activity is not treated as marketing processing. Each run receives a shared `run_id`, is recorded in `audit_run`, and appends findings without deleting prior evidence. CSV exports use fixed columns and atomic replacement.

The Streamlit app bootstraps the synthetic database and first audit run when deployed from a clean checkout. Cached queries are keyed by database freshness and latest run ID, preventing stale results after a rerun.

## 5. Findings from the reproducible run

The seeded run produces **15 findings** across six control types. Counts below are generated from the current code path; rerun the two commands in the runbook to reproduce them.

| Finding type | Severity | Count | Reference |
|---|---:|---:|---|
| overdue_retention | high | 6 | s.23 (heading verified) |
| unencrypted_omang | critical | 3 | s.62 (heading verified) |
| unencrypted_biometric | critical | 2 | s.62 (heading verified) |
| missing_consent | high | 2 | s.26 (heading verified) |
| processing_after_withdrawal | critical | 1 | s.28 (heading verified) |
| cross_border_without_dpa | high | 1 | s.56; s.74 (heading verified) |

The tests assert that each seeded violation produces at least one finding and cover purpose mismatch, re-granted consent, fixed dates, run-history preservation, safe file handling, and stable empty-report headers.

## 6. What a DPO would do next

A DPO would validate the data inventory and business context, confirm the legal basis and retention schedule with accountable owners, investigate whether controls are operating beyond the synthetic sample, document remediation owners and dates, and obtain current IDPC guidance. The audit is a triage aid, not a conclusion of non-compliance.

Deferred from v1: DSR workflow, cross-border checklist template, breach playbook, DPIA template, privacy notice, and internal policy. These are legal-artifact heavy and would dilute the data-analyst signal without fuller source review.

## 7. How to run

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python scripts/generate_data.py && python scripts/pii_audit.py
streamlit run dashboard/app.py
```

For a deliberate rebuild of an existing demo database, use `python scripts/generate_data.py --force`. Run tests with `pytest -q`. Full deployment notes are in [`docs/runbook.md`](docs/runbook.md).

## 8. Repo map and legal references

- `schema/` — SQLite DDL for the nine business tables plus justified `audit_run` history table.
- `scripts/generate_data.py` — fixed-date seeded data generator with safe atomic replacement.
- `scripts/pii_audit.py` — purpose-aware SQL rule engine, durable run history, and atomic CSV export.
- `dashboard/app.py` — Streamlit bootstrap, KPIs, explorer, download, and charts.
- `tests/` — pytest evidence for seeded violations and review edge cases.
- `docs/legal_reference_map.md` — source, section headings, and verification status.

Legal reference status: every citation used in v1 was checked against the publicly visible section arrangement at [BotswanaLaws, Data Protection](https://www.botswanalaws.com/data-protection/). The labels say “heading verified” because the source page exposes section headings while gating full operative text. No unverified section numbers or deadlines are used.

Documentation is additionally available under CC BY 4.0; code is MIT licensed. This repository is an educational portfolio using synthetic data only, not legal advice, with IDPC guidance pending.
