import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from utils.navigation import render_header
from utils.state import get_session_state, get_current_active_dataframe
from database.connection import SessionLocal
from models.user import User


# ── Column Auto-Detection Helpers ─────────────────────────────────────────────

def _num_cols(df):
    return df.select_dtypes(include=[np.number]).columns.tolist()

def _cat_cols(df):
    return df.select_dtypes(include=["object", "category"]).columns.tolist()

def _date_cols(df):
    return df.select_dtypes(include=["datetime64"]).columns.tolist()

def _try_parse_dates(df):
    """Try to coerce object columns that look like dates."""
    for col in df.select_dtypes(include=["object"]).columns:
        if any(kw in col.lower() for kw in ["date", "time", "dt", "day", "month", "year"]):
            try:
                df[col] = pd.to_datetime(df[col], errors="coerce")
            except Exception:
                pass
    return df

def _get_svg_sparkline(data, color="#111111"):
    if len(data) < 2:
        return ""
    arr = list(data)
    mn, mx = min(arr), max(arr)
    rng = mx - mn if mx != mn else 1
    w, h = 120, 25
    pts = [f"{(i / (len(arr)-1)) * w},{h - ((v - mn) / rng) * h}" for i, v in enumerate(arr)]
    return (f'<svg width="{w}" height="{h}" style="overflow:visible;">'
            f'<polyline fill="none" stroke="{color}" stroke-width="1.5" points="{" ".join(pts)}" />'
            f'</svg>')


def render():
    render_header("Dashboard Overview")

    state = get_session_state()
    user_name = state.get("email", "").split("@")[0].title() or "Analyst"

    # Greeting
    from datetime import datetime
    hour = datetime.now().hour
    greeting = "Good Morning" if hour < 12 else "Good Afternoon" if hour < 17 else "Good Evening"

    st.markdown(
        f'<div style="margin-bottom:28px;margin-top:10px;">'
        f'<h1 style="font-size:26px;font-weight:700;color:#111111;letter-spacing:-0.02em;margin-bottom:4px;">'
        f'{greeting}, {user_name}</h1>'
        f'<div style="font-size:13px;color:#6B7280;">Decision Intelligence Platform — your active dataset analytics.</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Load active dataset ──────────────────────────────────────────────────
    dataset_name, df_raw = get_current_active_dataframe()
    df = _try_parse_dates(df_raw.copy())

    num_cols = _num_cols(df)
    cat_cols = _cat_cols(df)
    date_cols = _date_cols(df)

    total_rows = len(df)
    total_cols_count = len(df.columns)
    missing_total = int(df.isnull().sum().sum())
    missing_pct = round((missing_total / (total_rows * total_cols_count)) * 100, 1) if total_rows > 0 else 0

    # Active dataset info banner
    st.markdown(
        f'<div style="background:#F0FDF4;border:1px solid #BBF7D0;border-radius:10px;padding:10px 16px;'
        f'font-size:12px;color:#166534;margin-bottom:24px;display:flex;align-items:center;gap:8px;">'
        f'<span style="font-weight:700;">Active Dataset:</span> {dataset_name} &nbsp;·&nbsp; '
        f'{total_rows:,} rows &nbsp;·&nbsp; {total_cols_count} columns &nbsp;·&nbsp; '
        f'{len(num_cols)} numeric &nbsp;·&nbsp; {len(cat_cols)} categorical'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── KPI Cards (auto-computed from numeric cols) ──────────────────────────
    # Pick up to 4 best numeric columns for KPIs
    kpi_num_cols = num_cols[:4] if len(num_cols) >= 4 else num_cols
    n_kpi = len(kpi_num_cols) + 2  # +2 for Rows and Missing%

    kpi_defs = []
    for col in kpi_num_cols:
        s = df[col].dropna()
        kpi_defs.append({
            "label": col.replace("_", " ").upper(),
            "value": f"{s.sum():,.2f}" if s.sum() != int(s.sum()) else f"{int(s.sum()):,}",
            "sparkline": s.tail(20).tolist(),
            "color": "#10B981",
            "delta": f"+{((s.tail(10).mean() - s.head(10).mean()) / (abs(s.head(10).mean()) or 1) * 100):.1f}%",
            "positive": s.tail(10).mean() >= s.head(10).mean(),
        })

    kpi_defs.append({
        "label": "TOTAL ROWS",
        "value": f"{total_rows:,}",
        "sparkline": [],
        "color": "#10B981",
        "delta": "Dataset size",
        "positive": True,
    })
    kpi_defs.append({
        "label": "MISSING %",
        "value": f"{missing_pct}%",
        "sparkline": [],
        "color": "#EF4444" if missing_pct > 5 else "#10B981",
        "delta": f"{missing_total:,} cells",
        "positive": missing_pct <= 5,
    })

    # Render KPI grid (up to 6 per row)
    st.markdown('<div class="kpi-grid">', unsafe_allow_html=True)
    cols = st.columns(min(len(kpi_defs), 6))
    for i, (col_el, kpi) in enumerate(zip(cols, kpi_defs[:6])):
        dot_color = "#10B981" if kpi["positive"] else "#EF4444"
        delta_cls = "kpi-delta positive" if kpi["positive"] else "kpi-delta negative"
        spark_html = f'<div style="margin:12px 0;">{_get_svg_sparkline(kpi["sparkline"], "#111111")}</div>' if kpi["sparkline"] else '<div style="margin:8px 0;"></div>'
        with col_el:
            st.markdown(
                f'<div class="kpi-card">'
                f'<div class="kpi-header"><span>{kpi["label"]}</span>'
                f'<span style="display:inline-block;width:6px;height:6px;border-radius:50%;background-color:{dot_color};"></span></div>'
                f'<div class="kpi-value">{kpi["value"]}</div>'
                f'{spark_html}'
                f'<div class="{delta_cls}">{kpi["delta"]}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Charts Section ───────────────────────────────────────────────────────
    st.markdown("<div style='margin-top:24px;'></div>", unsafe_allow_html=True)
    col_left, col_right = st.columns(2)

    CHART_LAYOUT = dict(
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
        font=dict(color="#111111", family="Inter, sans-serif"),
        xaxis=dict(gridcolor="#F3F4F6", showgrid=True),
        yaxis=dict(gridcolor="#F3F4F6", showgrid=True),
        margin=dict(l=20, r=20, t=30, b=20),
        height=300,
    )

    with col_left:
        # Chart 1: Date trend if date col exists, else index trend of first numeric
        if date_cols and num_cols:
            dcol = date_cols[0]
            ncol = num_cols[0]
            trend_df = df.groupby(df[dcol].dt.date)[ncol].sum().reset_index()
            trend_df.columns = ["Date", ncol]
            fig1 = px.line(trend_df, x="Date", y=ncol, title=f"{ncol} Over Time")
            fig1.update_traces(line_color="#111111", line_width=2)
            fig1.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig1, use_container_width=True)
        elif num_cols:
            ncol = num_cols[0]
            fig1 = px.histogram(df, x=ncol, nbins=30, title=f"Distribution of {ncol}")
            fig1.update_traces(marker_color="#4B5563")
            fig1.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig1, use_container_width=True)

        # Chart 2: Category bar chart or second numeric histogram
        if cat_cols and num_cols:
            ccol = cat_cols[0]
            ncol = num_cols[0]
            top_cats = df[ccol].value_counts().head(15)
            bar_df = df.groupby(ccol)[ncol].mean().reindex(top_cats.index).reset_index()
            bar_df.columns = [ccol, ncol]
            fig2 = px.bar(bar_df, x=ccol, y=ncol, title=f"Avg {ncol} by {ccol}")
            fig2.update_traces(marker_color="#4B5563")
            fig2.update_layout(**CHART_LAYOUT)
            fig2.update_xaxes(tickangle=-30)
            st.plotly_chart(fig2, use_container_width=True)
        elif len(num_cols) >= 2:
            fig2 = px.scatter(df, x=num_cols[0], y=num_cols[1],
                              title=f"{num_cols[0]} vs {num_cols[1]}", opacity=0.6)
            fig2.update_traces(marker=dict(color="#4B5563", size=5))
            fig2.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig2, use_container_width=True)

    with col_right:
        # Chart 3: Cumulative growth or second numeric trend
        if date_cols and num_cols:
            dcol = date_cols[0]
            ncol = num_cols[0]
            area_df = df.groupby(df[dcol].dt.date)[ncol].sum().cumsum().reset_index()
            area_df.columns = ["Date", f"Cumulative {ncol}"]
            fig3 = px.area(area_df, x="Date", y=f"Cumulative {ncol}", title=f"Cumulative {ncol}")
            fig3.update_traces(line_color="#111111", fillcolor="rgba(17,17,17,0.04)")
            fig3.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig3, use_container_width=True)
        elif len(num_cols) >= 2:
            fig3 = px.histogram(df, x=num_cols[1], nbins=30, title=f"Distribution of {num_cols[1]}")
            fig3.update_traces(marker_color="#6B7280")
            fig3.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig3, use_container_width=True)

        # Chart 4: Category pie/donut or correlation heatmap
        if cat_cols:
            ccol2 = cat_cols[0]
            seg_df = df[ccol2].value_counts().head(8).reset_index()
            seg_df.columns = [ccol2, "Count"]
            fig4 = px.pie(seg_df, values="Count", names=ccol2, hole=0.4,
                          title=f"Distribution of {ccol2}")
            fig4.update_layout(
                paper_bgcolor="#FFFFFF", font=dict(color="#111111"),
                margin=dict(l=20, r=20, t=30, b=20), height=300,
            )
            st.plotly_chart(fig4, use_container_width=True)
        elif len(num_cols) >= 3:
            corr = df[num_cols[:6]].corr()
            fig4 = px.imshow(corr, text_auto=".2f", color_continuous_scale="RdBu_r",
                             title="Correlation Matrix", aspect="auto")
            fig4.update_layout(paper_bgcolor="#FFFFFF", font=dict(color="#111111"),
                               margin=dict(l=20, r=20, t=30, b=20), height=300)
            st.plotly_chart(fig4, use_container_width=True)

    # ── Dataset Summary Panel ────────────────────────────────────────────────
    st.divider()
    st.subheader("Dataset Summary")
    sum_col1, sum_col2 = st.columns(2)

    with sum_col1:
        st.write("**Column Overview**")
        schema = pd.DataFrame({
            "Column": df.columns,
            "Type": [str(df[c].dtype) for c in df.columns],
            "Missing": [int(df[c].isnull().sum()) for c in df.columns],
            "Unique": [int(df[c].nunique()) for c in df.columns],
        })
        st.dataframe(schema, use_container_width=True, hide_index=True, height=220)

    with sum_col2:
        if num_cols:
            st.write("**Numeric Statistics**")
            st.dataframe(df[num_cols].describe().round(2), use_container_width=True, height=220)

    # ── Recent Activity ──────────────────────────────────────────────────────
    st.divider()
    st.subheader("Recent Activities")
    try:
        db = SessionLocal()
        users_list = db.query(User).order_by(User.id.desc()).limit(5).all()
        if users_list:
            activity_data = []
            for user in users_list:
                activity_data.append({
                    "User Email": user.email,
                    "Action": "Account authenticated",
                    "Role": user.role,
                    "Timestamp": user.created_at.strftime("%Y-%m-%d %H:%M"),
                })
            st.table(activity_data)
        else:
            st.info("No activity logs yet.")
        db.close()
    except Exception:
        st.info("No activity logs available.")
