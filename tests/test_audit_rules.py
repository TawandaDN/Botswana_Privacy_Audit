import csv
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from generate_data import AS_OF, SCHEMA, build_database
from pii_audit import CSV_FIELDS, run_audit


def test_each_seeded_violation_fires(tmp_path):
    db = tmp_path / "privacy_ops.db"
    output = tmp_path / "audit_findings.csv"
    build_database(db)
    _, rows = run_audit(db, output)
    types = {row["finding_type"] for row in rows}
    expected = {"overdue_retention", "unencrypted_omang", "unencrypted_biometric", "missing_consent", "processing_after_withdrawal", "cross_border_without_dpa"}
    assert expected <= types
    assert len(rows) >= 15
    with output.open(newline="") as f:
        assert len(list(csv.DictReader(f))) == len(rows)


def test_consent_purpose_and_regrant_edges(tmp_path):
    db = tmp_path / "privacy_ops.db"
    output = tmp_path / "audit_findings.csv"
    build_database(db)
    _, rows = run_audit(db, output)
    flagged = {row["subject_id"] for row in rows if row["finding_type"] == "processing_after_withdrawal"}
    assert flagged == {100}  # same purpose during withdrawal only


def test_regrant_allows_later_same_purpose_activity(tmp_path):
    db = tmp_path / "privacy_ops.db"
    output = tmp_path / "audit_findings.csv"
    build_database(db)
    with sqlite3.connect(db) as conn:
        conn.execute("DELETE FROM txn WHERE txn_id IN (100, 101, 102)")
        conn.executemany(
            "INSERT INTO txn VALUES (?,?,?,?,?,?)",
            [
                (200, 9, "cash_out", 10.0, "2026-12-05", "marketing analytics"),
                (201, 9, "cash_out", 10.0, "2026-12-10", "marketing analytics"),
                (202, 9, "cash_out", 10.0, "2026-12-10", "wallet operations"),
            ],
        )
        conn.commit()
    _, rows = run_audit(db, output)
    flagged = {row["subject_id"] for row in rows if row["finding_type"] == "processing_after_withdrawal"}
    assert flagged == {200}


def test_seeded_counts_and_fixed_as_of_date(tmp_path):
    db1, db2 = tmp_path / "one.db", tmp_path / "two.db"
    build_database(db1); build_database(db2)
    with sqlite3.connect(db1) as c1, sqlite3.connect(db2) as c2:
        assert c1.execute("SELECT retention_expiry FROM customers WHERE customer_id=1").fetchone() == c2.execute("SELECT retention_expiry FROM customers WHERE customer_id=1").fetchone()
        assert c1.execute("SELECT retention_expiry FROM customers WHERE customer_id=1").fetchone()[0] == "2026-11-12"
        assert c1.execute("SELECT COUNT(*) FROM customers WHERE date(retention_expiry) < date('now') AND deletion_status='active'").fetchone()[0] >= 5
        assert c1.execute("SELECT COUNT(*) FROM customers WHERE omang_encrypted=0").fetchone()[0] >= 3
        assert c1.execute("SELECT COUNT(*) FROM customers WHERE biometric_encrypted=0").fetchone()[0] >= 2
    assert AS_OF.isoformat() == "2026-12-13"


def test_audit_history_is_preserved(tmp_path):
    db, output = tmp_path / "privacy_ops.db", tmp_path / "findings.csv"
    build_database(db)
    first, _ = run_audit(db, output)
    second, _ = run_audit(db, output)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM audit_run").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM compliance_audit_finding WHERE run_id=?", (first,)).fetchone()[0] > 0
        assert conn.execute("SELECT COUNT(*) FROM compliance_audit_finding WHERE run_id=?", (second,)).fetchone()[0] > 0


def test_audit_log_retains_disposition_across_reruns(tmp_path):
    db, output = tmp_path / "privacy_ops.db", tmp_path / "findings.csv"
    build_database(db)
    first, _ = run_audit(db, output)
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE compliance_audit_finding SET status='accepted' WHERE run_id=? AND finding_type='unencrypted_omang'", (first,))
        conn.commit()
    second, _ = run_audit(db, output)
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM compliance_audit_finding WHERE run_id=? AND status='accepted'", (first,)).fetchone()[0] == 3
        assert conn.execute("SELECT COUNT(*) FROM compliance_audit_finding WHERE run_id=? AND status='open'", (second,)).fetchone()[0] > 0


def test_safe_file_handling(tmp_path):
    db = tmp_path / "privacy_ops.db"
    build_database(db)
    with pytest.raises(ValueError):
        run_audit(db, db)
    with pytest.raises(FileExistsError):
        build_database(db)
    with pytest.raises(ValueError):
        build_database(SCHEMA)


def test_empty_audit_has_stable_csv_header(tmp_path):
    db, output = tmp_path / "empty.db", tmp_path / "empty.csv"
    conn = sqlite3.connect(db)
    conn.executescript(SCHEMA.read_text())
    conn.close()
    _, rows = run_audit(db, output)
    assert rows == []
    with output.open(newline="") as f:
        reader = csv.reader(f)
        assert next(reader) == CSV_FIELDS
        assert list(reader) == []
