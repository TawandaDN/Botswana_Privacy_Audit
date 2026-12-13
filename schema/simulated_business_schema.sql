PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS compliance_audit_finding;
DROP TABLE IF EXISTS audit_run;
DROP TABLE IF EXISTS cross_border_transfer;
DROP TABLE IF EXISTS retention_policy;
DROP TABLE IF EXISTS loan;
DROP TABLE IF EXISTS txn;
DROP TABLE IF EXISTS consent_record;
DROP TABLE IF EXISTS wallet_account;
DROP TABLE IF EXISTS vendor;
DROP TABLE IF EXISTS customers;

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY,
    omang_number TEXT,
    omang_encrypted INTEGER NOT NULL DEFAULT 1 CHECK (omang_encrypted IN (0, 1)),
    biometric_template TEXT,
    biometric_encrypted INTEGER NOT NULL DEFAULT 1 CHECK (biometric_encrypted IN (0, 1)),
    lawful_basis TEXT NOT NULL CHECK (lawful_basis IN ('consent','contract','legal_obligation','vital_interest','public_task','legitimate_interest')),
    retention_expiry TEXT NOT NULL,
    deletion_status TEXT NOT NULL DEFAULT 'active' CHECK (deletion_status IN ('active','queued','deleted','blocked')),
    created_at TEXT NOT NULL
);

CREATE TABLE consent_record (
    consent_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL CHECK (status IN ('granted','withdrawn')),
    granted_at TEXT,
    withdrawn_at TEXT,
    purpose TEXT NOT NULL
);

CREATE TABLE wallet_account (
    wallet_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL CHECK (status IN ('active','suspended','closed')),
    opened_at TEXT NOT NULL
);

CREATE TABLE txn (
    txn_id INTEGER PRIMARY KEY,
    wallet_id INTEGER NOT NULL REFERENCES wallet_account(wallet_id),
    txn_type TEXT NOT NULL,
    amount_bwp REAL NOT NULL CHECK (amount_bwp >= 0),
    txn_at TEXT NOT NULL,
    processing_purpose TEXT NOT NULL
);

CREATE TABLE loan (
    loan_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL,
    principal_bwp REAL NOT NULL CHECK (principal_bwp >= 0),
    opened_at TEXT NOT NULL
);

CREATE TABLE vendor (
    vendor_id INTEGER PRIMARY KEY,
    vendor_name TEXT NOT NULL,
    hosting_country TEXT NOT NULL,
    dpa_signed INTEGER NOT NULL DEFAULT 0 CHECK (dpa_signed IN (0, 1))
);

CREATE TABLE cross_border_transfer (
    transfer_id INTEGER PRIMARY KEY,
    vendor_id INTEGER NOT NULL REFERENCES vendor(vendor_id),
    transfer_purpose TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active','closed')),
    started_at TEXT NOT NULL
);

CREATE TABLE retention_policy (
    policy_id INTEGER PRIMARY KEY,
    data_domain TEXT NOT NULL,
    retention_days INTEGER NOT NULL CHECK (retention_days > 0),
    owner TEXT NOT NULL
);

CREATE TABLE audit_run (
    run_id TEXT PRIMARY KEY,
    detected_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    finding_count INTEGER NOT NULL CHECK (finding_count >= 0),
    status TEXT NOT NULL CHECK (status IN ('completed','failed'))
);

CREATE TABLE compliance_audit_finding (
    finding_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL REFERENCES audit_run(run_id),
    rule_id TEXT NOT NULL,
    finding_type TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('critical','high','medium','low')),
    subject_table TEXT NOT NULL,
    subject_id INTEGER NOT NULL,
    description TEXT NOT NULL,
    act_reference TEXT NOT NULL,
    detected_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','accepted','remediated'))
);

CREATE INDEX idx_finding_run ON compliance_audit_finding(run_id);
CREATE INDEX idx_finding_severity ON compliance_audit_finding(severity);
CREATE INDEX idx_txn_wallet_time ON txn(wallet_id, txn_at);
CREATE INDEX idx_consent_customer_purpose_time ON consent_record(customer_id, purpose, granted_at, withdrawn_at);
