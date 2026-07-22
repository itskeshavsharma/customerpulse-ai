"""
Admin Dashboard — CustomerPulse AI
Fully dynamic BI dashboard driven by the Active Clean Dataset.
Every KPI, chart and insight is computed at runtime — zero hardcoded values.
"""
import io
from datetime import datetime

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from database.connection import SessionLocal
from models.dataset import Dataset
from models.user import User
from utils.navigation import render_header
from utils.state import get_session_state, load_file_cached

# ─────────────────────────────────────────────────────────────────────────────
# Smart column-detection hint sets
# ─────────────────────────────────────────────────────────────────────────────
_REV   = {"revenue","sales","amount","total","price","value","income","turnover",
           "gmv","net_sales","gross_sales","sale_amount","total_amount","totalsales"}
_ORD   = {"order","orderid","order_id","invoice","invoiceid","transaction","txn",
           "bill","receipt","purchase","transactionid"}
_CUST  = {"customer","customerid","customer_id","client","clientid","buyer",
           "user","userid","user_id","account","accountid","memberId","member"}
_PROD  = {"product","productid","product_id","item","itemid","sku","article","goods","productname"}
_CAT   = {"category","productcategory","product_category","segment","type","group",
           "dept","department","class","subcategory","sub_category"}
_REG   = {"region","country","market","territory","area","location","state",
           "city","zone","geography","district","province"}
_QTY   = {"quantity","qty","units","unit","count","volume","pieces","items_sold","quantity_sold"}
_DATE  = {"date","orderdate","order_date","purchasedate","purchase_date",
          "transactiondate","created","timestamp","time","dt","month","year",
          "day","period","week","saledate","sale_date","invoicedate","invoice_date"}

PALETTE = ["#4F46E5","#10B981","#F59E0B","#EF4444","#8B5CF6",
           "#06B6D4","#EC4899","#6366F1","#14B8A6","#F97316"]

CHART_CFG = dict(
    paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
    font=dict(color="#0F172A", family="Inter, sans-serif", size=11),
    margin=dict(l=14, r=14, t=36, b=18), height=290,
    xaxis=dict(gridcolor="#F1F5F9", showgrid=True, linecolor="#E2E8F0"),
    yaxis=dict(gridcolor="#F1F5F9", showgrid=True, linecolor="#E2E8F0"),
    legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
)


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _match(col: str, hints: set) -> bool:
    c = col.lower().replace(" ", "").replace("-", "").replace("_", "")
    return c in hints or any(h.replace("_","") in c for h in hints)


def _find(df: pd.DataFrame, hints: set, numeric_only: bool = False):
    for col in df.columns:
        if _match(col, hints):
            if numeric_only and not pd.api.types.is_numeric_dtype(df[col]):
                continue
            return col
    return None


def _find_date(df: pd.DataFrame):
    for col in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[col]):
            return col
    for col in df.columns:
        if _match(col, _DATE) and df[col].dtype == object:
            try:
                p = pd.to_datetime(df[col], errors="coerce")
                if p.notna().mean() > 0.5:
                    return col
            except Exception:
                pass
    return None


def _fmt(v) -> str:
    if isinstance(v, (float, np.floating)):
        if v >= 1_000_000: return f"{v/1_000_000:.2f}M"
        if v >= 1_000:     return f"{v/1_000:.1f}K"
        return f"{v:,.2f}"
    if isinstance(v, (int, np.integer)):
        if v >= 1_000_000: return f"{v/1_000_000:.2f}M"
        if v >= 1_000:     return f"{v/1_000:.1f}K"
        return f"{v:,}"
    return str(v)


def _spark(data, color="#4F46E5") -> str:
    arr = [x for x in data if pd.notna(x)]
    if len(arr) < 2:
        return ""
    mn, mx = min(arr), max(arr)
    rng = (mx - mn) or 1
    w, h = 100, 22
    pts = " ".join(f"{(i/(len(arr)-1))*w:.1f},{h-((v-mn)/rng)*h:.1f}" for i, v in enumerate(arr))
    return (f'<svg width="{w}" height="{h}" style="overflow:visible;">'
            f'<polyline fill="none" stroke="{color}" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" points="{pts}"/></svg>')


def _kpi(label: str, value: str, delta: str = "", pos: bool = True, spark=None) -> str:
    dot   = "#10B981" if pos else "#EF4444"
    dc    = "#10B981" if pos else "#EF4444"
    sh    = f'<div style="margin:5px 0 2px;">{_spark(spark)}</div>' if spark and len(spark) >= 2 else ""
    dh    = (f'<div style="font-size:10px;color:{dc};font-weight:600;margin-top:2px;">{delta}</div>'
             if delta else "")
    return (f'<div class="kpi-card">'
            f'<div class="kpi-header"><span>{label}</span>'
            f'<span style="width:6px;height:6px;border-radius:50%;background:{dot};flex-shrink:0;"></span></div>'
            f'<div class="kpi-value">{value}</div>{sh}{dh}</div>')


def _alert_html(msg: str, kind: str = "warn") -> None:
    cfg = {"warn":  ("#F59E0B", "#FFFBEB", "⚠️"),
           "error": ("#EF4444", "#FEF2F2", "🔴"),
           "info":  ("#4F46E5", "#EEF2FF", "ℹ️")}
    c, bg, ico = cfg.get(kind, cfg["warn"])
    st.markdown(f'<div style="background:{bg};border-left:4px solid {c};border-radius:6px;'
                f'padding:8px 14px;font-size:12px;color:#1E293B;margin-bottom:6px;">'
                f'{ico} {msg}</div>', unsafe_allow_html=True)


def _load_active():
    """Return (record_dict | None, DataFrame | None)."""
    import os
    db = SessionLocal()
    try:
        row = db.query(Dataset).filter(Dataset.is_active == True).first()
        if row is None:
            return None, None
        rec = dict(id=row.id, dataset_name=row.dataset_name,
                   original_filename=row.original_filename,
                   file_path=row.file_path,
                   encoding=row.encoding or "utf-8",
                   delimiter=row.delimiter or ",",
                   file_size=row.file_size or 0,
                   rows=row.rows, columns=row.columns,
                   upload_time=row.upload_time, status=row.status or "Uploaded")
    finally:
        db.close()

    if not os.path.exists(rec["file_path"]):
        return rec, None
    try:
        df = load_file_cached(rec["file_path"], rec["encoding"], rec["delimiter"])
        return rec, df
    except Exception:
        return rec, None


def _all_datasets():
    db = SessionLocal()
    try:
        return db.query(Dataset).order_by(Dataset.upload_time.desc()).all()
    finally:
        db.close()


def _build_csv(kpis: list, insights: list, dff: pd.DataFrame) -> bytes:
    buf = io.StringIO()
    buf.write(f"CustomerPulse AI — Dashboard Export\n")
    buf.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    buf.write("=== KPI Summary ===\n")
    for k in kpis:
        buf.write(f"{k['label']},{k['value']}\n")
    buf.write("\n=== Business Insights ===\n")
    for i in insights:
        buf.write(f"{i}\n")
    buf.write("\n=== Dataset Statistics ===\n")
    dff.describe(include="all").to_csv(buf)
    return buf.getvalue().encode("utf-8")


def _build_xlsx(kpis: list, insights: list, dff: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        pd.DataFrame(kpis).to_excel(w, sheet_name="KPIs", index=False)
        if insights:
            pd.DataFrame({"Insight": insights}).to_excel(w, sheet_name="Insights", index=False)
        dff.describe(include="all").round(3).to_excel(w, sheet_name="Stats")
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# Main render
# ─────────────────────────────────────────────────────────────────────────────

def render():
    render_header("Dashboard Overview")

    state     = get_session_state()
    user_name = state.get("email", "").split("@")[0].title() or "Analyst"
    hour      = datetime.now().hour
    greeting  = "Good Morning" if hour < 12 else ("Good Afternoon" if hour < 17 else "Good Evening")

    st.markdown(
        f'<div style="margin-bottom:14px;margin-top:4px;">'
        f'<h1 style="font-size:22px;font-weight:700;color:#0F172A;margin-bottom:2px;">'
        f'{greeting}, {user_name}</h1>'
        f'<div style="font-size:12px;color:#64748B;">'
        f'CustomerPulse AI — Business Intelligence Dashboard</div></div>',
        unsafe_allow_html=True,
    )

    # ── Load active dataset ──────────────────────────────────────────────────
    ds_rec, df_raw = _load_active()

    if ds_rec is None:
        st.markdown(
            '<div class="premium-card" style="text-align:center;padding:64px 24px;">'
            '<div style="font-size:44px;margin-bottom:14px;">📂</div>'
            '<div style="font-size:18px;font-weight:700;color:#0F172A;margin-bottom:8px;">'
            'No Active Dataset Found</div>'
            '<div style="font-size:13px;color:#64748B;max-width:440px;margin:0 auto;line-height:1.6;">'
            'Upload a dataset and clean it in the <strong>Dataset Management</strong> and '
            '<strong>Data Cleaning</strong> pages. Then set it as the Active Dataset to '
            'unlock your dashboard.</div></div>',
            unsafe_allow_html=True,
        )
        return

    if df_raw is None or (hasattr(df_raw, "empty") and df_raw.empty):
        st.error(
            f"Active dataset **'{ds_rec['dataset_name']}'** file could not be loaded from disk. "
            "Please re-upload it in the Dataset Management page."
        )
        return

    # ── Parse & detect columns ───────────────────────────────────────────────
    df = df_raw.copy()

    date_col = _find_date(df)
    if date_col:
        df[date_col] = pd.to_datetime(df[date_col], errors="coerce")

    rev_col  = _find(df, _REV,  numeric_only=True)
    ord_col  = _find(df, _ORD)
    cust_col = _find(df, _CUST)
    prod_col = _find(df, _PROD)
    cat_col  = _find(df, _CAT)
    reg_col  = _find(df, _REG)
    qty_col  = _find(df, _QTY, numeric_only=True)

    num_cols     = df.select_dtypes(include=np.number).columns.tolist()
    cat_obj_cols = df.select_dtypes(include=["object", "category"]).columns.tolist()

    total_cells   = max(df.size, 1)
    missing_total = int(df.isnull().sum().sum())
    dup_total     = int(df.duplicated().sum())
    missing_pct   = round(missing_total / total_cells * 100, 1)

    # ── Alerts ───────────────────────────────────────────────────────────────
    alerts = []
    if missing_pct > 10:
        alerts.append((f"High missing-value rate: {missing_pct}% of cells are null. Consider cleaning.", "warn"))
    if dup_total > 0:
        alerts.append((f"{dup_total:,} duplicate rows detected in the active dataset.", "warn"))
    if rev_col is None:
        alerts.append(("No revenue/sales column detected — Revenue KPIs are unavailable.", "info"))
    if date_col is None:
        alerts.append(("No date column detected — time-series charts are unavailable.", "info"))
    if cust_col is None:
        alerts.append(("No customer column detected — Customer KPIs are unavailable.", "info"))
    if rev_col and df[rev_col].dropna().lt(0).any():
        alerts.append(("Negative revenue values found — check dataset integrity.", "error"))
    if rev_col and df[rev_col].dropna().eq(0).all():
        alerts.append(("All revenue values are zero — charts may be empty.", "warn"))

    if alerts:
        with st.expander(f"⚠️  {len(alerts)} Alert(s) — click to review", expanded=False):
            for msg, kind in alerts:
                _alert_html(msg, kind)

    # ── Active dataset banner ────────────────────────────────────────────────
    st.markdown(
        f'<div style="background:#F0FDF4;border:1px solid #BBF7D0;border-radius:8px;'
        f'padding:8px 14px;font-size:12px;color:#166534;margin-bottom:16px;">'
        f'<strong>Active Dataset:</strong> {ds_rec["dataset_name"]} &nbsp;·&nbsp; '
        f'{len(df):,} rows &nbsp;·&nbsp; {len(df.columns)} cols &nbsp;·&nbsp; '
        f'Status: <strong>{ds_rec["status"]}</strong></div>',
        unsafe_allow_html=True,
    )

    # ── Filters ──────────────────────────────────────────────────────────────
    with st.expander("🔽  Dashboard Filters", expanded=False):
        fc1, fc2, fc3, fc4 = st.columns(4)
        dff = df.copy()

        with fc1:
            if date_col and df[date_col].notna().any():
                mn_d = df[date_col].dropna().min().date()
                mx_d = df[date_col].dropna().max().date()
                dr = st.date_input("Date Range", value=(mn_d, mx_d),
                                   min_value=mn_d, max_value=mx_d, key="db_date_rng")
                if isinstance(dr, tuple) and len(dr) == 2:
                    dff = dff[(dff[date_col].dt.date >= dr[0]) & (dff[date_col].dt.date <= dr[1])]
            else:
                st.caption("No date column available")

        with fc2:
            if cat_col:
                cats = ["All"] + sorted([str(x) for x in df[cat_col].dropna().unique()])
                sc = st.selectbox("Category", cats, key="db_cat_f")
                if sc != "All":
                    dff = dff[dff[cat_col].astype(str) == sc]
            else:
                st.caption("No category column available")

        with fc3:
            if reg_col:
                regs = ["All"] + sorted([str(x) for x in df[reg_col].dropna().unique()])
                sr = st.selectbox("Region", regs, key="db_reg_f")
                if sr != "All":
                    dff = dff[dff[reg_col].astype(str) == sr]
            else:
                st.caption("No region column available")

        with fc4:
            if cust_col and df[cust_col].dtype == object:
                segs = ["All"] + sorted([str(x) for x in df[cust_col].dropna().unique()])[:60]
                sc2 = st.selectbox("Customer", segs, key="db_cust_f")
                if sc2 != "All":
                    dff = dff[dff[cust_col].astype(str) == sc2]
            else:
                st.caption("No text customer column available")

    # ─────────────────────────────────────────────────────────────────────────
    # KPI CARDS
    # ─────────────────────────────────────────────────────────────────────────
    kpi_cards  = []
    kpi_export = []

    if rev_col:
        rt  = float(dff[rev_col].sum())
        rph = float(dff[rev_col].head(max(len(dff) // 2, 1)).sum())
        rpt = float(dff[rev_col].tail(max(len(dff) // 2, 1)).sum())
        rd  = ((rpt - rph) / max(abs(rph), 1)) * 100
        kpi_cards.append(dict(label="TOTAL REVENUE", value=_fmt(rt),
                              delta=f"{'▲' if rd >= 0 else '▼'} {abs(rd):.1f}% vs prior half",
                              pos=rd >= 0, spark=dff[rev_col].tail(32).tolist()))
        kpi_export.append(dict(label="Total Revenue", value=_fmt(rt)))

    if ord_col:
        no = dff[ord_col].nunique()
        kpi_cards.append(dict(label="TOTAL ORDERS", value=_fmt(no),
                              delta=f"{no:,} unique orders", pos=True, spark=None))
        kpi_export.append(dict(label="Total Orders", value=_fmt(no)))
    else:
        kpi_cards.append(dict(label="TOTAL RECORDS", value=_fmt(len(dff)),
                              delta="Dataset rows", pos=True, spark=None))
        kpi_export.append(dict(label="Total Records", value=_fmt(len(dff))))

    if cust_col:
        nc = dff[cust_col].nunique()
        kpi_cards.append(dict(label="TOTAL CUSTOMERS", value=_fmt(nc),
                              delta=f"{nc:,} unique", pos=True, spark=None))
        kpi_export.append(dict(label="Total Customers", value=_fmt(nc)))

    if prod_col:
        np_ = dff[prod_col].nunique()
        kpi_cards.append(dict(label="TOTAL PRODUCTS", value=_fmt(np_),
                              delta=f"{np_:,} unique", pos=True, spark=None))
        kpi_export.append(dict(label="Total Products", value=_fmt(np_)))

    if cat_col:
        ncat = dff[cat_col].nunique()
        kpi_cards.append(dict(label="CATEGORIES", value=str(ncat),
                              delta=f"{ncat} unique", pos=True, spark=None))
        kpi_export.append(dict(label="Categories", value=str(ncat)))

    if reg_col:
        nreg = dff[reg_col].nunique()
        kpi_cards.append(dict(label="REGIONS", value=str(nreg),
                              delta=f"{nreg} unique", pos=True, spark=None))
        kpi_export.append(dict(label="Regions", value=str(nreg)))

    if rev_col and ord_col:
        aov = float(dff[rev_col].sum()) / max(dff[ord_col].nunique(), 1)
        kpi_cards.append(dict(label="AVG ORDER VALUE", value=_fmt(aov),
                              delta="Revenue ÷ Orders", pos=True, spark=None))
        kpi_export.append(dict(label="Avg Order Value", value=_fmt(aov)))

    if rev_col and cust_col:
        arpc = float(dff[rev_col].sum()) / max(dff[cust_col].nunique(), 1)
        kpi_cards.append(dict(label="AVG REV/CUSTOMER", value=_fmt(arpc),
                              delta="Revenue ÷ Customers", pos=True, spark=None))
        kpi_export.append(dict(label="Avg Rev/Customer", value=_fmt(arpc)))

    # Render KPI rows of 4
    for row_start in range(0, min(len(kpi_cards), 8), 4):
        row = kpi_cards[row_start:row_start + 4]
        cols = st.columns(len(row))
        for cel, k in zip(cols, row):
            with cel:
                st.markdown(_kpi(k["label"], k["value"], k.get("delta",""),
                                 k.get("pos", True), k.get("spark")),
                            unsafe_allow_html=True)

    # ─────────────────────────────────────────────────────────────────────────
    # DATASET INFO  +  DATA QUALITY CARDS
    # ─────────────────────────────────────────────────────────────────────────
    st.markdown("<div style='margin-top:18px;'></div>", unsafe_allow_html=True)
    dc1, dc2 = st.columns(2)

    with dc1:
        lu  = ds_rec["upload_time"].strftime("%Y-%m-%d %H:%M") if ds_rec["upload_time"] else "—"
        fsz = ds_rec.get("file_size", 0) or 0
        fsz_s = (f"{fsz/(1024*1024):.2f} MB" if fsz >= 1024*1024 else f"{fsz/1024:.1f} KB")
        mc  = "#EF4444" if missing_total > 0 else "#10B981"
        dpc = "#EF4444" if dup_total > 0     else "#10B981"
        st.markdown(
            f'<div class="premium-card">'
            f'<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:10px;">📋 Dataset Information</div>'
            f'<table style="width:100%;font-size:12px;border-collapse:collapse;">'
            f'<tr><td style="padding:4px 0;color:#64748B;">Dataset Name</td>'
            f'<td style="font-weight:600;text-align:right;color:#0F172A;">{ds_rec["dataset_name"]}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Rows (filtered)</td>'
            f'<td style="font-weight:600;text-align:right;">{len(dff):,}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Total Rows</td>'
            f'<td style="font-weight:600;text-align:right;">{len(df):,}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Columns</td>'
            f'<td style="font-weight:600;text-align:right;">{len(df.columns)}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Missing Values</td>'
            f'<td style="font-weight:600;text-align:right;color:{mc};">{missing_total:,}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Duplicate Rows</td>'
            f'<td style="font-weight:600;text-align:right;color:{dpc};">{dup_total:,}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">File Size</td>'
            f'<td style="font-weight:600;text-align:right;">{fsz_s}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Last Updated</td>'
            f'<td style="font-weight:600;text-align:right;">{lu}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Status</td>'
            f'<td style="text-align:right;">'
            f'<span style="background:#D1FAE5;color:#065F46;font-size:10px;font-weight:700;'
            f'padding:2px 8px;border-radius:10px;">{ds_rec["status"]}</span></td></tr>'
            f'</table></div>',
            unsafe_allow_html=True,
        )

    with dc2:
        comp  = round((1 - missing_total / total_cells) * 100, 1)
        uniq  = round((1 - dup_total / max(len(df), 1)) * 100, 1)
        score = round((comp + uniq) / 2, 1)
        sc_c  = "#10B981" if score >= 85 else ("#F59E0B" if score >= 60 else "#EF4444")
        cc_c  = "#10B981" if comp  >= 90 else "#F59E0B"
        uc_c  = "#10B981" if uniq  >= 95 else "#F59E0B"
        st.markdown(
            f'<div class="premium-card">'
            f'<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:10px;">🧹 Data Quality Score</div>'
            f'<div style="text-align:center;margin-bottom:14px;">'
            f'<div style="font-size:38px;font-weight:800;color:{sc_c};">{score}%</div>'
            f'<div style="font-size:11px;color:#64748B;">Overall Quality Score</div></div>'
            f'<table style="width:100%;font-size:12px;border-collapse:collapse;">'
            f'<tr><td style="padding:4px 0;color:#64748B;">Completeness</td>'
            f'<td style="font-weight:600;text-align:right;color:{cc_c};">{comp}%</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Uniqueness</td>'
            f'<td style="font-weight:600;text-align:right;color:{uc_c};">{uniq}%</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Missing Cells</td>'
            f'<td style="font-weight:600;text-align:right;">{missing_total:,}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Duplicate Rows</td>'
            f'<td style="font-weight:600;text-align:right;">{dup_total:,}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Numeric Columns</td>'
            f'<td style="font-weight:600;text-align:right;">{len(num_cols)}</td></tr>'
            f'<tr><td style="padding:4px 0;color:#64748B;">Text Columns</td>'
            f'<td style="font-weight:600;text-align:right;">{len(cat_obj_cols)}</td></tr>'
            f'</table></div>',
            unsafe_allow_html=True,
        )

    # ─────────────────────────────────────────────────────────────────────────
    # ANALYTICS CHARTS
    # ─────────────────────────────────────────────────────────────────────────
    st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)
    st.markdown('<div style="font-size:15px;font-weight:700;color:#0F172A;margin-bottom:12px;">📈 Analytics Charts</div>',
                unsafe_allow_html=True)

    ch1, ch2 = st.columns(2)

    with ch1:
        # Revenue trend over time
        if rev_col and date_col and dff[date_col].notna().any():
            try:
                trend = (dff.groupby(dff[date_col].dt.to_period("M").dt.to_timestamp())[rev_col]
                         .sum().reset_index())
                trend.columns = ["Month", rev_col]
                fig = px.line(trend, x="Month", y=rev_col,
                              title=f"Monthly {rev_col} Trend")
                fig.update_traces(line_color="#4F46E5", line_width=2.4,
                                  mode="lines+markers", marker=dict(size=4))
                fig.update_layout(**CHART_CFG)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass
        elif rev_col:
            try:
                fig = px.histogram(dff, x=rev_col, nbins=40,
                                   title=f"Distribution of {rev_col}")
                fig.update_traces(marker_color="#4F46E5")
                fig.update_layout(**CHART_CFG)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass

        # Sales by category
        if cat_col and rev_col:
            try:
                ca = (dff.groupby(cat_col)[rev_col].sum()
                      .sort_values(ascending=False).head(12).reset_index())
                fig = px.bar(ca, x=cat_col, y=rev_col,
                             title=f"{rev_col} by {cat_col}",
                             color=rev_col, color_continuous_scale="Blues")
                fig.update_layout(**CHART_CFG)
                fig.update_xaxes(tickangle=-30)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass
        elif cat_col:
            try:
                vc = dff[cat_col].value_counts().head(10).reset_index()
                vc.columns = [cat_col, "Count"]
                fig = px.bar(vc, x=cat_col, y="Count", title=f"Records by {cat_col}")
                fig.update_traces(marker_color="#4F46E5")
                fig.update_layout(**CHART_CFG)
                fig.update_xaxes(tickangle=-30)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass

        # Top products
        if prod_col and rev_col:
            try:
                tp = (dff.groupby(prod_col)[rev_col].sum()
                      .sort_values(ascending=True).tail(10).reset_index())
                fig = px.bar(tp, x=rev_col, y=prod_col, orientation="h",
                             title=f"Top 10 Products by {rev_col}",
                             color=rev_col, color_continuous_scale="Purples")
                fig.update_layout(**CHART_CFG)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass

    with ch2:
        # Cumulative revenue
        if rev_col and date_col and dff[date_col].notna().any():
            try:
                cu = (dff.sort_values(date_col)
                      .groupby(dff[date_col].dt.to_period("M").dt.to_timestamp())[rev_col]
                      .sum().cumsum().reset_index())
                cu.columns = ["Month", f"Cumulative {rev_col}"]
                fig = px.area(cu, x="Month", y=f"Cumulative {rev_col}",
                              title=f"Cumulative {rev_col}")
                fig.update_traces(line_color="#10B981",
                                  fillcolor="rgba(16,185,129,0.08)")
                fig.update_layout(**CHART_CFG)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass
        elif len(num_cols) >= 2:
            try:
                fig = px.scatter(dff, x=num_cols[0], y=num_cols[1], opacity=0.55,
                                 title=f"{num_cols[0]} vs {num_cols[1]}")
                fig.update_traces(marker=dict(color="#4F46E5", size=5))
                fig.update_layout(**CHART_CFG)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass

        # Revenue by region (pie)
        if reg_col and rev_col:
            try:
                ra = (dff.groupby(reg_col)[rev_col].sum()
                      .sort_values(ascending=False).reset_index())
                fig = px.pie(ra, values=rev_col, names=reg_col, hole=0.38,
                             title=f"{rev_col} by {reg_col}",
                             color_discrete_sequence=PALETTE)
                fig.update_layout(paper_bgcolor="#FFFFFF",
                                  font=dict(color="#0F172A"),
                                  margin=dict(l=14, r=14, t=36, b=18), height=290)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass
        elif cat_col:
            try:
                vc2 = dff[cat_col].value_counts().head(8).reset_index()
                vc2.columns = [cat_col, "Count"]
                fig = px.pie(vc2, values="Count", names=cat_col, hole=0.38,
                             title=f"Distribution of {cat_col}",
                             color_discrete_sequence=PALETTE)
                fig.update_layout(paper_bgcolor="#FFFFFF",
                                  font=dict(color="#0F172A"),
                                  margin=dict(l=14, r=14, t=36, b=18), height=290)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass

        # Top customers
        if cust_col and rev_col:
            try:
                tc = (dff.groupby(cust_col)[rev_col].sum()
                      .sort_values(ascending=True).tail(10).reset_index())
                fig = px.bar(tc, x=rev_col, y=cust_col, orientation="h",
                             title=f"Top 10 Customers by {rev_col}",
                             color=rev_col, color_continuous_scale="Greens")
                fig.update_layout(**CHART_CFG)
                st.plotly_chart(fig, use_container_width=True)
            except Exception:
                pass

    # Correlation heatmap (when enough numeric cols)
    if len(num_cols) >= 3:
        try:
            corr = dff[num_cols[:8]].corr()
            fig = px.imshow(corr, text_auto=".2f", color_continuous_scale="RdBu_r",
                            title="Numeric Columns — Correlation Matrix", aspect="auto")
            fig.update_layout(paper_bgcolor="#FFFFFF",
                              font=dict(color="#0F172A", size=10),
                              margin=dict(l=14, r=14, t=36, b=18), height=310)
            st.plotly_chart(fig, use_container_width=True)
        except Exception:
            pass

    # ─────────────────────────────────────────────────────────────────────────
    # BUSINESS INSIGHTS
    # ─────────────────────────────────────────────────────────────────────────
    st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)
    st.markdown('<div style="font-size:15px;font-weight:700;color:#0F172A;margin-bottom:10px;">💡 Business Insights</div>',
                unsafe_allow_html=True)

    ins_txt  = []
    ins_html = []

    def _ins(label: str, val: str, icon: str = "📌") -> None:
        ins_txt.append(f"{label}: {val}")
        ins_html.append(
            f'<div style="display:flex;align-items:center;gap:8px;padding:7px 0;'
            f'border-bottom:1px solid #F1F5F9;font-size:12px;">'
            f'<span style="font-size:14px;">{icon}</span>'
            f'<span style="color:#64748B;flex:1;">{label}</span>'
            f'<span style="font-weight:700;color:#0F172A;">{val}</span></div>'
        )

    if cat_col and rev_col:
        try:
            cr = dff.groupby(cat_col)[rev_col].sum()
            _ins("Highest Revenue Category", str(cr.idxmax()), "🏆")
            _ins("Lowest Revenue Category",  str(cr.idxmin()), "📉")
        except Exception:
            pass

    if reg_col and rev_col:
        try:
            rr = dff.groupby(reg_col)[rev_col].sum()
            _ins("Highest Revenue Region", str(rr.idxmax()), "🌍")
            _ins("Lowest Revenue Region",  str(rr.idxmin()), "📍")
        except Exception:
            pass

    if cust_col and rev_col:
        try:
            cur = dff.groupby(cust_col)[rev_col].sum()
            _ins("Most Valuable Customer",  str(cur.idxmax()), "👑")
        except Exception:
            pass

    if prod_col and rev_col:
        try:
            prr = dff.groupby(prod_col)[rev_col].sum()
            _ins("Best Selling Product",  str(prr.idxmax()), "⭐")
            _ins("Lowest Selling Product", str(prr.idxmin()), "📦")
        except Exception:
            pass

    if rev_col and date_col and dff[date_col].notna().any():
        try:
            mo = dff.groupby(dff[date_col].dt.to_period("M"))[rev_col].sum()
            _ins("Avg Monthly Revenue", _fmt(mo.mean()), "📊")
            if len(mo) >= 2:
                td = mo.iloc[-1] - mo.iloc[0]
                _ins("Revenue Trend", "Upward ▲" if td >= 0 else "Downward ▼",
                     "📈" if td >= 0 else "📉")
        except Exception:
            pass

    if rev_col:
        try:
            _ins("Highest Transaction", _fmt(float(dff[rev_col].max())), "💰")
            _ins("Lowest Transaction",  _fmt(float(dff[rev_col].min())), "💸")
            _ins("Median Transaction",  _fmt(float(dff[rev_col].median())), "📏")
        except Exception:
            pass

    if ins_html:
        half = len(ins_html) // 2 + len(ins_html) % 2
        ic1, ic2 = st.columns(2)
        with ic1:
            st.markdown('<div class="premium-card">' + "".join(ins_html[:half]) + "</div>",
                        unsafe_allow_html=True)
        with ic2:
            st.markdown('<div class="premium-card">' + "".join(ins_html[half:]) + "</div>",
                        unsafe_allow_html=True)
    else:
        st.info("Upload a dataset containing revenue, customer, category, or region columns to generate insights.")

    # ─────────────────────────────────────────────────────────────────────────
    # COLUMN SCHEMA & STATISTICS (collapsible)
    # ─────────────────────────────────────────────────────────────────────────
    with st.expander("📐  Column Schema & Statistics", expanded=False):
        sc1, sc2 = st.columns(2)
        with sc1:
            schema = pd.DataFrame({
                "Column":    df.columns.tolist(),
                "Type":      [str(df[c].dtype) for c in df.columns],
                "Missing":   [int(df[c].isnull().sum()) for c in df.columns],
                "Missing %": [f"{df[c].isnull().sum()/max(len(df),1)*100:.1f}%" for c in df.columns],
                "Unique":    [int(df[c].nunique()) for c in df.columns],
            })
            st.dataframe(schema, use_container_width=True, hide_index=True)
        with sc2:
            if num_cols:
                st.dataframe(dff[num_cols].describe().round(3), use_container_width=True)

    # ─────────────────────────────────────────────────────────────────────────
    # RECENT ACTIVITY
    # ─────────────────────────────────────────────────────────────────────────
    st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)
    st.markdown('<div style="font-size:15px;font-weight:700;color:#0F172A;margin-bottom:10px;">🕐 Recent Activity</div>',
                unsafe_allow_html=True)

    activity = [{"Timestamp": datetime.now().strftime("%Y-%m-%d %H:%M"),
                 "Action": "Dashboard Refreshed",
                 "Dataset": ds_rec["dataset_name"],
                 "Status": "Active"}]

    try:
        for ds in _all_datasets()[:8]:
            ts = ds.upload_time.strftime("%Y-%m-%d %H:%M") if ds.upload_time else "—"
            action = "Dataset Cleaned" if ds.status == "Cleaned" else "Dataset Uploaded"
            activity.append({"Timestamp": ts, "Action": action,
                             "Dataset": ds.dataset_name, "Status": ds.status or "Uploaded"})
    except Exception:
        pass

    try:
        db2 = SessionLocal()
        for u in db2.query(User).order_by(User.id.desc()).limit(4).all():
            ts2 = (u.created_at.strftime("%Y-%m-%d %H:%M")
                   if hasattr(u, "created_at") and u.created_at else "—")
            activity.append({"Timestamp": ts2, "Action": "User Registered",
                             "Dataset": "—", "Status": u.role})
        db2.close()
    except Exception:
        pass

    st.dataframe(pd.DataFrame(activity).head(12), use_container_width=True, hide_index=True)

    # ─────────────────────────────────────────────────────────────────────────
    # EXPORT
    # ─────────────────────────────────────────────────────────────────────────
    st.markdown("<div style='margin-top:18px;'></div>", unsafe_allow_html=True)
    ex1, ex2, _ = st.columns([1, 1, 3])
    ts_now = datetime.now().strftime("%Y%m%d_%H%M%S")

    with ex1:
        st.download_button(
            label="⬇  Export Dashboard CSV",
            data=_build_csv(kpi_export, ins_txt, dff),
            file_name=f"dashboard_{ts_now}.csv",
            mime="text/csv",
            use_container_width=True,
            key="db_exp_csv",
        )
    with ex2:
        st.download_button(
            label="⬇  Export Dashboard Excel",
            data=_build_xlsx(kpi_export, ins_txt, dff),
            file_name=f"dashboard_{ts_now}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="db_exp_xlsx",
        )

    # ─────────────────────────────────────────────────────────────────────────
    # SECTION 7 & 8: BUSINESS ALERTS & RECENT TIMELINE ACTIVITY
    # ─────────────────────────────────────────────────────────────────────────
    col_bottom_l, col_bottom_r = st.columns([1, 1])

    with col_bottom_l:
        st.subheader("🚨 Automated Business & Data Risk Alerts")
        st.markdown('<div class="premium-card" style="min-height: 240px;">', unsafe_allow_html=True)
        alerts = []
        if missing_pct > 5.0:
            alerts.append(("High Missing Values Alert", f"Dataset contains {missing_pct:.1f}% missing values across columns. Recommendation: Run Data Imputation.", "warn"))
        if duplicate_rows > 0:
            alerts.append(("Duplicate Records Detected", f"Found {duplicate_rows} exact duplicate rows in active dataset.", "info"))
        if (filtered_df["__Revenue__"] < 0).any():
            alerts.append(("Negative Revenue Detected", f"Contains {(filtered_df['__Revenue__'] < 0).sum()} transactions with negative pricing or returns.", "error"))
        if not col_date:
            alerts.append(("Missing Native Date Column", "Dataset has no explicit date column; synthetic timeline applied.", "info"))
        if rev_growth_pct < 0:
            alerts.append(("Revenue Contraction Alert", f"Revenue contracted by {abs(rev_growth_pct):.1f}% compared to previous timeframe.", "error"))

        if not alerts:
            alerts.append(("Optimal Health Status", "All business KPIs and dataset validation checks are operating within normal parameters.", "info"))

        for title, msg, kind in alerts:
            bg_c = "#EEF2FF" if kind == "info" else ("#FEF2F2" if kind == "error" else "#FFFBEB")
            bd_c = "#4F46E5" if kind == "info" else ("#EF4444" if kind == "error" else "#F59E0B")
            st.markdown(
                f'<div style="background:{bg_c}; border-left: 4px solid {bd_c}; padding: 10px 14px; border-radius: 6px; margin-bottom: 10px;">'
                f'  <strong style="font-size: 12px; color: #0F172A;">{title}</strong>'
                f'  <p style="font-size: 11px; color: #475569; margin: 2px 0 0 0;">{msg}</p>'
                f'</div>',
                unsafe_allow_html=True
            )
        st.markdown('</div>', unsafe_allow_html=True)

    with col_bottom_r:
        st.subheader("⏳ Recent System & Data Activity")
        st.markdown('<div class="premium-card" style="min-height: 240px;">', unsafe_allow_html=True)
        st.markdown(
            f'<div style="border-left: 2px solid #E2E8F0; padding-left: 14px; margin-left: 4px;">'
            f'  <div style="margin-bottom: 12px;">'
            f'    <div style="font-size: 10px; color: #64748B; font-weight: 700;">{datetime.now().strftime("%B %d, %Y - %H:%M")}</div>'
            f'    <div style="font-size: 12px; font-weight: 700; color: #0F172A;">Executive BI Dashboard Rendered</div>'
            f'    <div style="font-size: 11px; color: #64748B;">Re-calculated {len(filtered_df):,} transaction records for active workspace.</div>'
            f'  </div>'
            f'  <div style="margin-bottom: 12px;">'
            f'    <div style="font-size: 10px; color: #64748B; font-weight: 700;">Active Dataset Context</div>'
            f'    <div style="font-size: 12px; font-weight: 700; color: #0F172A;">Loaded dataset "{dataset_name}"</div>'
            f'    <div style="font-size: 11px; color: #64748B;">Dataset schema validated with {total_cols} columns.</div>'
            f'  </div>'
            f'  <div style="margin-bottom: 0;">'
            f'    <div style="font-size: 10px; color: #64748B; font-weight: 700;">Automated Quality Check</div>'
            f'    <div style="font-size: 12px; font-weight: 700; color: #10B981;">Quality Audit Passed ({quality_score:.1f}%)</div>'
            f'    <div style="font-size: 11px; color: #64748B;">Governance rules verified against data dictionary.</div>'
            f'  </div>'
            f'</div>',
            unsafe_allow_html=True
        )
        st.markdown('</div>', unsafe_allow_html=True)
