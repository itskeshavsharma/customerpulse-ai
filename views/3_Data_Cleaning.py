import streamlit as st
import pandas as pd
import numpy as np
import io
import os
from utils.navigation import render_header
from utils.state import get_session_state, get_dataset_list_cached, load_file_cached
from database.connection import SessionLocal
from models.dataset import Dataset
from utils.logger import logger
from config import CLEANED_DIR


def render():
    # Render Workspace Header Bar matching mockup
    render_header("Data Cleaning")

    st.markdown("<div style='margin-top: 10px;'></div>", unsafe_allow_html=True)
    st.title("Data Cleaning Workspace")
    st.write("Deduplicate observations, impute missing values, map column names, and cast variable datatypes.")

    state = get_session_state()

    # List available files using session-cached helpers
    available_files = ["Demo Analytics Dataset"]
    cached_keys = [k for k in state.keys() if k.startswith("df_")]
    for key in cached_keys:
        name = key.replace("df_", "")
        if name not in available_files:
            available_files.append(name)

    try:
        db_datasets = get_dataset_list_cached()
        for db_ds in db_datasets:
            if db_ds["original_filename"] not in available_files:
                available_files.append(db_ds["original_filename"])
    except Exception as e:
        pass

    if not available_files:
        st.info("No datasets loaded. Please upload a dataset on the Dataset Ingestion Hub first.")
        st.stop()

    # 1. Dataset Selection
    st.subheader("Dataset Selection")
    st.write("Select the primary active dataset from the ingestion library to initiate transformations.")
    selected_filename = st.selectbox("Select Target Dataset to Clean", available_files, label_visibility="collapsed")

    file_key = f"df_{selected_filename}"

    if file_key not in state:
        if selected_filename == "Demo Analytics Dataset":
            from services.analytics_service import generate_synthetic_analytics_data
            state[file_key] = generate_synthetic_analytics_data()
        else:
            try:
                ds_list = get_dataset_list_cached()
                ds_record = next((ds for ds in ds_list if ds["original_filename"] == selected_filename), None)
                if ds_record:
                    file_path = ds_record["file_path"]
                    if os.path.exists(file_path):
                        state[file_key] = load_file_cached(
                            file_path,
                            encoding=ds_record.get("encoding") or 'utf-8',
                            delimiter=ds_record.get("delimiter") or ','
                        )
            except Exception as e:
                st.error(f"Failed to load dataset: {str(e)}")
                st.stop()

    if file_key not in state:
        st.error(f"Dataset '{selected_filename}' could not be loaded or is empty.")
        st.stop()

    raw_df = state[file_key]

    if "renames" not in state:
        state["renames"] = {}
    if "casts" not in state:
        state["casts"] = {}

    # 2. Cleaning Operations
    st.divider()
    st.subheader("Cleaning Operations")
    st.write("Enable row deduplication and set default missing values imputation strategy rules.")

    # Deduplicate Row Toggle Card
    st.markdown('<div class="operation-toggle-card"><div><strong>Remove Duplicate Records</strong><br><span style="font-size:11px;color:#6B7280;">Erase rows sharing identical index values</span></div>', unsafe_allow_html=True)
    col_clean_dups = st.checkbox("Enable Deduplication", value=True, key="clean_dedup_chk", label_visibility="collapsed")
    st.markdown('</div>', unsafe_allow_html=True)

    st.write("**Missing Values Imputation Strategy**")
    col_impute_strategy = st.selectbox(
        "Missing Values Imputation Strategy",
        ["median", "mean", "drop_rows", "custom", "none"],
        label_visibility="collapsed",
        format_func=lambda x: {
            "median": "Median Value Imputation (Recommended)",
            "mean": "Mean Value Imputation",
            "drop_rows": "Drop records with missing values",
            "custom": "Fill missing cells with a custom value",
            "none": "Keep Null values intact"
        }[x],
        key="impute_strategy_select"
    )
    custom_val = ""
    if col_impute_strategy == "custom":
        custom_val = st.text_input("Enter Custom Value (Integer, Float, or String)", key="custom_impute_val")

    # 3. Transformation Options
    st.divider()
    st.subheader("Transformation Options")
    st.write("Specify custom schemas, modify specific header labels, and convert datatypes.")
    
    tab_renames, tab_casts = st.tabs(["Rename Columns", "Convert Data Types"])

    with tab_renames:
        col_sel, col_new, col_btn = st.columns([2, 2, 1])
        with col_sel:
            rename_col_target = st.selectbox("Choose Column", raw_df.columns, key="rename_select")
        with col_new:
            rename_new_name = st.text_input("New Column Name", placeholder="e.g. TransactionAmount", key="rename_input")
        with col_btn:
            st.write("")
            if st.button("Add Rename", use_container_width=True):
                if rename_new_name:
                    state["renames"][rename_col_target] = rename_new_name
                    st.success(f"Added mapping: `{rename_col_target}` to `{rename_new_name}`")
                else:
                    st.warning("Please specify a name.")

        if state["renames"]:
            st.markdown("**Active Rename Rules:**")
            for k, v in list(state["renames"].items()):
                st.code(f"{k} to {v}")
            if st.button("Clear Rename Rules", key="clear_renames"):
                state["renames"] = {}
                st.rerun()

    with tab_casts:
        col_c_sel, col_c_type, col_c_btn = st.columns([2, 2, 1])
        with col_c_sel:
            cast_col_target = st.selectbox("Choose Column", raw_df.columns, key="cast_select")
        with col_c_type:
            cast_type_target = st.selectbox("Select Target Data Type", ["int", "float", "string", "datetime", "category"], key="cast_type_select")
        with col_c_btn:
            st.write("")
            if st.button("Add Type Cast", use_container_width=True):
                state["casts"][cast_col_target] = cast_type_target
                st.success(f"Added cast: `{cast_col_target}` to `{cast_type_target}`")

        if state["casts"]:
            st.markdown("**Active Type Casts:**")
            for k, v in list(state["casts"].items()):
                st.code(f"{k} to cast {v}")
            if st.button("Clear Type Casts", key="clear_casts"):
                state["casts"] = {}
                st.rerun()

    # Apply cleaning logic dynamically
    def compute_cleaned_dataframe():
        temp_df = raw_df.copy()
        if col_clean_dups:
            temp_df = temp_df.drop_duplicates()
        if col_impute_strategy in ["median", "mean"]:
            for col in temp_df.columns:
                if np.issubdtype(temp_df[col].dtype, np.number):
                    val = temp_df[col].median() if col_impute_strategy == "median" else temp_df[col].mean()
                    temp_df[col] = temp_df[col].fillna(val)
        elif col_impute_strategy == "drop_rows":
            temp_df = temp_df.dropna()
        elif col_impute_strategy == "custom" and custom_val:
            try:
                val_to_use = float(custom_val) if "." in custom_val else int(custom_val)
            except ValueError:
                val_to_use = custom_val
            temp_df = temp_df.fillna(val_to_use)

        renames = state.get("renames", {})
        if renames:
            temp_df = temp_df.rename(columns=renames)

        casts = state.get("casts", {})
        for col, cast_type in casts.items():
            current_col = renames.get(col, col)
            if current_col in temp_df.columns:
                try:
                    if cast_type == "int":
                        temp_df[current_col] = pd.to_numeric(temp_df[current_col], errors="coerce").fillna(0).astype(int)
                    elif cast_type == "float":
                        temp_df[current_col] = pd.to_numeric(temp_df[current_col], errors="coerce").astype(float)
                    elif cast_type == "string":
                        temp_df[current_col] = temp_df[current_col].astype(str)
                    elif cast_type == "datetime":
                        temp_df[current_col] = pd.to_datetime(temp_df[current_col], errors="coerce")
                    elif cast_type == "category":
                        temp_df[current_col] = temp_df[current_col].astype("category")
                except Exception as ex:
                    pass
        return temp_df

    cleaned_df = compute_cleaned_dataframe()

    # 4. Preview Pipeline Comparison
    st.divider()
    st.subheader("Preview Pipeline Comparison")
    st.write("Compare raw and transformed schemas and rows side-by-side prior to exporting.")
    
    col_prev_before, col_prev_after = st.columns(2)

    with col_prev_before:
        st.markdown(
            f'<div class="premium-card" style="border-left: 4px solid #EF4444; margin-bottom: 12px !important;">'
            f'<div style="font-size:12px;color:#6B7280;text-transform:uppercase;font-weight:600;">Raw Dataset (Before)</div>'
            f'<div style="font-size:20px;font-weight:700;margin-top:4px;color:#111111;">{raw_df.shape[0]} rows × {raw_df.shape[1]} cols</div>'
            f'</div>',
            unsafe_allow_html=True
        )
        st.dataframe(raw_df.head(10), use_container_width=True)

    with col_prev_after:
        st.markdown(
            f'<div class="premium-card" style="border-left: 4px solid #10B981; margin-bottom: 12px !important;">'
            f'<div style="font-size:12px;color:#6B7280;text-transform:uppercase;font-weight:600;">Cleaned Dataset (After)</div>'
            f'<div style="font-size:20px;font-weight:700;margin-top:4px;color:#111111;">{cleaned_df.shape[0]} rows × {cleaned_df.shape[1]} cols</div>'
            f'</div>',
            unsafe_allow_html=True
        )
        st.dataframe(cleaned_df.head(10), use_container_width=True)

    # 5. Save & Export Operations
    st.divider()
    st.subheader("Save & Export Operations")
    st.write("Log transformed catalog tables back into databases or download locally as CSV structures.")
    
    col_dl, col_db = st.columns(2)
    with col_dl:
        csv_buffer = io.StringIO()
        cleaned_df.to_csv(csv_buffer, index=False)
        csv_data = csv_buffer.getvalue()

        st.download_button(
            label="Download Clean CSV File",
            data=csv_data,
            file_name=f"{os.path.splitext(selected_filename)[0]}_cleaned.csv",
            mime="text/csv",
            use_container_width=True
        )

    with col_db:
        if st.button("Save Clean Dataset to Catalog", use_container_width=True):
            try:
                cleaned_filename = f"{os.path.splitext(selected_filename)[0]}_cleaned.parquet"
                cleaned_path = os.path.join(CLEANED_DIR, cleaned_filename)
                os.makedirs(CLEANED_DIR, exist_ok=True)
                cleaned_df.to_parquet(cleaned_path, compression="snappy")

                # Get size in bytes
                file_size_bytes = 0
                if os.path.exists(cleaned_path):
                    file_size_bytes = os.path.getsize(cleaned_path)

                db = SessionLocal()
                new_dataset = Dataset(
                    dataset_name=f"{os.path.splitext(selected_filename)[0]}_cleaned",
                    original_filename=selected_filename,
                    stored_filename=cleaned_filename,
                    file_size=file_size_bytes,
                    rows=len(cleaned_df),
                    columns=len(cleaned_df.columns),
                    status="Cleaned",
                    uploaded_by=state.get("email", "system"),
                    file_path=cleaned_path,
                    encoding="parquet",
                    delimiter=None,
                    is_active=False
                )
                db.add(new_dataset)
                db.commit()
                db.close()

                st.success(f"Cleaned dataset updated in workspace catalog! Path: {cleaned_path}")
                st.balloons()
            except Exception as e:
                st.error(f"Failed to catalog cleaned dataset: {str(e)}")
