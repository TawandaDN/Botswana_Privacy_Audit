# Runbook

**Disclaimer:** Educational portfolio using synthetic data only. Not legal advice. IDPC guidance pending.

## Clean clone: three commands

From the repository root:

```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python scripts/generate_data.py && python scripts/pii_audit.py
streamlit run dashboard/app.py
```

The first command installs the free, open-source dependencies. The second creates the fixed-date synthetic `privacy_ops.db`, records a durable audit run, and atomically writes `outputs/audit_findings.csv`. The third opens the dashboard in a browser. Re-running the audit appends a new run and preserves prior findings.

To intentionally rebuild an existing demo database, use `python scripts/generate_data.py --force`. The generator refuses arbitrary existing destinations and refuses to treat the schema file as a database.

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
5. Deploy. On a clean hosted checkout, `dashboard/app.py` automatically generates the fixed-date synthetic SQLite database and runs the first audit before rendering.

The dashboard contains no secrets and uses only local SQLite plus synthetic data. Cloud storage is ephemeral, so the app is intended for demonstration rather than durable evidence retention; local audit runs remain available through the SQLite history table.
