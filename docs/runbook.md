# Runbook

**Disclaimer:** Educational portfolio using synthetic data only. Not legal advice. IDPC guidance pending.

## Clean clone: three commands

From the repository root:

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python scripts/generate_data.py && python scripts/pii_audit.py
streamlit run dashboard/app.py
```

The first command installs the free, open-source dependencies. The second creates `privacy_ops.db`, runs the seeded audit, and writes `outputs/audit_findings.csv`. The third opens the dashboard in a browser.

## Tests

```bash
pytest -q
```

## Screenshot spot

Capture the dashboard after the second command. The first screen should show non-zero values for open findings, critical findings, overdue retention, and cross-border transfers without a DPA. The Findings Explorer table and the two charts are the key portfolio evidence.

## Streamlit Community Cloud

1. Push the repository to GitHub.
2. Create a new app at [Streamlit Community Cloud](https://streamlit.io/cloud).
3. Select the repository, branch, and `dashboard/app.py` as the main file.
4. Set Python dependencies from `requirements.txt`.
5. Because the database is intentionally ignored, add a bootstrap step in deployment documentation or commit a generated synthetic database only if the reviewer explicitly prefers it. The recommended v1 flow is to run the generator and audit before launching locally.

The dashboard contains no secrets and uses only local SQLite plus synthetic data.
