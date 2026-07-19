import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import os
from utils.navigation import render_header
from utils.state import get_session_state, get_dataset_list_cached, load_file_cached
from services.analytics_service import generate_synthetic_analytics_data
from database.connection import SessionLocal
from models.dataset import Dataset
from utils.logger import logger


def render():
    # Render Workspace Header Bar matching mockup
    render_header("Customer 360")

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.title("Customer 360 Deep-Dive")
    st.write("Inspect individual corporate client profiles, loyalty levels, purchase histories, and churn risks.")

    state = get_session_state()

    # Fetch datasets using cached lists
    available_files = ["Demo Analytics Dataset"]
    try:
        db_datasets = get_dataset_list_cached()
        for db_ds in db_datasets:
            if db_ds["original_filename"] not in available_files:
                available_files.append(db_ds["original_filename"])
    except Exception as e:
        pass

    selected_dataset = st.sidebar.selectbox("Choose Dataset Source", available_files, key="c360_ds_selectbox")

    df_raw = None

    if selected_dataset == "Demo Analytics Dataset":
        df_raw = generate_synthetic_analytics_data()
        st.sidebar.info("Displaying preloaded customer profiles.")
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
        except Exception as e:
            st.error(f"Failed to load dataset: {str(e)}")
            st.stop()

    if df_raw is None:
        st.error(f"Dataset '{selected_dataset}' could not be loaded or is empty.")
        st.stop()

    cust_col = "Customer_ID" if "Customer_ID" in df_raw.columns else df_raw.select_dtypes(include=["object"]).columns[0]
    unique_customers = sorted(df_raw[cust_col].unique())

    # Search Customer Interface
    st.subheader("Locate Customer Profile")
    search_method = st.radio("Search Method", ["Dropdown Select", "Direct ID Entry"], horizontal=True)

    if search_method == "Dropdown Select":
        selected_customer = st.selectbox("Select Customer ID", unique_customers)
    else:
        typed_customer = st.text_input("Enter Customer ID (e.g. CUST-1435)", placeholder="CUST-XXXX")
        if typed_customer:
            if typed_customer in unique_customers:
                selected_customer = typed_customer
            else:
                st.error(f"Customer ID '{typed_customer}' not found. Showing default client profile.")
                selected_customer = unique_customers[0]
        else:
            selected_customer = unique_customers[0]

    cust_df = df_raw[df_raw[cust_col] == selected_customer].copy()

    if "Date" in cust_df.columns:
        cust_df["Date"] = pd.to_datetime(cust_df["Date"])
        cust_df = cust_df.sort_values("Date", ascending=False)

    # KPI Calculations
    revenue_col = "Revenue" if "Revenue" in df_raw.columns else df_raw.select_dtypes(include=[np.number]).columns[0]
    total_purchases = cust_df[revenue_col].sum()
    order_count = len(cust_df)
    segment_val = cust_df["Segment"].iloc[0] if "Segment" in cust_df.columns else "Active Customer"
    region_val = cust_df["Region"].iloc[0] if "Region" in cust_df.columns else "Global"

    # Churn Risk Label and Color
    if segment_val in ["Champions", "Loyal Customers"]:
        churn_score = np.random.uniform(2.0, 12.0)
        churn_label = "Low Churn Risk"
        churn_color = "#10B981"  # Success Green
        loyalty_badge = '<span style="background-color:#F3F4F6;color:#111111;border:1px solid #E5E7EB;padding:4px 8px;border-radius:6px;font-size:11px;font-weight:700;">CHAMPION</span>'
    elif segment_val in ["At Risk", "Hibernating"]:
        churn_score = np.random.uniform(72.0, 94.0)
        churn_label = "High Churn Risk"
        churn_color = "#EF4444"  # Danger Red
        loyalty_badge = '<span style="background-color:#FEF2F2;color:#EF4444;border:1px solid #FEE2E2;padding:4px 8px;border-radius:6px;font-size:11px;font-weight:700;">AT RISK</span>'
    else:
        churn_score = np.random.uniform(32.0, 48.0)
        churn_label = "Medium Churn Risk"
        churn_color = "#D97706"  # Warning Amber
        loyalty_badge = '<span style="background-color:#FFFBEB;color:#D97706;border:1px solid #FDE68A;padding:4px 8px;border-radius:6px;font-size:11px;font-weight:700;">STANDARD</span>'

    # Render Premium Customer Profile Card
    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    col_card_l, col_card_r = st.columns([2, 3])

    with col_card_l:
        st.markdown(
            f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:16px;">'
            f'<div style="width:48px;height:48px;border-radius:50%;background:#111111;display:flex;align-items:center;justify-content:center;font-size:20px;font-weight:800;color:#FFFFFF;">{selected_customer[5] if len(selected_customer)>5 else "C"}</div>'
            f'<div>'
            f'<h3 style="font-size: 20px; font-weight: 700; color: #111111; margin: 0;">{selected_customer}</h3>'
            f'<div style="margin-top:4px;">{loyalty_badge}</div>'
            f'</div>'
            f'</div>'
            f'<p style="font-size: 13px; color: #6B7280; margin-bottom: 8px;">Operating Region: <strong>{region_val}</strong></p>'
            f'<p style="font-size: 13px; color: #6B7280; margin-bottom: 8px;">Customer Segment: <strong>{segment_val}</strong></p>',
            unsafe_allow_html=True
        )

    with col_card_r:
        col_sub_1, col_sub_2 = st.columns(2)
        with col_sub_1:
            st.metric("Lifetime Value (LTV)", f"${total_purchases:,.2f}")
            st.metric("Total Transactions", f"{order_count:,}")
        with col_sub_2:
            st.markdown(
                f'<div style="background-color: #F8FAFC; border: 1px solid #E5E7EB; padding: 20px; border-radius: 12px; text-align: center;">'
                f'<div style="font-size: 10px; color: #6B7280; text-transform: uppercase; font-weight:700;">Churn Risk Score</div>'
                f'<div style="font-size: 32px; font-weight: 700; color: {churn_color}; margin-top: 4px;">{churn_score:.1f}%</div>'
                f'<div style="font-size: 11px; font-weight: 700; color: {churn_color}; margin-top: 4px; text-transform: uppercase; letter-spacing:0.05em;">{churn_label}</div>'
                f'</div>',
                unsafe_allow_html=True
            )
    st.markdown('</div>', unsafe_allow_html=True)

    # Split view: Chronological Purchase Timeline vs Purchase History Grid
    col_timeline, col_list = st.columns([1, 1])

    with col_timeline:
        st.subheader("Purchase Activity Timeline")

        if "Date" in cust_df.columns:
            st.markdown('<div class="timeline-container">', unsafe_allow_html=True)
            # Render top 5 timeline nodes
            for idx, row in cust_df.head(5).iterrows():
                formatted_date = row["Date"].strftime('%B %d, %Y - %H:%M')
                prod_val = row["Product"] if "Product" in row else "Software Node"
                cat_val = row["Category"] if "Category" in row else "Cloud"
                st.markdown(
                    f'<div class="timeline-item">'
                    f'<div style="font-size: 11px; color:#6B7280; font-weight:600;">{formatted_date}</div>'
                    f'<div style="font-size: 14px; font-weight:700; color:#111111; margin-top:2px;">Purchased {prod_val}</div>'
                    f'<div style="font-size: 12px; color:#4B5563; font-weight:500;">{cat_val} Category • Value: ${row[revenue_col]:,.2f}</div>'
                    f'</div>',
                    unsafe_allow_html=True
                )
            st.markdown('</div>', unsafe_allow_html=True)
        else:
            st.info("No transaction date fields found to generate chronological timeline paths.")

    with col_list:
        st.subheader("Order Ledger Records")
        display_cols = [c for c in ["Date", "Product", "Category", revenue_col] if c in cust_df.columns]

        if display_cols:
            formatted_cust_df = cust_df[display_cols].copy()
            if "Date" in formatted_cust_df.columns:
                formatted_cust_df["Date"] = formatted_cust_df["Date"].dt.strftime('%Y-%m-%d %H:%M')
            st.dataframe(formatted_cust_df, use_container_width=True, hide_index=True)
        else:
            st.info("No transaction log columns found in the dataset schema.")
