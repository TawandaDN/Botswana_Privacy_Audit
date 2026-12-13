"""Generate a deterministic, synthetic Botswana mobile-wallet dataset."""
from __future__ import annotations

import argparse
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schema" / "simulated_business_schema.sql"
DEFAULT_DB = ROOT / "privacy_ops.db"
SEED = 20241213


def iso(days_from_today: int) -> str:
    return (date.today() + timedelta(days=days_from_today)).isoformat()


def synthetic_omang(i: int) -> str:
    # Deliberately synthetic, reproducible 9-digit identifiers. The 5th digit is 1 or 2.
    sex_digit = "1" if i % 2 else "2"
    return f"88{i:03d}{sex_digit}{i:03d}"[:9]


def build_database(db_path: Path = DEFAULT_DB) -> None:
    random.seed(SEED)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA.read_text())

    customers = []
    for i in range(1, 15):
        customers.append((
            i,
            synthetic_omang(i),
            0 if i in {2, 3, 4} else 1,
            f"synthetic-biometric-template-{i:02d}" if i in {5, 6} else None,
            0 if i in {5, 6} else 1,
            "consent" if i in {7, 8, 9} else ("contract" if i % 3 else "legitimate_interest"),
            iso(-30 - i) if i <= 6 else iso(90),
            "active",
            iso(-365 + i),
        ))
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?,?,?,?)", customers)

    consents = [
        (1, 7, "granted", iso(-120), None, "wallet onboarding"),
        (2, 9, "withdrawn", iso(-90), iso(-10), "marketing analytics"),
    ]
    conn.executemany("INSERT INTO consent_record VALUES (?,?,?,?,?,?)", consents)

    conn.executemany("INSERT INTO wallet_account VALUES (?,?,?,?)", [
        (i, i, "active", iso(-300 + i)) for i in range(1, 15)
    ])
    txns = [(i, i, "cash_in", float(100 + i * 25), iso(-i)) for i in range(1, 15)]
    # Customer 9 has activity after consent withdrawal.
    txns.append((100, 9, "cash_out", 250.0, iso(-2)))
    conn.executemany("INSERT INTO txn VALUES (?,?,?,?,?)", txns)

    conn.executemany("INSERT INTO loan VALUES (?,?,?,?,?)", [
        (i, i, "open" if i % 2 else "closed", float(500 + i * 50), iso(-180 + i))
        for i in range(1, 8)
    ])
    conn.executemany("INSERT INTO vendor VALUES (?,?,?,?)", [
        (1, "Synthetic Vendor 01", "BW", 1),
        (2, "Synthetic Vendor 02", "ZA", 0),
        (3, "Synthetic Vendor 03", "GB", 1),
    ])
    conn.executemany("INSERT INTO cross_border_transfer VALUES (?,?,?,?,?)", [
        (1, 2, "cloud hosting", "active", iso(-60)),
        (2, 3, "fraud analytics", "closed", iso(-120)),
    ])
    conn.executemany("INSERT INTO retention_policy VALUES (?,?,?,?)", [
        (1, "customer identity", 365, "Synthetic DPO"),
        (2, "transaction records", 2555, "Synthetic Operations"),
    ])
    conn.commit()
    conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args()
    build_database(args.db)
    print(f"Generated synthetic database: {args.db}")
