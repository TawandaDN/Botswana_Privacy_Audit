from pathlib import Path
import sys
import sqlite3
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from generate_data import build_database
from pii_audit import run_audit

DB_PATH = ROOT / "privacy_ops.db"
OUTPUT_PATH = ROOT / "outputs" / "audit_findings.csv"
DISCLAIMER = "Educational portfolio using synthetic data only. Not legal advice. IDPC guidance pending."

st.set_page_config(page_title="Privacy Ops Audit", page_icon="◈", layout="wide")
st.markdown("""
<style>
[data-testid="stAppViewContainer"] { background: #f5f7fb; }
.block-container { padding-top: 2rem; max-width: 1280px; }
.hero { background: linear-gradient(115deg,#102a43,#1d4e89); color:white; padding: 1.4rem 1.8rem; border-radius: 16px; margin-bottom: 1.2rem; }
.hero h1 { margin:0; font-size:2.1rem; } .hero p { margin:.35rem 0 0; color:#d9e8f5; }
.kpi { background:white; border:1px solid #e4e9f0; border-radius:14px; padding:1rem 1.1rem; box-shadow:0 3px 12px rgba(16,42,67,.05); }
.kpi-label { color:#627d98; font-size:.78rem; text-transform:uppercase; letter-spacing:.06em; } .kpi-value { color:#102a43; font-size:1.8rem; font-weight:700; margin-top:.2rem; }
</style>
""", unsafe_allow_html=True)


def ensure_demo_database() -> None:
    """Bootstrap the ignored synthetic DB for clean Streamlit Cloud checkouts."""
    if not DB_PATH.exists():
        build_database(DB_PATH)
    with sqlite3.connect(DB_PATH) as conn:
        run_count = conn.execute("SELECT COUNT(*) FROM audit_run").fetchone()[0]
    if run_count == 0:
        run_audit(DB_PATH, OUTPUT_PATH)


def db_signature(path: Path) -> str:
    stat = path.stat()
    return f"{stat.st_mtime_ns}:{stat.st_size}"


@st.cache_data

def load_latest_run(path: str, signature: str) -> str:
    with sqlite3.connect(path) as conn:
        return conn.execute("SELECT run_id FROM audit_run ORDER BY detected_at DESC LIMIT 1").fetchone()[0]


@st.cache_data

def load_findings(path: str, signature: str, run_id: str) -> pd.DataFrame:
    with sqlite3.connect(path) as conn:
        return pd.read_sql_query("""SELECT * FROM compliance_audit_finding
            WHERE run_id = ?
            ORDER BY CASE severity WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END, finding_id""", conn, params=(run_id,))


@st.cache_data

def load_kpis(path: str, signature: str, run_id: str) -> dict:
    with sqlite3.connect(path) as conn:
        return {
            "open": conn.execute("SELECT COUNT(*) FROM compliance_audit_finding WHERE run_id=? AND status='open'", (run_id,)).fetchone()[0],
            "critical": conn.execute("SELECT COUNT(*) FROM compliance_audit_finding WHERE run_id=? AND status='open' AND severity='critical'", (run_id,)).fetchone()[0],
            "overdue": conn.execute("SELECT COUNT(*) FROM customers WHERE date(retention_expiry) < date('now') AND deletion_status='active'").fetchone()[0],
            "xborder": conn.execute("SELECT COUNT(*) FROM cross_border_transfer x JOIN vendor v ON v.vendor_id=x.vendor_id WHERE x.status='active' AND v.hosting_country <> 'BW' AND v.dpa_signed=0").fetchone()[0],
        }


st.markdown('<div class="hero"><h1>Privacy Ops Audit</h1><p>Evidence-led control testing for a synthetic Botswana mobile-wallet dataset</p></div>', unsafe_allow_html=True)
try:
    ensure_demo_database()
except Exception as exc:
    st.error(f"Unable to bootstrap the synthetic audit database: {exc}")
    st.stop()

signature = db_signature(DB_PATH)
run_id = load_latest_run(str(DB_PATH), signature)
findings = load_findings(str(DB_PATH), signature, run_id)
kpis = load_kpis(str(DB_PATH), signature, run_id)
cols = st.columns(4)
for col, label, value in zip(cols, ["Open findings", "Critical findings", "Overdue retention", "Cross-border without DPA"], [kpis["open"], kpis["critical"], kpis["overdue"], kpis["xborder"]]):
    col.markdown(f'<div class="kpi"><div class="kpi-label">{label}</div><div class="kpi-value">{value}</div></div>', unsafe_allow_html=True)

st.caption(f"Latest audit run: `{run_id}`")
st.markdown("### Findings explorer")
selected = st.multiselect("Severity", ["critical", "high", "medium", "low"], default=["critical", "high", "medium", "low"])
filtered = findings[findings["severity"].isin(selected)]
st.download_button("Download findings CSV", filtered.to_csv(index=False).encode("utf-8"), "audit_findings.csv", "text/csv")
st.dataframe(filtered, use_container_width=True, hide_index=True, column_config={"description": st.column_config.TextColumn(width="large")})

left, right = st.columns(2)
with left:
    sev = filtered.groupby("severity", as_index=False).size().rename(columns={"size":"findings"})
    fig = px.bar(sev, x="severity", y="findings", color="severity", category_orders={"severity":["critical","high","medium","low"]}, color_discrete_map={"critical":"#c0392b","high":"#e67e22","medium":"#f1c40f","low":"#2e86ab"}, title="Findings by severity")
    fig.update_layout(showlegend=False, margin=dict(l=10,r=10,t=50,b=10), plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)
with right:
    ref = filtered.groupby("act_reference", as_index=False).size().rename(columns={"size":"findings"}).sort_values("findings")
    fig = px.bar(ref, x="findings", y="act_reference", orientation="h", color="findings", color_continuous_scale="Blues", title="Findings by Act reference")
    fig.update_layout(showlegend=False, margin=dict(l=10,r=10,t=50,b=10), plot_bgcolor="white", paper_bgcolor="white")
    st.plotly_chart(fig, use_container_width=True)

st.caption(DISCLAIMER)
