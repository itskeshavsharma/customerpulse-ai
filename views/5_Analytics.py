import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import os
from utils.navigation import render_header
from utils.state import get_session_state, get_dataset_list_cached, load_file_cached
from services.analytics_service import generate_synthetic_analytics_data
from database.connection import SessionLocal
from models.dataset import Dataset
from utils.logger import logger


def render():
    # Render Workspace Header Bar matching mockup
    render_header("Diagnostic Analytics")

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.title("Advanced Diagnostic Analytics")
    st.write("Perform multi-dimensional slice analysis on revenue profiles, customer cohorts, product shares, and regional operations.")

    state = get_session_state()

    # Fetch available datasets using cached list helper
    available_files = ["Demo Analytics Dataset"]
    try:
        db_datasets = get_dataset_list_cached()
        for db_ds in db_datasets:
            if db_ds["original_filename"] not in available_files:
                available_files.append(db_ds["original_filename"])
    except Exception as e:
        pass

    selected_dataset = st.sidebar.selectbox("Choose Dataset Source", available_files)

    # Ingest selected dataframe
    if selected_dataset == "Demo Analytics Dataset":
        df_raw = generate_synthetic_analytics_data()
        st.sidebar.info("Displaying preloaded demo analytical values.")
    else:
        try:
            ds_list = get_dataset_list_cached()
            ds_record = next((ds for ds in ds_list if ds["original_filename"] == selected_dataset), None)
            if ds_record:
                file_path = ds_record["file_path"]
                if os.path.exists(file_path):
                    df_raw = load_file_cached(
                        file_path,
                        encoding=ds_record.get("encoding") or 'utf-8',
                        delimiter=ds_record.get("delimiter") or ','
                    )
                else:
                    st.error("Selected dataset file not found on disk.")
                    st.stop()
            else:
                st.error("Selected dataset record not found.")
                st.stop()
        except Exception as e:
            st.error(f"Failed to load dataset: {str(e)}")
            st.stop()

    # Ensure chronological date sorting if Date exists
    if "Date" in df_raw.columns:
        df_raw["Date"] = pd.to_datetime(df_raw["Date"])
        df_raw = df_raw.sort_values("Date")

    # Sidebar Dynamic Filters
    st.sidebar.subheader("Filter Parameters")
    filtered_df = df_raw.copy()

    # Region Filter
    if "Region" in df_raw.columns:
        unique_regions = ["All Regions"] + list(df_raw["Region"].unique())
        selected_region = st.sidebar.selectbox("Geographic Region", unique_regions)
        if selected_region != "All Regions":
            filtered_df = filtered_df[filtered_df["Region"] == selected_region]

    # Category Filter
    if "Category" in df_raw.columns:
        unique_categories = ["All Categories"] + list(df_raw["Category"].unique())
        selected_category = st.sidebar.selectbox("Product Category", unique_categories)
        if selected_category != "All Categories":
            filtered_df = filtered_df[filtered_df["Category"] == selected_category]

    # Metric Check
    revenue_col = "Revenue" if "Revenue" in filtered_df.columns else None
    if not revenue_col:
        # Fallback to first numerical column if Revenue doesn't exist
        num_cols = filtered_df.select_dtypes(include=[np.number]).columns
        if len(num_cols) > 0:
            revenue_col = num_cols[0]
            st.warning(f"No 'Revenue' column detected. Visualizing first numerical column: '{revenue_col}'")
        else:
            st.error("Dataset must contain at least one numerical column (e.g. Revenue, Sales) to visualize.")
            st.stop()

    # Metric summary cards
    total_rev = filtered_df[revenue_col].sum()
    avg_rev = filtered_df[revenue_col].mean()
    total_orders = len(filtered_df)

    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    col_m1, col_m2, col_m3 = st.columns(3)
    with col_m1:
        st.metric("Total Sales Volume", f"${total_rev:,.2f}")
    with col_m2:
        st.metric("Average Transaction Value", f"${avg_rev:,.2f}")
    with col_m3:
        st.metric("Total Orders Count", f"{total_orders:,}")
    st.markdown('</div>', unsafe_allow_html=True)

    # Time Series Analytics: Revenue Trends
    st.subheader("Chronological Sales & Revenue Trends")
    if "Date" in filtered_df.columns:
        trend_df = filtered_df.groupby(filtered_df["Date"].dt.date)[revenue_col].sum().reset_index()

        fig_trend = px.line(
            trend_df, x="Date", y=revenue_col,
            labels={"Date": "Transaction Date", revenue_col: "Revenue ($)"},
            template="plotly_white"
        )
        fig_trend.update_layout(
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font=dict(color="#111111"),
            xaxis=dict(gridcolor="#F3F4F6", rangeslider=dict(visible=True)),
            yaxis=dict(gridcolor="#F3F4F6"),
            margin=dict(l=40, r=40, t=20, b=40)
        )
        fig_trend.update_traces(line_color="#111111", line_width=2.5)
        st.plotly_chart(fig_trend, use_container_width=True)
    else:
        st.info("Time-series line chart requires a 'Date' column format in the dataset.")

    # Asymmetric Layout Row: Product Share vs Customer Segments
    col_l, col_r = st.columns([1, 1])

    with col_l:
        st.subheader("Product Performance Analysis")
        if "Product" in filtered_df.columns:
            prod_df = filtered_df.groupby("Product")[revenue_col].sum().reset_index().sort_values(revenue_col, ascending=True)

            fig_prod = px.bar(
                prod_df, y="Product", x=revenue_col,
                orientation="h",
                labels={revenue_col: "Revenue ($)", "Product": "Product Name"},
                template="plotly_white"
            )
            fig_prod.update_layout(
                paper_bgcolor="#FFFFFF",
                plot_bgcolor="#FFFFFF",
                font=dict(color="#111111"),
                xaxis=dict(gridcolor="#F3F4F6"),
                yaxis=dict(gridcolor="#F3F4F6"),
                margin=dict(l=20, r=20, t=20, b=20)
            )
            fig_prod.update_traces(marker_color="#4B5563")
            st.plotly_chart(fig_prod, use_container_width=True)
        else:
            st.info("Product performance charts require a 'Product' string format in the dataset.")

    with col_r:
        st.subheader("Customer Segments Distribution")
        if "Segment" in filtered_df.columns:
            seg_df = filtered_df.groupby("Segment")[revenue_col].count().reset_index()

            fig_seg = px.pie(
                seg_df, values=revenue_col, names="Segment",
                template="plotly_white",
                hole=0.4
            )
            fig_seg.update_layout(
                paper_bgcolor="#FFFFFF",
                plot_bgcolor="#FFFFFF",
                font=dict(color="#111111"),
                margin=dict(l=20, r=20, t=20, b=20)
            )
            st.plotly_chart(fig_seg, use_container_width=True)
        else:
            st.info("Customer segment charts require a 'Segment' column format in the dataset.")

    # Full-width Geographic Analysis
    st.subheader("Regional Sales Performance")
    if "Region" in filtered_df.columns:
        geo_df = filtered_df.groupby("Region")[revenue_col].sum().reset_index().sort_values(revenue_col, ascending=False)

        fig_geo = px.bar(
            geo_df, x="Region", y=revenue_col,
            labels={"Region": "Region Name", revenue_col: "Sales Volume ($)"},
            template="plotly_white"
        )
        fig_geo.update_layout(
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#FFFFFF",
            font=dict(color="#111111"),
            xaxis=dict(gridcolor="#F3F4F6"),
            yaxis=dict(gridcolor="#F3F4F6"),
            margin=dict(l=40, r=40, t=20, b=40)
        )
        fig_geo.update_traces(marker_color="#111111")
        st.plotly_chart(fig_geo, use_container_width=True)
    else:
        st.info("Geographic charts require a 'Region' column format in the dataset.")
