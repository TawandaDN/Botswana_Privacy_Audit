import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from generate_data import build_database
from pii_audit import run_audit


def test_each_seeded_violation_fires(tmp_path):
    db = tmp_path / "privacy_ops.db"
    output = tmp_path / "audit_findings.csv"
    build_database(db)
    _, rows = run_audit(db, output)
    types = {row["finding_type"] for row in rows}
    expected = {
        "overdue_retention", "unencrypted_omang", "unencrypted_biometric",
        "missing_consent", "processing_after_withdrawal", "cross_border_without_dpa",
    }
    assert expected <= types
    assert len(rows) >= 15
    with output.open(newline="") as f:
        assert len(list(csv.DictReader(f))) == len(rows)


def test_seeded_counts(tmp_path):
    db = tmp_path / "privacy_ops.db"
    build_database(db)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM customers WHERE date(retention_expiry) < date('now') AND deletion_status='active'").fetchone()[0] >= 5
        assert conn.execute("SELECT COUNT(*) FROM customers WHERE omang_encrypted=0").fetchone()[0] >= 3
        assert conn.execute("SELECT COUNT(*) FROM customers WHERE biometric_encrypted=0").fetchone()[0] >= 2
