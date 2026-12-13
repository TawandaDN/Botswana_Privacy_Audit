"""Run reproducible privacy control checks against privacy_ops.db."""
from __future__ import annotations

import argparse
import csv
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "privacy_ops.db"
DEFAULT_OUTPUT = ROOT / "outputs" / "audit_findings.csv"

RULES = [
    {"id": "RET-001", "sql": "SELECT customer_id, retention_expiry FROM customers WHERE date(retention_expiry) < date('now') AND deletion_status = 'active'", "severity": "high", "finding_type": "overdue_retention", "act_reference": "s.23 (verified)"},
    {"id": "SEC-001", "sql": "SELECT customer_id, omang_number FROM customers WHERE omang_number IS NOT NULL AND omang_encrypted = 0", "severity": "critical", "finding_type": "unencrypted_omang", "act_reference": "s.62 (verified)"},
    {"id": "SEC-002", "sql": "SELECT customer_id, biometric_template FROM customers WHERE biometric_template IS NOT NULL AND biometric_encrypted = 0", "severity": "critical", "finding_type": "unencrypted_biometric", "act_reference": "s.62 (verified)"},
    {"id": "LAW-001", "sql": "SELECT c.customer_id, c.lawful_basis FROM customers c WHERE c.lawful_basis = 'consent' AND NOT EXISTS (SELECT 1 FROM consent_record r WHERE r.customer_id = c.customer_id AND r.status = 'granted')", "severity": "high", "finding_type": "missing_consent", "act_reference": "s.26 (verified)"},
    {"id": "CON-001", "sql": "SELECT DISTINCT c.customer_id, r.withdrawn_at FROM customers c JOIN consent_record r ON r.customer_id = c.customer_id JOIN wallet_account w ON w.customer_id = c.customer_id JOIN txn t ON t.wallet_id = w.wallet_id WHERE r.status = 'withdrawn' AND datetime(t.txn_at) > datetime(r.withdrawn_at)", "severity": "critical", "finding_type": "processing_after_withdrawal", "act_reference": "s.28 (verified)"},
    {"id": "XFR-001", "sql": "SELECT x.transfer_id, x.vendor_id FROM cross_border_transfer x JOIN vendor v ON v.vendor_id = x.vendor_id WHERE x.status = 'active' AND v.hosting_country <> 'BW' AND v.dpa_signed = 0", "severity": "high", "finding_type": "cross_border_without_dpa", "act_reference": "s.56; s.74 (verified)"},
]


def run_audit(db_path: Path = DEFAULT_DB, output_path: Path = DEFAULT_OUTPUT) -> tuple[str, list[dict]]:
    run_id = uuid.uuid4().hex[:12]
    detected_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("DELETE FROM compliance_audit_finding")
    rows: list[dict] = []
    for rule in RULES:
        for result in conn.execute(rule["sql"]).fetchall():
            subject_id = int(result[0])
            description = f"{rule['finding_type'].replace('_', ' ').title()} detected for synthetic record {subject_id}."
            subject_table = "cross_border_transfer" if rule["finding_type"] == "cross_border_without_dpa" else "customers"
            row = {
                "run_id": run_id, "rule_id": rule["id"], "finding_type": rule["finding_type"],
                "severity": rule["severity"], "subject_table": subject_table, "subject_id": subject_id,
                "description": description, "act_reference": rule["act_reference"],
                "detected_at": detected_at, "status": "open",
            }
            rows.append(row)
            conn.execute("""INSERT INTO compliance_audit_finding
                (run_id, rule_id, finding_type, severity, subject_table, subject_id, description, act_reference, detected_at, status)
                VALUES (:run_id,:rule_id,:finding_type,:severity,:subject_table,:subject_id,:description,:act_reference,:detected_at,:status)""", row)
    conn.commit()
    conn.close()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["run_id"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Audit run {run_id}: {len(rows)} findings")
    for severity in ("critical", "high", "medium", "low"):
        print(f"  {severity:8} {sum(r['severity'] == severity for r in rows):>3}")
    return run_id, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    run_audit(args.db, args.output)
