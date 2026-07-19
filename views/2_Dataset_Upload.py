import os
import io
import streamlit as st
import pandas as pd
from datetime import datetime
from utils.navigation import render_header
from utils.state import get_session_state, get_dataset_list_cached
from services.dataset_service import save_uploaded_file, set_active_dataset, delete_dataset
from database.connection import SessionLocal
from models.dataset import Dataset
from utils.logger import logger


# ── Helpers ──────────────────────────────────────────────────────────────────

def _fmt_size(b: int) -> str:
    if b < 1024:
        return f"{b} B"
    if b < 1024 * 1024:
        return f"{b / 1024:.1f} KB"
    return f"{b / (1024 * 1024):.1f} MB"


def _load_df(file_path: str) -> pd.DataFrame | None:
    """Load any supported file format: CSV, Excel, or Parquet."""
    try:
        ext = os.path.splitext(file_path)[1].lower()
        if ext in [".xlsx", ".xls"]:
            return pd.read_excel(file_path)
        if ext == ".parquet":
            return pd.read_parquet(file_path)
        # CSV — try common encodings
        for enc in ["utf-8", "latin1", "cp1252", "iso-8859-1"]:
            try:
                df = pd.read_csv(file_path, encoding=enc)
                if not df.empty:
                    return df
            except Exception:
                continue
        return None
    except Exception as e:
        logger.error(f"Failed to load dataframe: {e}")
        return None


def _divider(label: str):
    """Render a labelled section divider using CSS classes (no multi-line inline styles)."""
    st.markdown(
        f'<div class="section-divider">'
        f'<div class="section-divider-line"></div>'
        f'<span class="section-divider-label">{label}</span>'
        f'<div class="section-divider-line"></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ── Main Render ───────────────────────────────────────────────────────────────

def render():
    render_header("Dataset Upload")
    st.markdown("<div style='margin-top:10px;'></div>", unsafe_allow_html=True)
    st.title("Dataset Upload & Library")
    st.write(
        "Upload CSV or Excel files to build your dataset library. "
        "Preview data at a glance and launch transformations from here."
    )

    state = get_session_state()
    email = state.get("email", "analyst@company.com")
    db = SessionLocal()

    # Upload key — incremented after each successful upload to reset the file uploader widget
    if "upload_key" not in st.session_state:
        st.session_state["upload_key"] = 0

    # ── Action handlers (run before any rendering) ───────────────────────────

    if "delete_confirmed_id" in st.session_state:
        ds_id = st.session_state.pop("delete_confirmed_id")
        if st.session_state.get("preview_dataset_id") == ds_id:
            st.session_state.pop("preview_dataset_id", None)
        if delete_dataset(ds_id):
            state.pop("active_dataset_info", None)
            get_dataset_list_cached.clear()
            st.success("Dataset deleted successfully.")
            st.rerun()
        else:
            st.error("Failed to delete dataset.")

    # ── STEP 1 — UPLOAD ──────────────────────────────────────────────────────
    _divider("Step 1 — Upload Dataset")

    st.markdown('<div class="premium-card">', unsafe_allow_html=True)
    st.markdown(
        '<div class="premium-dropzone">'
        '<div style="display:flex;justify-content:center;margin-bottom:12px;">'
        '<svg width="36" height="36" viewBox="0 0 24 24" fill="none" stroke="#111111" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
        '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/>'
        '<path d="M12 12v9"/><path d="m16 16-4-4-4 4"/>'
        '</svg></div>'
        '<h4 style="font-size:15px;font-weight:700;color:#111111;margin-bottom:4px;">Drag and drop your dataset here</h4>'
        '<p style="font-size:11px;color:#6B7280;margin-bottom:0;">Accepted formats: CSV, XLSX, XLS &nbsp;&middot;&nbsp; Max size: 50 MB</p>'
        '</div>',
        unsafe_allow_html=True,
    )

    uploaded_file = st.file_uploader(
        "Choose a dataset file",
        type=["csv", "xlsx", "xls"],
        label_visibility="collapsed",
        key=f"dataset_file_uploader_{st.session_state['upload_key']}",
    )
    st.markdown("</div>", unsafe_allow_html=True)

    if uploaded_file is not None:
        with st.spinner("Validating and saving file…"):
            result = save_uploaded_file(uploaded_file, email=email)

        if result["success"]:
            state.pop("active_dataset_info", None)
            get_dataset_list_cached.clear()
            # Increment key to force file uploader to reset (clears the widget)
            st.session_state["upload_key"] += 1
            st.success(f"Upload successful! **'{result['dataset_name']}'** has been added to your library.")
            st.rerun()
        else:
            err = result["error"]
            if "Duplicate" in err:
                st.warning(
                    "This file is already in your library. You can preview or transform it below."
                )
            else:
                st.error(f"Upload failed: {err}")

    # ── Delete confirmation dialog ────────────────────────────────────────────
    if "delete_confirm_id" in st.session_state:
        del_id = st.session_state["delete_confirm_id"]
        ds_to_del = db.query(Dataset).filter(Dataset.id == del_id).first()
        if ds_to_del:
            st.markdown('<div class="premium-card" style="border:2px solid #EF4444;margin-top:16px;">', unsafe_allow_html=True)
            st.warning(
                f"Confirm deletion of **'{ds_to_del.dataset_name}'**? "
                "This will permanently remove the file and its record."
            )
            col_yes, col_no, _ = st.columns([1, 1, 2])
            with col_yes:
                if st.button("Yes, Delete", key="confirm_delete_yes_btn", use_container_width=True):
                    st.session_state["delete_confirmed_id"] = del_id
                    st.session_state.pop("delete_confirm_id", None)
                    st.rerun()
            with col_no:
                if st.button("Cancel", key="confirm_delete_no_btn", use_container_width=True):
                    st.session_state.pop("delete_confirm_id", None)
                    st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)

    # ── STEP 2 — DATASET LIBRARY ─────────────────────────────────────────────
    _divider("Step 2 — Dataset Library")

    datasets = db.query(Dataset).order_by(Dataset.upload_time.desc()).all()

    if not datasets:
        st.markdown(
            '<div class="premium-card">'
            '<div class="empty-library">'
            '<div class="empty-library-title">No datasets uploaded yet</div>'
            '<div class="empty-library-sub">Upload a CSV or Excel file above to begin building your library.</div>'
            '</div></div>',
            unsafe_allow_html=True,
        )
    else:
        today = datetime.now().date()

        for i in range(0, len(datasets), 3):
            cols = st.columns(3)
            for j in range(3):
                if i + j >= len(datasets):
                    break
                ds = datasets[i + j]

                is_active = ds.is_active
                status_dot_cls = "ds-status-dot-active" if is_active else "ds-status-dot-inactive"
                status_txt_cls = "ds-status-active" if is_active else "ds-status-inactive"
                status_label   = "Active" if is_active else "Inactive"
                enc_val        = (ds.encoding or "N/A").upper()
                upload_date    = ds.upload_time.date()
                time_str       = (
                    f"Today at {ds.upload_time.strftime('%H:%M')}"
                    if upload_date == today
                    else ds.upload_time.strftime("%b %d, %Y · %H:%M")
                )
                size_str  = _fmt_size(ds.file_size)
                dims_str  = f"{ds.rows:,} rows × {ds.columns} cols"
                fname     = ds.original_filename
                dsname    = ds.dataset_name.upper()

                with cols[j]:
                    # ── Dataset card HTML — all style attrs on single lines ─
                    st.markdown(
                        f'<div class="kpi-card" style="margin-bottom:12px;">'
                        f'<div class="kpi-header">'
                        f'<span>{dsname}</span>'
                        f'<span style="display:inline-flex;align-items:center;font-size:10px;font-weight:600;">'
                        f'<span class="{status_dot_cls}"></span>'
                        f'<span class="{status_txt_cls}">{status_label}</span>'
                        f'</span>'
                        f'</div>'
                        f'<div class="ds-card-filename" title="{fname}">{fname}</div>'
                        f'<div class="ds-card-time">{time_str}</div>'
                        f'<div class="ds-card-meta-grid">'
                        f'<div><span class="ds-card-meta-label">File Size</span><span class="ds-card-meta-value">{size_str}</span></div>'
                        f'<div><span class="ds-card-meta-label">Dimensions</span><span class="ds-card-meta-value">{dims_str}</span></div>'
                        f'<div><span class="ds-card-meta-label">Encoding</span><span class="ds-card-meta-value">{enc_val}</span></div>'
                        f'<div><span class="ds-card-meta-label">Status</span><span class="{status_txt_cls}">{status_label}</span></div>'
                        f'</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                    # ── Buttons: Row 1 → Preview | Transform  |  Row 2 → Delete ──
                    btn1, btn2 = st.columns(2)

                    with btn1:
                        is_previewing = st.session_state.get("preview_dataset_id") == ds.id
                        preview_lbl = "Hide Preview" if is_previewing else "Preview"
                        if st.button(preview_lbl, key=f"prev_btn_{ds.id}", use_container_width=True):
                            if is_previewing:
                                st.session_state.pop("preview_dataset_id", None)
                            else:
                                st.session_state["preview_dataset_id"] = ds.id
                            st.rerun()

                    with btn2:
                        if st.button("Transform", key=f"transform_btn_{ds.id}", use_container_width=True):
                            set_active_dataset(ds.id)
                            state.pop("active_dataset_info", None)
                            get_dataset_list_cached.clear()
                            st.session_state["current_page"] = "data_cleaning"
                            st.rerun()

                    # Delete — full width, secondary style
                    st.markdown('<div class="secondary-btn-mock">', unsafe_allow_html=True)
                    if st.button("Delete", key=f"del_btn_{ds.id}", use_container_width=True):
                        st.session_state["delete_confirm_id"] = ds.id
                        st.session_state.pop("preview_dataset_id", None)
                        st.rerun()
                    st.markdown("</div>", unsafe_allow_html=True)

                    st.markdown("<div style='margin-top:8px;'></div>", unsafe_allow_html=True)

    # ── STEP 3 — DATASET PREVIEW ─────────────────────────────────────────────
    preview_id = st.session_state.get("preview_dataset_id")
    if preview_id:
        preview_ds = db.query(Dataset).filter(Dataset.id == preview_id).first()

        if preview_ds:
            _divider(f"Step 3 — Preview · {preview_ds.dataset_name}")

            df = _load_df(preview_ds.file_path)

            if df is None:
                st.error("Could not load the dataset file. It may have been moved or corrupted.")
            else:
                total_rows   = len(df)
                total_cols   = len(df.columns)
                missing_vals = int(df.isnull().sum().sum())
                dup_rows     = int(df.duplicated().sum())

                miss_cls = "preview-kpi-value-warn" if missing_vals > 0 else "preview-kpi-value-ok"
                dup_cls  = "preview-kpi-value-warn" if dup_rows > 0 else "preview-kpi-value-ok"

                # ── Summary KPI cards ──────────────────────────────────────
                m1, m2, m3, m4 = st.columns(4)
                with m1:
                    st.markdown(
                        f'<div class="preview-kpi-card">'
                        f'<div class="preview-kpi-label">Total Rows</div>'
                        f'<div class="preview-kpi-value">{total_rows:,}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with m2:
                    st.markdown(
                        f'<div class="preview-kpi-card">'
                        f'<div class="preview-kpi-label">Total Columns</div>'
                        f'<div class="preview-kpi-value">{total_cols}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with m3:
                    st.markdown(
                        f'<div class="preview-kpi-card">'
                        f'<div class="preview-kpi-label">Missing Values</div>'
                        f'<div class="{miss_cls}">{missing_vals:,}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
                with m4:
                    st.markdown(
                        f'<div class="preview-kpi-card">'
                        f'<div class="preview-kpi-label">Duplicate Rows</div>'
                        f'<div class="{dup_cls}">{dup_rows:,}</div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

                st.markdown("<div style='margin-top:20px;'></div>", unsafe_allow_html=True)

                # ── Column Schema table ────────────────────────────────────
                st.markdown('<div class="premium-card">', unsafe_allow_html=True)
                st.markdown(
                    '<div style="font-size:13px;font-weight:700;color:#111111;margin-bottom:14px;">Column Schema</div>',
                    unsafe_allow_html=True,
                )
                schema_rows = []
                for col in df.columns:
                    m_count = int(df[col].isnull().sum())
                    m_pct   = f"{(m_count / total_rows * 100):.1f}%" if total_rows > 0 else "0%"
                    schema_rows.append({
                        "Column": col,
                        "Data Type": str(df[col].dtype),
                        "Missing": m_count,
                        "Missing %": m_pct,
                        "Unique": int(df[col].nunique()),
                    })
                st.dataframe(pd.DataFrame(schema_rows), use_container_width=True, hide_index=True)
                st.markdown("</div>", unsafe_allow_html=True)

                # ── First 10 rows ──────────────────────────────────────────
                st.markdown('<div class="premium-card">', unsafe_allow_html=True)
                st.markdown(
                    f'<div style="font-size:13px;font-weight:700;color:#111111;margin-bottom:14px;">'
                    f'First 10 Rows &nbsp;<span style="font-size:11px;font-weight:500;color:#9CA3AF;">'
                    f'(showing 10 of {total_rows:,})</span></div>',
                    unsafe_allow_html=True,
                )
                st.dataframe(df.head(10), use_container_width=True, hide_index=True)
                st.markdown("</div>", unsafe_allow_html=True)

                # ── Action row: Download CSV + Start Transformation ───────
                dl_col, cta_col, _ = st.columns([1, 1, 2])
                with dl_col:
                    csv_buf = io.StringIO()
                    df.to_csv(csv_buf, index=False)
                    dl_name = os.path.splitext(preview_ds.original_filename)[0] + "_preview.csv"
                    st.download_button(
                        label="Download CSV",
                        data=csv_buf.getvalue(),
                        file_name=dl_name,
                        mime="text/csv",
                        use_container_width=True,
                        key="preview_download_btn",
                    )
                with cta_col:
                    if st.button("Start Transformation →", key="preview_transform_btn", use_container_width=True):
                        set_active_dataset(preview_ds.id)
                        state.pop("active_dataset_info", None)
                        get_dataset_list_cached.clear()
                        st.session_state["current_page"] = "data_cleaning"
                        st.rerun()

    db.close()
