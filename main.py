import importlib
from datetime import datetime
import streamlit as st
from sqlalchemy import inspect, text

from config import APP_NAME
from database.connection import Base, engine, SessionLocal
from models.anomaly import Anomaly
from models.dataset import Dataset
from models.decision import Decision
from models.user import User
from models.vendor import Vendor
from models.product import Product
from models.stock_movement import StockMovement
from models.order import Order
from services.auth_service import authenticate_user, register_user, reset_password, seed_default_users
from services.order_service import seed_mock_orders
from services.vendor_service import register_vendor
from utils.logger import logger
from utils.navigation import render_sidebar
from utils.state import get_session_state
from utils.theme import load_theme


def initialize_database():
    try:
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        if "datasets" in tables:
            columns = [column["name"] for column in inspector.get_columns("datasets")]
            if "is_active" not in columns or "dataset_name" not in columns:
                logger.info("Outdated datasets schema detected. Recreating datasets table.")
                Dataset.__table__.drop(bind=engine)
                
        # Safe SQLite migration for products table
        if "products" in tables:
            product_columns = [column["name"] for column in inspector.get_columns("products")]
            with engine.begin() as conn:
                if "min_stock" not in product_columns:
                    conn.execute(text("ALTER TABLE products ADD COLUMN min_stock INTEGER DEFAULT 10"))
                    logger.info("Added min_stock column to products table.")
                if "max_stock" not in product_columns:
                    conn.execute(text("ALTER TABLE products ADD COLUMN max_stock INTEGER DEFAULT 100"))
                    logger.info("Added max_stock column to products table.")
                if "warehouse" not in product_columns:
                    conn.execute(text("ALTER TABLE products ADD COLUMN warehouse TEXT DEFAULT 'Main Warehouse'"))
                    logger.info("Added warehouse column to products table.")
                    
        Base.metadata.create_all(bind=engine)
        seed_default_users()
        seed_mock_orders()
    except Exception as error:
        logger.error(f"Error during database initialization: {error}")


# --- Page Configuration ---
st.set_page_config(
    page_title=APP_NAME,
    page_icon="S",
    layout="wide",
    initial_sidebar_state="expanded",
)
load_theme()
initialize_database()


def render_login():
    """Render a unified, premium single-card authentication screen."""
    state = get_session_state()
    if "auth_view" not in state:
        state["auth_view"] = "login"

    view = state.get("auth_view", "login")

    # --- MONOCHROME PREMIUM CSS OVERRIDES ---
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap');
        
        /* Global Canvas Setting */
        html, body, [data-testid="stAppViewContainer"] {
            font-family: 'Inter', sans-serif !important;
            background-color: #FFFFFF !important;
        }

        /* Black and White Card Theme */
        div[data-testid="stContainer"] {
            background-color: #FFFFFF !important;
            border: 1px solid #E5E7EB !important;
            border-radius: 24px !important;
            box-shadow: 0 10px 30px rgba(0, 0, 0, 0.03) !important;
            padding: 3rem 2.5rem !important;
        }

        /* Input Labels & Form Controls */
        div[data-testid="stTextInput"] label, div[data-testid="stSelectbox"] label {
            font-weight: 600 !important;
            color: #111111 !important;
            font-size: 14px !important;
            margin-bottom: 6px !important;
        }
        div[data-testid="stTextInput"] input, div[data-testid="stSelectbox"] div[data-baseweb="select"] > div {
            border-radius: 12px !important;
            border: 1px solid #D1D5DB !important;
            padding: 12px 16px !important;
            font-size: 15px !important;
            color: #111111 !important;
        }
        div[data-testid="stTextInput"] input:focus {
            border-color: #111111 !important;
            box-shadow: 0 0 0 1px #111111 !important;
        }

        /* Pure Black Solid Buttons (Primary Action) */
        div[data-testid="stButton"] button[key="login_btn"],
        div[data-testid="stButton"] button[key="reg_btn"],
        div[data-testid="stButton"] button[key="vendor_register_btn"],
        div[data-testid="stButton"] button[key="forgot_btn"] {
            background-color: #000000 !important;
            color: #FFFFFF !important;
            border: 1px solid #000000 !important;
            border-radius: 12px !important;
            font-weight: 600 !important;
            font-size: 15px !important;
            padding: 0.75rem 2rem !important;
            transition: all 0.2s ease !important;
        }
        div[data-testid="stButton"] button[key="login_btn"]:hover,
        div[data-testid="stButton"] button[key="reg_btn"]:hover,
        div[data-testid="stButton"] button[key="vendor_register_btn"]:hover,
        div[data-testid="stButton"] button[key="forgot_btn"]:hover {
            background-color: #222222 !important;
            border-color: #222222 !important;
        }

        /* Clean Minimal Link Style for Forgot Password */
        div[data-testid="stButton"] button[key="forgot_password_link"] {
            background-color: transparent !important;
            color: #111111 !important;
            border: none !important;
            font-weight: 500 !important;
            font-size: 14px !important;
            padding: 0 !important;
            box-shadow: none !important;
            text-decoration: none !important;
        }
        div[data-testid="stButton"] button[key="forgot_password_link"]:hover {
            text-decoration: underline !important;
            background-color: transparent !important;
            color: #000000 !important;
        }

        /* Secondary Transparent/Outline Links */
        div[data-testid="stButton"] button[key="go_to_register_link"],
        div[data-testid="stButton"] button[key="go_to_vendor_register_link"],
        div[data-testid="stButton"] button[key="back_to_login_btn"],
        div[data-testid="stButton"] button[key="back_to_login_from_reg_btn"],
        div[data-testid="stButton"] button[key="back_to_login_from_vendor_btn"] {
            background-color: #FFFFFF !important;
            color: #111111 !important;
            border: 1px solid #D1D5DB !important;
            border-radius: 12px !important;
            font-weight: 600 !important;
            font-size: 14px !important;
            padding: 0.65rem 2rem !important;
            transition: all 0.2s ease !important;
        }
        div[data-testid="stButton"] button[key="go_to_register_link"]:hover,
        div[data-testid="stButton"] button[key="go_to_vendor_register_link"]:hover,
        div[data-testid="stButton"] button[key="back_to_login_btn"]:hover,
        div[data-testid="stButton"] button[key="back_to_login_from_reg_btn"]:hover,
        div[data-testid="stButton"] button[key="back_to_login_from_vendor_btn"]:hover {
            background-color: #F9FAFB !important;
            border-color: #111111 !important;
        }

        /* Clean Separation Lines */
        .divider-line {
            display: flex;
            align-items: center;
            text-align: center;
            margin: 2rem 0;
            color: #9CA3AF;
            font-size: 12px;
            font-weight: 500;
            letter-spacing: 0.05em;
        }
        .divider-line::before, .divider-line::after {
            content: '';
            flex: 1;
            border-bottom: 1px solid #E5E7EB;
        }
        .divider-line:not(:empty)::before { margin-right: 1em; }
        .divider-line:not(:empty)::after { margin-left: 1em; }

        div[data-testid="stCheckbox"] label p {
            color: #4B5563 !important;
            font-size: 14px !important;
        }
        
        [data-testid="stMainBlockContainer"] {
            max-width: 100% !important;
            padding-top: 3.5rem !important;
            padding-bottom: 3rem !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    left_column, right_column, right_spacer = st.columns([1, 1.15, 1], gap="small")

    with left_column:
        st.markdown(
            '<section style="padding-top: 5rem; padding-left: 2rem;">'
            '<div style="display: flex; align-items: center; margin-bottom: 3.5rem;">'
            '<div style="background: #000000; color: #FFFFFF; width: 36px; height: 36px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 18px;">S</div>'
            '<span style="font-size: 22px; font-weight: 700; margin-left: 12px; color: #000000; letter-spacing: -0.02em;">ShopSense</span>'
            '</div>'
            '<div style="letter-spacing: 0.1em; font-size: 11px; font-weight: 700; color: #9CA3AF; margin-bottom: 1rem;">MULTI-VENDOR COMMERCE INTELLIGENCE</div>'
            '<h1 style="font-size: 48px; font-weight: 800; color: #000000; line-height: 1.15; margin-bottom: 1.5rem; letter-spacing: -0.03em;">Decisions that move your marketplace forward.</h1>'
            '<p style="font-size: 16px; color: #6B7280; line-height: 1.6; max-width: 460px; margin-bottom: 4rem;">Bring vendors, inventory, customers, and sales performance data directly into one pristine, high-performance workspace.</p>'
            '<div style="display: flex; gap: 3.5rem; border-top: 1px solid #E5E7EB; padding-top: 2.5rem; max-width: 450px;">'
            '<div><strong style="display: block; font-size: 16px; color: #000000; font-weight: 600;">Vendor</strong><span style="color: #9CA3AF; font-size: 13px;">performance</span></div>'
            '<div><strong style="display: block; font-size: 16px; color: #000000; font-weight: 600;">Inventory</strong><span style="color: #9CA3AF; font-size: 13px;">visibility</span></div>'
            '<div><strong style="display: block; font-size: 16px; color: #000000; font-weight: 600;">Customer</strong><span style="color: #9CA3AF; font-size: 13px;">insights</span></div>'
            '</div>'
            '</section>',
            unsafe_allow_html=True,
        )

    with right_column:
        with st.container():
            if view == "forgot":
                st.markdown('<div style="text-align: center; margin-bottom: 2rem;"><h2 style="font-size: 28px; font-weight: 700; color: #000000; margin-bottom: 0.5rem; letter-spacing: -0.02em;">Reset Password</h2><p style="color: #6B7280; font-size: 14px;">Enter your details to create a new password.</p></div>', unsafe_allow_html=True)
                forgot_email = st.text_input("Email address", placeholder="name@company.com", key="forgot_email")
                forgot_new_password = st.text_input("New password", type="password", placeholder="Create a new password", key="forgot_new_password")
                st.write("")
                if st.button("Update password", use_container_width=True, key="forgot_btn"):
                    if not forgot_email or not forgot_new_password:
                        st.error("Please fill in both fields.")
                    elif reset_password(forgot_email, forgot_new_password):
                        state["auth_view"] = "login"
                        st.success("Password updated. You can now sign in.")
                        st.rerun()
                    else:
                        st.error("We could not find an account with that email address.")
                if st.button("Back to sign in", key="back_to_login_btn", use_container_width=True):
                    state["auth_view"] = "login"
                    st.rerun()

            elif view == "vendor_register":
                st.markdown(
                    '<div style="text-align: center; margin-bottom: 2rem;"><h2 style="font-size: 28px; font-weight: 700; color: #111827; margin-bottom: 0.5rem; letter-spacing: -0.02em;">Become a CustomerPulse Vendor</h2><p style="color: #64748B; font-size: 14px;">Create your vendor account. An administrator will review it before activation.</p></div>',
                    unsafe_allow_html=True,
                )

                vendor_business_name = st.text_input("Business name", placeholder="Your store or business name", key="vendor_business_name")
                vendor_owner_name = st.text_input("Owner name", placeholder="Business owner name", key="vendor_owner_name")
                vendor_email = st.text_input("Business email", placeholder="name@business.com", key="vendor_email")
                vendor_phone = st.text_input("Phone number", placeholder="10-digit mobile number", key="vendor_phone")
                vendor_gst = st.text_input("GST number", placeholder="Example: 29ABCDE1234F1Z5", key="vendor_gst")
                vendor_address = st.text_area("Business address", placeholder="Street address", key="vendor_address")
                vendor_city, vendor_state = st.columns(2)
                with vendor_city:
                    vendor_city_value = st.text_input("City", key="vendor_city")
                with vendor_state:
                    vendor_state_value = st.text_input("State", key="vendor_state")
                vendor_password = st.text_input("Password", type="password", placeholder="Create a password", key="vendor_password")
                vendor_confirm_password = st.text_input("Confirm password", type="password", placeholder="Repeat your password", key="vendor_confirm_password")

                if st.button("Submit vendor application", use_container_width=True, key="vendor_register_btn"):
                    required_fields = [
                        vendor_business_name,
                        vendor_owner_name,
                        vendor_email,
                        vendor_phone,
                        vendor_gst,
                        vendor_address,
                        vendor_city_value,
                        vendor_state_value,
                        vendor_password,
                        vendor_confirm_password,
                    ]
                    if not all(required_fields):
                        st.error("Please complete every field.")
                    elif vendor_password != vendor_confirm_password:
                        st.error("Passwords do not match.")
                    elif len(vendor_password) < 6:
                        st.error("Password must contain at least 6 characters.")
                    else:
                        vendor = register_vendor(
                            business_name=vendor_business_name.strip(),
                            owner_name=vendor_owner_name.strip(),
                            email=vendor_email.strip().lower(),
                            password=vendor_password,
                            phone=vendor_phone.strip(),
                            gst_number=vendor_gst.strip().upper(),
                            address=vendor_address.strip(),
                            city=vendor_city_value.strip(),
                            state=vendor_state_value.strip(),
                        )
                        if vendor:
                            state["auth_view"] = "login"
                            st.success("Vendor application submitted. An administrator must activate your account before you can log in.")
                            st.rerun()
                        else:
                            st.error("An account with this email or GST number already exists.")

                if st.button("Back to sign in", key="back_to_login_from_vendor_btn", use_container_width=True):
                    state["auth_view"] = "login"
                    st.rerun()

            elif view == "register":
                st.markdown('<div style="text-align: center; margin-bottom: 2rem;"><h2 style="font-size: 28px; font-weight: 700; color: #000000; margin-bottom: 0.5rem; letter-spacing: -0.02em;">Get Started</h2><p style="color: #6B7280; font-size: 14px;">Create your workspace to explore analytics.</p></div>', unsafe_allow_html=True)
                reg_name = st.text_input("Full name", placeholder="Your full name", key="reg_name")
                reg_company = st.text_input("Company name", placeholder="Your company", key="reg_company")
                reg_email = st.text_input("Work email", placeholder="name@company.com", key="reg_email")
                reg_password = st.text_input("Password", type="password", placeholder="Create a password", key="reg_password")
                reg_confirm = st.text_input("Confirm password", type="password", placeholder="Repeat your password", key="reg_confirm")
                st.write("")
                if st.button("Create account", use_container_width=True, key="reg_btn"):
                    if not all([reg_name, reg_company, reg_email, reg_password, reg_confirm]):
                        st.error("Please complete all fields.")
                    elif reg_password != reg_confirm:
                        st.error("Passwords do not match.")
                    elif register_user(reg_email, reg_password, "Analyst"):
                        state["auth_view"] = "login"
                        st.success("Account created. You can now sign in.")
                        st.rerun()
                    else:
                        st.error("An account with this email may already exist.")
                
                st.markdown('<div class="divider-line">OR</div>', unsafe_allow_html=True)
                if st.button("Sign in to existing account", key="back_to_login_from_reg_btn", use_container_width=True):
                    state["auth_view"] = "login"
                    st.rerun()

            else:
                st.markdown('<div style="text-align: center; margin-bottom: 2.2rem;"><h2 style="font-size: 32px; font-weight: 500; color: #111827; margin-bottom: 0.65rem; letter-spacing: -0.03em;">Sign In</h2><p style="color: #64748B; font-size: 16px;">Enter your credentials to continue</p></div>', unsafe_allow_html=True)
                
                login_email = st.text_input("Email", placeholder="name@company.com", key="login_email")
                login_password = st.text_input("Password", type="password", placeholder="Password", key="login_password")
                login_role = st.selectbox(
                    "Role",
                    ["Choose your role", "Admin", "Analyst", "Manager", "Vendor"],
                    key="login_role"
                )
                
                utils_col1, utils_col2 = st.columns([1, 1])
                with utils_col1:
                    st.checkbox("Remember me", key="login_remember_me")
                with utils_col2:
                    st.markdown('<div style="text-align: right; margin-top: 4px;">', unsafe_allow_html=True)
                    if st.button("Forgot password?", key="forgot_password_link"):
                        state["auth_view"] = "forgot"
                        st.rerun()
                    st.markdown('</div>', unsafe_allow_html=True)
                
                st.write("")
                if st.button("Sign In", use_container_width=True, key="login_btn"):
                    if not login_email or not login_password:
                        st.error("Email address and password are required.")
                    elif login_role == "Choose your role":
                        st.error("Please choose your role.")
                    else:
                        user = authenticate_user(login_email.strip().lower(), login_password)
                        if user and user["role"] == login_role:
                            state["authenticated"] = True
                            state["email"] = user["email"]
                            state["role"] = user["role"]
                            st.session_state["current_page"] = "vendor_dashboard" if user["role"] == "Vendor" else "dashboard"
                            st.rerun()
                        else:
                            st.error("Your credentials or selected role are incorrect.")
                            
                st.markdown('<div class="divider-line">OR</div>', unsafe_allow_html=True)
                
                if st.button("Don't have an account? Create one", key="go_to_register_link", use_container_width=True):
                    state["auth_view"] = "register"
                    st.rerun()

                if st.button("Register as a vendor", key="go_to_vendor_register_link", use_container_width=True):
                    state["auth_view"] = "vendor_register"
                    st.rerun()

            st.markdown('<div style="margin-top: 2.5rem; font-size: 11px; color: #A3A3A3; text-align: center; border-top: 1px solid #F3F4F6; padding-top: 1.5rem; font-weight: 500; letter-spacing: 0.03em;">SECURE ENTERPRISE ENCRYPTION</div>', unsafe_allow_html=True)


def main():
    state = get_session_state()

    if not state.get("authenticated", False):
        render_login()
        return

    render_sidebar()
    page_modules = {
        "dashboard": "views.1_Dashboard",
        "dataset_upload": "views.2_Dataset_Upload",
        "data_cleaning": "views.3_Data_Cleaning",
        "customer_360": "views.4_Customer_360",
        "analytics": "views.5_Analytics",
        "ai_consultant": "views.6_AI_Business_Consultant",
        "decision_center": "views.7_Decision_Center",
        "scenario_sim": "views.8_Scenario_Simulator",
        "reports": "views.9_Reports",
        "settings": "views.10_Settings",
        "vendor_management": "views.11_Vendor_Management",
        "vendor_dashboard": "views.12_Vendor_Dashboard",
        "vendor_products": "views.13_Vendor_Products",
        "inventory_management": "views.14_Inventory_Management",
        "orders_management": "views.15_Orders_Management",
    }
    module_name = page_modules.get(st.session_state.get("current_page", "dashboard"), "views.1_Dashboard")
    try:
        importlib.import_module(module_name).render()
    except Exception as error:
        st.error(f"Error rendering view: {error}")


if __name__ == "__main__":
    main()