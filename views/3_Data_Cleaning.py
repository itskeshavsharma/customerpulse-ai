"""
Phase 2 - Data Cleaning Workspace  (Production-quality implementation)
"""
import io
import os
import uuid
from datetime import datetime

import numpy as np
import pandas as pd
import streamlit as st

from config import CLEANED_DIR
from database.connection import SessionLocal
from models.dataset import Dataset
from utils.logger import logger
from utils.navigation import render_header
from utils.state import get_dataset_list_cached, get_session_state, load_file_cached

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_MISSING_STRATEGIES = {
    "mean":      "Mean  (numeric columns)",
    "median":    "Median  (numeric columns, recommended)",
    "mode":      "Mode  (most-frequent value)",
    "ffill":     "Forward Fill",
    "bfill":     "Backward Fill",
    "drop_rows": "Delete Rows with missing values",
    "custom":    "Custom fill value",
    "none":      "Keep nulls intact",
}

_DEDUP_OPTIONS = {
    "keep_first":  "Keep First Occurrence",
    "keep_last":   "Keep Last Occurrence",
    "remove_all":  "Remove All Duplicates",
}

_CAST_TYPES = ["int", "float", "str", "datetime", "bool", "category"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _fmt_size(b: int) -> str:
    if b < 1024:
        return f"{b} B"
    if b < 1024 ** 2:
        return f"{b / 1024:.1f} KB"
    return f"{b / (1024 ** 2):.1f} MB"


def _all_datasets_for_selector() -> list:
    db = SessionLocal()
    try:
        rows = db.query(Dataset).order_by(Dataset.upload_time.desc()).all()
        return [
            {
                "id": ds.id,
                "dataset_name": ds.dataset_name,
                "original_filename": ds.original_filename,
                "file_path": ds.file_path,
                "encoding": ds.encoding or "utf-8",
                "delimiter": ds.delimiter or ",",
                "file_size": ds.file_size,
                "rows": ds.rows,
                "columns": ds.columns,
                "upload_time": ds.upload_time,
                "is_active": ds.is_active,
            }
            for ds in rows
        ]
    finally:
        db.close()


def _apply_cleaning(raw_df, dedup_enabled, dedup_mode, missing_strategy,
                    custom_fill, renames, casts):
    """Apply cleaning operations. Returns (cleaned_df, cast_warnings)."""
    df = raw_df.copy()
    warnings = []

    # -- Deduplication -------------------------------------------------------
    if dedup_enabled:
        if dedup_mode == "keep_first":
            df = df.drop_duplicates(keep="first")
        elif dedup_mode == "keep_last":
            df = df.drop_duplicates(keep="last")
        elif dedup_mode == "remove_all":
            df = df.drop_duplicates(keep=False)

    # -- Missing values -------------------------------------------------------
    if missing_strategy == "mean":
        for col in df.select_dtypes(include=np.number).columns:
            df[col] = df[col].fillna(df[col].mean())
    elif missing_strategy == "median":
        for col in df.select_dtypes(include=np.number).columns:
            df[col] = df[col].fillna(df[col].median())
    elif missing_strategy == "mode":
        for col in df.columns:
            modes = df[col].mode()
            if not modes.empty:
                df[col] = df[col].fillna(modes[0])
    elif missing_strategy == "ffill":
        df = df.ffill()
    elif missing_strategy == "bfill":
        df = df.bfill()
    elif missing_strategy == "drop_rows":
        df = df.dropna()
    elif missing_strategy == "custom" and custom_fill.strip():
        try:
            fill_val = float(custom_fill) if "." in custom_fill else int(custom_fill)
        except ValueError:
            fill_val = custom_fill
        df = df.fillna(fill_val)

    # -- Rename columns -------------------------------------------------------
    if renames:
        df = df.rename(columns=renames)

    # -- Type casts (graceful) -----------------------------------------------
    for orig_col, cast_type in casts.items():
        col = renames.get(orig_col, orig_col)
        if col not in df.columns:
            warnings.append(f"Column '{col}' not found – skipping cast.")
            continue
        try:
            if cast_type == "int":
                conv = pd.to_numeric(df[col], errors="coerce")
                failed = int(conv.isna().sum()) - int(df[col].isna().sum())
                if failed > 0:
                    warnings.append(f"'{col}' → int: {failed} value(s) could not convert; set to 0.")
                df[col] = conv.fillna(0).astype(int)
            elif cast_type == "float":
                conv = pd.to_numeric(df[col], errors="coerce")
                failed = int(conv.isna().sum()) - int(df[col].isna().sum())
                if failed > 0:
                    warnings.append(f"'{col}' → float: {failed} value(s) could not convert; remain NaN.")
                df[col] = conv
            elif cast_type == "str":
                df[col] = df[col].astype(str)
            elif cast_type == "datetime":
                conv = pd.to_datetime(df[col], errors="coerce")
                failed = int(conv.isna().sum()) - int(df[col].isna().sum())
                if failed > 0:
                    warnings.append(f"'{col}' → datetime: {failed} value(s) could not parse; remain NaT.")
                df[col] = conv
            elif cast_type == "bool":
                df[col] = df[col].astype(bool)
            elif cast_type == "category":
                df[col] = df[col].astype("category")
        except Exception as ex:
            warnings.append(f"'{col}' → {cast_type}: conversion failed – {ex}")

    return df, warnings


def _save_to_library(cleaned_df, base_name, email, make_active, export_fmt="csv"):
    """Persist cleaned dataset. Returns (success, message)."""
    try:
        os.makedirs(CLEANED_DIR, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        uid = uuid.uuid4().hex[:6]
        safe = "".join(c for c in base_name if c.isalnum() or c in ("_", "-"))

        if export_fmt == "xlsx":
            fname = f"{safe}_cleaned_{ts}_{uid}.xlsx"
            fpath = os.path.join(CLEANED_DIR, fname)
            cleaned_df.to_excel(fpath, index=False)
            enc, delim = "EXCEL", None
        else:
            fname = f"{safe}_cleaned_{ts}_{uid}.csv"
            fpath = os.path.join(CLEANED_DIR, fname)
            cleaned_df.to_csv(fpath, index=False, encoding="utf-8")
            enc, delim = "UTF-8", ","

        fsize = os.path.getsize(fpath)

        db = SessionLocal()
        try:
            if make_active:
                db.query(Dataset).update({Dataset.is_active: False})
            new_ds = Dataset(
                dataset_name=f"{base_name}_cleaned",
                original_filename=fname,
                stored_filename=fname,
                file_size=fsize,
                rows=len(cleaned_df),
                columns=len(cleaned_df.columns),
                status="Cleaned",
                uploaded_by=email,
                file_path=fpath,
                encoding=enc,
                delimiter=delim,
                is_active=make_active,
            )
            db.add(new_ds)
            db.commit()
        finally:
            db.close()

        get_dataset_list_cached.clear()
        return True, f"Saved as **{fname}** ({_fmt_size(fsize)})"
    except Exception as e:
        logger.error(f"Save to library failed: {e}")
        return False, str(e)


# ---------------------------------------------------------------------------
# Main Render
# ---------------------------------------------------------------------------
def render():
    render_header("Data Cleaning")
    st.markdown("<div style='margin-top:4px;'></div>", unsafe_allow_html=True)
    st.title("Data Cleaning Workspace")
    st.write(
        "Deduplicate observations, impute missing values, rename columns, "
        "cast datatypes, and export production-ready datasets."
    )

    state = get_session_state()
    email = state.get("email", "system")

    # State init
    for key, default in [
        ("dc_renames", {}),
        ("dc_casts", {}),
        ("dc_cast_warnings", []),
        ("dc_selected_ds_id", None),
    ]:
        if key not in state:
            state[key] = default

    # -----------------------------------------------------------------------
    # SECTION 1 — Dataset Selection
    # -----------------------------------------------------------------------
    st.divider()
    st.subheader("Dataset Selection")

    all_datasets = _all_datasets_for_selector()
    if not all_datasets:
        st.info("No datasets found. Upload a dataset in the **Dataset Management** page first.")
        st.stop()

    ds_labels = [
        f"{'★ ' if ds['is_active'] else ''}{ds['dataset_name']}  ({ds['original_filename']})"
        for ds in all_datasets
    ]
    ds_ids = [ds["id"] for ds in all_datasets]

    default_idx = 0
    if state["dc_selected_ds_id"] in ds_ids:
        default_idx = ds_ids.index(state["dc_selected_ds_id"])
    else:
        for i, ds in enumerate(all_datasets):
            if ds["is_active"]:
                default_idx = i
                break

    chosen_idx = st.selectbox(
        "Select dataset to clean",
        options=range(len(ds_labels)),
        format_func=lambda i: ds_labels[i],
        index=default_idx,
        label_visibility="collapsed",
        key="dc_ds_selector",
    )
    chosen_meta = all_datasets[chosen_idx]
    state["dc_selected_ds_id"] = chosen_meta["id"]

    fp = chosen_meta["file_path"]
    if not os.path.exists(fp):
        st.error(f"File not found on disk: `{fp}`. Please re-upload this dataset.")
        st.stop()

    try:
        raw_df = load_file_cached(fp, chosen_meta["encoding"], chosen_meta["delimiter"])
    except Exception as e:
        st.error(f"Failed to load dataset: {e}")
        st.stop()

    if raw_df is None or raw_df.empty:
        st.error("The selected dataset is empty or unreadable.")
        st.stop()

    # Dataset Summary Card
    missing_total = int(raw_df.isnull().sum().sum())
    dup_total     = int(raw_df.duplicated().sum())
    numeric_cols  = list(raw_df.select_dtypes(include=np.number).columns)
    cat_cols      = list(raw_df.select_dtypes(exclude=np.number).columns)

    mt_cls = "preview-kpi-value-warn" if missing_total > 0 else "preview-kpi-value-ok"
    dt_cls = "preview-kpi-value-warn" if dup_total > 0 else "preview-kpi-value-ok"

    st.markdown(
        f'<div class="premium-card" style="margin-top:14px;">'
        f'<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:12px;">'
        f'Dataset Summary &mdash; <span style="color:#4F46E5;">{chosen_meta["dataset_name"]}</span></div>'
        f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:10px;">'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Total Rows</div>'
        f'<div class="preview-kpi-value">{raw_df.shape[0]:,}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Total Columns</div>'
        f'<div class="preview-kpi-value">{raw_df.shape[1]}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Missing Values</div>'
        f'<div class="{mt_cls}">{missing_total:,}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Duplicate Rows</div>'
        f'<div class="{dt_cls}">{dup_total:,}</div></div>'
        f'</div>'
        f'<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:10px;">'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Numeric Columns</div>'
        f'<div class="preview-kpi-value">{len(numeric_cols)}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Text/Category Cols</div>'
        f'<div class="preview-kpi-value">{len(cat_cols)}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">File Size</div>'
        f'<div class="preview-kpi-value">{_fmt_size(chosen_meta["file_size"])}</div></div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    # -----------------------------------------------------------------------
    # SECTION 2 — Cleaning Operations
    # -----------------------------------------------------------------------
    st.divider()
    st.subheader("Cleaning Operations")

    op_col1, op_col2 = st.columns(2)

    with op_col1:
        st.markdown("**Duplicate Row Removal**")
        dedup_enabled = st.checkbox("Enable deduplication", value=True, key="dc_dedup_chk")
        if dedup_enabled:
            dedup_mode = st.selectbox(
                "Deduplication strategy",
                options=list(_DEDUP_OPTIONS.keys()),
                format_func=lambda k: _DEDUP_OPTIONS[k],
                key="dc_dedup_mode",
                label_visibility="collapsed",
            )
        else:
            dedup_mode = "keep_first"

    with op_col2:
        st.markdown("**Missing Values Strategy**")
        missing_strategy = st.selectbox(
            "Missing value strategy",
            options=list(_MISSING_STRATEGIES.keys()),
            format_func=lambda k: _MISSING_STRATEGIES[k],
            key="dc_missing_strategy",
            label_visibility="collapsed",
        )
        custom_fill = ""
        if missing_strategy == "custom":
            custom_fill = st.text_input(
                "Custom fill value",
                key="dc_custom_fill",
                placeholder="e.g.  0  or  N/A",
            )

    # -----------------------------------------------------------------------
    # SECTION 3 — Transformation Options
    # -----------------------------------------------------------------------
    st.divider()
    st.subheader("Transformation Options")

    tab_renames, tab_casts = st.tabs(["Rename Columns", "Convert Data Types"])

    with tab_renames:
        col_sel, col_new, col_btn = st.columns([2, 2, 1])
        with col_sel:
            rename_target = st.selectbox(
                "Column to rename",
                options=list(raw_df.columns),
                key="dc_rename_col",
                label_visibility="collapsed",
            )
        with col_new:
            rename_new = st.text_input(
                "New column name",
                placeholder="e.g. TransactionAmount",
                key="dc_rename_new",
            )
        with col_btn:
            st.write("")
            if st.button("Add Rename", use_container_width=True, key="dc_add_rename_btn"):
                new_name = rename_new.strip()
                existing_vals = [v for k, v in state["dc_renames"].items() if k != rename_target]
                if not new_name:
                    st.warning("Please enter a new column name.")
                elif not new_name.replace("_", "").replace(" ", "").isidentifier():
                    st.error(f"'{new_name}' is not a valid identifier. Use letters, digits and underscores only.")
                elif new_name in raw_df.columns and new_name != rename_target:
                    st.error(f"'{new_name}' already exists as a column in this dataset.")
                elif new_name in existing_vals:
                    st.error(f"'{new_name}' is already used by another rename rule.")
                else:
                    state["dc_renames"][rename_target] = new_name
                    st.success(f"Rename rule added: {rename_target} -> {new_name}")

        if state["dc_renames"]:
            st.markdown("**Active Rename Rules:**")
            rename_to_remove = None
            for orig, new in list(state["dc_renames"].items()):
                r1, r2 = st.columns([6, 1])
                with r1:
                    st.code(f"{orig}  ->  {new}")
                with r2:
                    if st.button("X", key=f"dc_rem_rename_{orig}", use_container_width=True):
                        rename_to_remove = orig
            if rename_to_remove:
                del state["dc_renames"][rename_to_remove]
                st.rerun()

    with tab_casts:
        col_c_sel, col_c_type, col_c_btn = st.columns([2, 2, 1])
        with col_c_sel:
            cast_target = st.selectbox(
                "Column to cast",
                options=list(raw_df.columns),
                key="dc_cast_col",
                label_visibility="collapsed",
            )
        with col_c_type:
            cast_type = st.selectbox(
                "Target data type",
                options=_CAST_TYPES,
                key="dc_cast_type",
                label_visibility="collapsed",
            )
        with col_c_btn:
            st.write("")
            if st.button("Add Cast", use_container_width=True, key="dc_add_cast_btn"):
                state["dc_casts"][cast_target] = cast_type
                st.success(f"Cast rule added: {cast_target} -> {cast_type}")

        if state["dc_casts"]:
            st.markdown("**Active Cast Rules:**")
            cast_to_remove = None
            for col, ctype in list(state["dc_casts"].items()):
                c1, c2 = st.columns([6, 1])
                with c1:
                    st.code(f"{col}  ->  {ctype}")
                with c2:
                    if st.button("X", key=f"dc_rem_cast_{col}", use_container_width=True):
                        cast_to_remove = col
            if cast_to_remove:
                del state["dc_casts"][cast_to_remove]
                st.rerun()

    # Reset button
    st.markdown("<div style='margin-top:8px;'></div>", unsafe_allow_html=True)
    if st.button("Reset All Cleaning Operations", key="dc_reset_btn"):
        state["dc_renames"] = {}
        state["dc_casts"] = {}
        state["dc_cast_warnings"] = []
        st.success("All cleaning operations reset.")
        st.rerun()

    # -----------------------------------------------------------------------
    # Compute cleaned dataframe
    # -----------------------------------------------------------------------
    cleaned_df, cast_warnings = _apply_cleaning(
        raw_df=raw_df,
        dedup_enabled=dedup_enabled,
        dedup_mode=dedup_mode,
        missing_strategy=missing_strategy,
        custom_fill=custom_fill,
        renames=state["dc_renames"],
        casts=state["dc_casts"],
    )
    state["dc_cast_warnings"] = cast_warnings

    # -----------------------------------------------------------------------
    # SECTION 4 — Cleaning Summary Card
    # -----------------------------------------------------------------------
    st.divider()
    st.subheader("Cleaning Summary")

    rows_removed  = raw_df.shape[0] - cleaned_df.shape[0]
    cols_renamed  = len(state["dc_renames"])
    cols_cast     = len(state["dc_casts"])
    miss_before   = int(raw_df.isnull().sum().sum())
    miss_after    = int(cleaned_df.isnull().sum().sum())
    miss_fixed    = max(0, miss_before - miss_after)

    rr_cls = "preview-kpi-value-warn" if rows_removed > 0 else "preview-kpi-value-ok"
    mf_cls = "preview-kpi-value-ok" if miss_fixed > 0 else "preview-kpi-value"
    ma_cls = "preview-kpi-value-warn" if miss_after > 0 else "preview-kpi-value-ok"

    st.markdown(
        f'<div class="premium-card">'
        f'<div style="font-size:13px;font-weight:700;color:#0F172A;margin-bottom:12px;">Cleaning Summary</div>'
        f'<div style="display:grid;grid-template-columns:repeat(5,1fr);gap:10px;">'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Rows Removed</div>'
        f'<div class="{rr_cls}">{rows_removed:,}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Cols Renamed</div>'
        f'<div class="preview-kpi-value">{cols_renamed}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Casts Applied</div>'
        f'<div class="preview-kpi-value">{cols_cast}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Missing Fixed</div>'
        f'<div class="{mf_cls}">{miss_fixed:,}</div></div>'
        f'<div class="preview-kpi-card"><div class="preview-kpi-label">Missing Remaining</div>'
        f'<div class="{ma_cls}">{miss_after:,}</div></div>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    if cast_warnings:
        st.markdown("<div style='margin-top:8px;'></div>", unsafe_allow_html=True)
        for w in cast_warnings:
            st.warning(f"Type Cast Warning: {w}")

    # -----------------------------------------------------------------------
    # SECTION 5 — Before vs After Preview with Change Highlighting
    # -----------------------------------------------------------------------
    st.divider()
    st.subheader("Before vs After Preview")
    st.caption("First 20 rows. Green-highlighted columns are renamed or recast.")

    PREVIEW_ROWS = 20
    col_before, col_after = st.columns(2)

    with col_before:
        st.markdown(
            f'<div class="premium-card" style="border-left:4px solid #EF4444;">'
            f'<div style="font-size:11px;color:#64748B;font-weight:600;text-transform:uppercase;">Raw Dataset — Before</div>'
            f'<div style="font-size:18px;font-weight:700;color:#0F172A;margin-top:2px;">'
            f'{raw_df.shape[0]:,} rows x {raw_df.shape[1]} cols</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        st.dataframe(raw_df.head(PREVIEW_ROWS), use_container_width=True, hide_index=True)

    with col_after:
        st.markdown(
            f'<div class="premium-card" style="border-left:4px solid #10B981;">'
            f'<div style="font-size:11px;color:#64748B;font-weight:600;text-transform:uppercase;">Cleaned Dataset — After</div>'
            f'<div style="font-size:18px;font-weight:700;color:#0F172A;margin-top:2px;">'
            f'{cleaned_df.shape[0]:,} rows x {cleaned_df.shape[1]} cols</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        changed_cols = set(state["dc_renames"].values()) | {
            state["dc_renames"].get(c, c) for c in state["dc_casts"].keys()
        }
        preview_clean = cleaned_df.head(PREVIEW_ROWS)

        def _highlight_changed(df_styled):
            css = "background-color: #D1FAE5; color: #065F46; font-weight: 600;"
            styles = pd.DataFrame("", index=df_styled.index, columns=df_styled.columns)
            for col in df_styled.columns:
                if col in changed_cols:
                    styles[col] = css
            return styles

        try:
            styled = preview_clean.style.apply(_highlight_changed, axis=None)
            st.dataframe(styled, use_container_width=True, hide_index=True)
        except Exception:
            st.dataframe(preview_clean, use_container_width=True, hide_index=True)

    if changed_cols:
        cols_list = ", ".join(sorted(changed_cols))
        st.markdown(
            f'<div style="font-size:11px;color:#065F46;background:#D1FAE5;'
            f'border-radius:6px;padding:6px 10px;margin-top:4px;display:inline-block;">'
            f'Highlighted columns: {cols_list}</div>',
            unsafe_allow_html=True,
        )

    # -----------------------------------------------------------------------
    # SECTION 6 — Export & Save Operations
    # -----------------------------------------------------------------------
    st.divider()
    st.subheader("Export & Save")
    st.write("Download the cleaned dataset locally, or save it permanently to the Dataset Library.")

    # Build buffers once
    csv_buf = io.StringIO()
    cleaned_df.to_csv(csv_buf, index=False)
    csv_bytes = csv_buf.getvalue().encode("utf-8")

    xlsx_buf = io.BytesIO()
    with pd.ExcelWriter(xlsx_buf, engine="openpyxl") as writer:
        cleaned_df.to_excel(writer, index=False, sheet_name="Cleaned")
    xlsx_bytes = xlsx_buf.getvalue()

    base_name = os.path.splitext(chosen_meta["original_filename"])[0]

    dl_c1, dl_c2, dl_c3, dl_c4 = st.columns(4)

    with dl_c1:
        st.download_button(
            label="Download CSV",
            data=csv_bytes,
            file_name=f"{base_name}_cleaned.csv",
            mime="text/csv",
            use_container_width=True,
            key="dc_dl_csv",
        )

    with dl_c2:
        st.download_button(
            label="Download Excel",
            data=xlsx_bytes,
            file_name=f"{base_name}_cleaned.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key="dc_dl_xlsx",
        )

    with dl_c3:
        save_fmt = st.selectbox(
            "Save format",
            options=["csv", "xlsx"],
            format_func=lambda x: "CSV" if x == "csv" else "Excel (.xlsx)",
            key="dc_save_fmt",
            label_visibility="collapsed",
        )

    with dl_c4:
        make_active = st.checkbox(
            "Set as Active Dataset", value=True, key="dc_make_active"
        )

    st.markdown("<div style='margin-top:4px;'></div>", unsafe_allow_html=True)

    if st.button("Save Clean Dataset to Library", use_container_width=True, key="dc_save_btn"):
        with st.spinner("Saving cleaned dataset to library..."):
            ok, msg = _save_to_library(
                cleaned_df=cleaned_df,
                base_name=chosen_meta["dataset_name"],
                email=email,
                make_active=make_active,
                export_fmt=save_fmt,
            )
        if ok:
            state.pop("active_dataset_info", None)
            st.success(f"Cleaned dataset saved! {msg}")
            st.balloons()
        else:
            st.error(f"Failed to save dataset: {msg}")
