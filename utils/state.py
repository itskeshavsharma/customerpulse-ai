import streamlit as st
import os
import pandas as pd
from database.connection import SessionLocal
from models.dataset import Dataset
from services.analytics_service import generate_synthetic_analytics_data

from utils.session_manager import validate_and_restore_session, update_persistent_session_data, create_persistent_session

def get_session_state():
    if "app_state" not in st.session_state:
        st.session_state["app_state"] = {}
    
    state = st.session_state["app_state"]
    
    # Auto-restore persistent session if st.session_state is fresh/cleared (e.g. browser refresh)
    if not state.get("authenticated", False):
        session_info = validate_and_restore_session()
        if session_info:
            state["authenticated"] = True
            state["email"] = session_info["email"]
            state["role"] = session_info["role"]
            state["session_token"] = session_info["session_id"]
            if session_info.get("extra_data"):
                for k, v in session_info["extra_data"].items():
                    if k not in state:
                        state[k] = v
            # Set default page if not present
            if "current_page" not in st.session_state:
                st.session_state["current_page"] = state.get("saved_current_page", "vendor_dashboard" if session_info["role"] == "Vendor" else "dashboard")
                
    return state


def verify_authentication():
    state = get_session_state()
    if not state.get("authenticated", False):
        st.warning("⚠️ Access Denied. Please authenticate on the main portal.")
        st.markdown("[Go to Authentication Gateway](file:///)")
        st.stop()

def verify_role(allowed_roles: list[str]):
    verify_authentication()
    state = get_session_state()
    role = state.get("role", "Analyst")
    if role not in allowed_roles:
        st.error(f"⚠️ Permission Denied. Your role '{role}' is not authorized to view this page.")
        st.info(f"Authorized roles for this page: {', '.join(allowed_roles)}")
        st.stop()

@st.cache_data
def load_file_cached(file_path: str, encoding: str = 'utf-8', delimiter: str = ','):
    """Load a CSV or Excel file and cache the resulting DataFrame."""
    if file_path.endswith(('.xlsx', '.xls')):
        return pd.read_excel(file_path)
    else:
        return pd.read_csv(file_path, encoding=encoding, sep=delimiter)

@st.cache_data
def get_dataset_list_cached():
    """Retrieve all datasets in database and cache the list in memory."""
    db = SessionLocal()
    try:
        datasets = db.query(Dataset).all()
        # Return serializable records
        return [
            {
                "id": ds.id,
                "dataset_name": ds.dataset_name,
                "original_filename": ds.original_filename,
                "file_path": ds.file_path,
                "encoding": ds.encoding,
                "delimiter": ds.delimiter,
                "is_active": ds.is_active
            }
            for ds in datasets
        ]
    except Exception:
        return []
    finally:
        db.close()

def get_current_active_dataframe(db_session=None):
    """
    Returns (dataset_name, df_raw)
    Uses session state to cache active dataset metadata, preventing SQLite connection queries on navigation.
    """
    state = get_session_state()
    active_info = state.get("active_dataset_info")

    if active_info is None:
        close_db = False
        if db_session is None:
            db_session = SessionLocal()
            close_db = True
        try:
            active_ds = db_session.query(Dataset).filter(Dataset.is_active == True).first()
            if active_ds:
                active_info = {
                    "dataset_name": active_ds.dataset_name,
                    "file_path": active_ds.file_path,
                    "encoding": active_ds.encoding or 'utf-8',
                    "delimiter": active_ds.delimiter or ','
                }
                state["active_dataset_info"] = active_info
            else:
                active_info = "demo"
                state["active_dataset_info"] = active_info
        except Exception:
            active_info = "demo"
        finally:
            if close_db and db_session:
                db_session.close()

    if active_info == "demo" or active_info is None:
        return "Demo Analytics Dataset", generate_synthetic_analytics_data()

    file_path = active_info["file_path"]
    if os.path.exists(file_path):
        df = load_file_cached(file_path, active_info["encoding"], active_info["delimiter"])
        return active_info["dataset_name"], df

    return "Demo Analytics Dataset", generate_synthetic_analytics_data()
