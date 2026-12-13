"""Run reproducible privacy control checks against privacy_ops.db."""
from __future__ import annotations

import argparse
import csv
import os
import shutil
import sqlite3
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "privacy_ops.db"
DEFAULT_OUTPUT = ROOT / "outputs" / "audit_findings.csv"
CSV_FIELDS = ["run_id", "rule_id", "finding_type", "severity", "subject_table", "subject_id", "description", "act_reference", "detected_at", "status"]

RULES = [
    {"id": "RET-001", "sql": "SELECT customer_id, retention_expiry FROM customers WHERE date(retention_expiry) < date('now') AND deletion_status = 'active'", "severity": "high", "finding_type": "overdue_retention", "act_reference": "s.23 (heading verified)"},
    {"id": "SEC-001", "sql": "SELECT customer_id, omang_number FROM customers WHERE omang_number IS NOT NULL AND omang_encrypted = 0", "severity": "critical", "finding_type": "unencrypted_omang", "act_reference": "s.62 (heading verified)"},
    {"id": "SEC-002", "sql": "SELECT customer_id, biometric_template FROM customers WHERE biometric_template IS NOT NULL AND biometric_encrypted = 0", "severity": "critical", "finding_type": "unencrypted_biometric", "act_reference": "s.62 (heading verified)"},
    {"id": "LAW-001", "sql": "SELECT c.customer_id, c.lawful_basis FROM customers c WHERE c.lawful_basis = 'consent' AND NOT EXISTS (SELECT 1 FROM consent_record r WHERE r.customer_id = c.customer_id AND r.status = 'granted')", "severity": "high", "finding_type": "missing_consent", "act_reference": "s.26 (heading verified)"},
    {"id": "CON-001", "sql": """
        SELECT DISTINCT t.txn_id, c.customer_id
        FROM customers c
        JOIN wallet_account w ON w.customer_id = c.customer_id
        JOIN txn t ON t.wallet_id = w.wallet_id
        JOIN consent_record r ON r.customer_id = c.customer_id
            AND r.purpose = t.processing_purpose
            AND r.status = 'withdrawn'
        WHERE datetime(t.txn_at) > datetime(r.withdrawn_at)
          AND NOT EXISTS (
              SELECT 1 FROM consent_record later
              WHERE later.customer_id = r.customer_id
                AND later.purpose = r.purpose
                AND datetime(COALESCE(later.granted_at, later.withdrawn_at)) > datetime(r.withdrawn_at)
                AND datetime(COALESCE(later.granted_at, later.withdrawn_at)) <= datetime(t.txn_at)
          )
    """, "severity": "critical", "finding_type": "processing_after_withdrawal", "act_reference": "s.28 (heading verified)"},
    {"id": "XFR-001", "sql": "SELECT x.transfer_id, x.vendor_id FROM cross_border_transfer x JOIN vendor v ON v.vendor_id = x.vendor_id WHERE x.status = 'active' AND v.hosting_country <> 'BW' AND v.dpa_signed = 0", "severity": "high", "finding_type": "cross_border_without_dpa", "act_reference": "s.56; s.74 (heading verified)"},
]


def _assert_distinct_paths(db_path: Path, output_path: Path) -> None:
    db_resolved, output_resolved = db_path.resolve(), output_path.resolve()
    if db_resolved == output_resolved:
        raise ValueError("Database and CSV output must be different files")
    if db_path.exists() and output_path.exists() and os.path.samefile(db_path, output_path):
        raise ValueError("Database and CSV output must not refer to the same file")


def run_audit(db_path: Path = DEFAULT_DB, output_path: Path = DEFAULT_OUTPUT) -> tuple[str, list[dict]]:
    db_path, output_path = Path(db_path), Path(output_path)
    _assert_distinct_paths(db_path, output_path)
    run_id = uuid.uuid4().hex[:12]
    detected_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows: list[dict] = []
    try:
        conn.execute("BEGIN")
        for rule in RULES:
            for result in conn.execute(rule["sql"]).fetchall():
                subject_id = int(result[0])
                subject_table = "txn" if rule["finding_type"] == "processing_after_withdrawal" else ("cross_border_transfer" if rule["finding_type"] == "cross_border_without_dpa" else "customers")
                row = {
                    "run_id": run_id, "rule_id": rule["id"], "finding_type": rule["finding_type"],
                    "severity": rule["severity"], "subject_table": subject_table, "subject_id": subject_id,
                    "description": f"{rule['finding_type'].replace('_', ' ').title()} detected for synthetic record {subject_id}.",
                    "act_reference": rule["act_reference"], "detected_at": detected_at, "status": "open",
                }
                rows.append(row)
        conn.execute("INSERT INTO audit_run (run_id, detected_at, completed_at, finding_count, status) VALUES (?,?,?,?,?)", (run_id, detected_at, detected_at, len(rows), "completed"))
        conn.executemany("""INSERT INTO compliance_audit_finding
            (run_id, rule_id, finding_type, severity, subject_table, subject_id, description, act_reference, detected_at, status)
            VALUES (:run_id,:rule_id,:finding_type,:severity,:subject_table,:subject_id,:description,:act_reference,:detected_at,:status)""", rows)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(prefix=f".{output_path.stem}.", suffix=".tmp", dir=output_path.parent)
        os.close(fd)
        temp_output = Path(temp_name)
        backup_output = output_path.with_name(f".{output_path.name}.bak")
        had_previous_output = output_path.exists()
        try:
            with temp_output.open("w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
                writer.writeheader()
                writer.writerows(rows)
            if had_previous_output:
                shutil.copy2(output_path, backup_output)
            os.replace(temp_output, output_path)
            conn.commit()
            backup_output.unlink(missing_ok=True)
        except Exception:
            conn.rollback()
            temp_output.unlink(missing_ok=True)
            if had_previous_output and backup_output.exists():
                os.replace(backup_output, output_path)
            elif not had_previous_output:
                output_path.unlink(missing_ok=True)
            backup_output.unlink(missing_ok=True)
            raise
    finally:
        conn.close()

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
