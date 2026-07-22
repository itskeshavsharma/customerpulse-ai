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
from utils.session_manager import create_persistent_session, update_persistent_session_data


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
    """Render a unified, high-end SaaS authentication screen for CustomerPulse AI."""
    state = get_session_state()
    if "auth_view" not in state:
        state["auth_view"] = "login"

    view = state.get("auth_view", "login")

    # --- CUSTOMERPULSE AI PREMIUM CSS OVERRIDES ---
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Inter:wght@400;500;600;700&display=swap');
        
        /* Hide Default Streamlit Chrome on Auth Page */
        header[data-testid="stHeader"], [data-testid="stToolbar"], footer, #MainMenu {
            display: none !important;
            visibility: hidden !important;
        }

        html, body, [data-testid="stAppViewContainer"] {
            font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
            background: linear-gradient(135deg, #F8FAFC 0%, #F1F5F9 50%, #E2E8F0 100%) !important;
            color: #0F172A !important;
        }

        [data-testid="stMainBlockContainer"] {
            max-width: 1180px !important;
            padding-top: 2.5rem !important;
            padding-bottom: 2.5rem !important;
            margin: 0 auto !important;
        }

        /* Glassmorphism Card Container */
        div[data-testid="stContainer"] {
            background-color: #FFFFFF !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 20px !important;
            box-shadow: 0 20px 40px -15px rgba(15, 23, 42, 0.07), 0 0 1px 1px rgba(15, 23, 42, 0.05) !important;
            padding: 2.5rem 2.25rem !important;
        }

        /* Form Labels */
        div[data-testid="stTextInput"] label, 
        div[data-testid="stSelectbox"] label, 
        div[data-testid="stTextArea"] label {
            font-weight: 600 !important;
            color: #334155 !important;
            font-size: 13.5px !important;
            margin-bottom: 6px !important;
            letter-spacing: -0.01em !important;
        }

        /* 3. Complete 4-Side Borders for All Input & Select Controls */
        div[data-baseweb="input"], 
        div[data-baseweb="select"] > div,
        div[data-baseweb="textarea"] {
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
            background-color: #F8FAFC !important;
            box-sizing: border-box !important;
            transition: all 0.2s ease-in-out !important;
            min-height: 44px !important;
            display: flex !important;
            align-items: center !important;
            outline: none !important;
        }

        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div > div {
            border: none !important;
            background: transparent !important;
        }

        div[data-baseweb="input"]:focus-within, 
        div[data-baseweb="select"] > div:focus-within,
        div[data-baseweb="textarea"]:focus-within {
            border-color: #4F46E5 !important;
            background-color: #FFFFFF !important;
            box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.12) !important;
        }

        /* Native Input Text Fields */
        div[data-baseweb="input"] input,
        div[data-baseweb="textarea"] textarea {
            border: none !important;
            background: transparent !important;
            box-shadow: none !important;
            padding: 10px 14px !important;
            font-size: 14.5px !important;
            color: #0F172A !important;
            width: 100% !important;
            height: 100% !important;
            font-family: inherit !important;
        }

        div[data-baseweb="input"] input:focus,
        div[data-baseweb="textarea"] textarea:focus {
            outline: none !important;
            border: none !important;
            box-shadow: none !important;
        }

        /* 4. Password Field Eye Icon Alignment */
        div[data-baseweb="input"] button {
            background: transparent !important;
            border: none !important;
            color: #64748B !important;
            padding: 0 12px !important;
            margin: 0 !important;
            height: 100% !important;
            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
            box-shadow: none !important;
        }
        div[data-baseweb="input"] button:hover {
            color: #0F172A !important;
            background: transparent !important;
        }

        /* 2. Role Dropdown Selected Text Visibility */
        div[data-baseweb="select"] div[aria-haspopup="listbox"],
        div[data-baseweb="select"] [data-testid="stMarkdownContainer"] p,
        div[data-baseweb="select"] span {
            color: #0F172A !important;
            font-size: 14.5px !important;
            font-weight: 500 !important;
        }

        /* 5. Primary CTA Button (Sign In / Submit) */
        button[data-testid="stBaseButton-primary"] {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid #0F172A !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            font-size: 14.5px !important;
            padding: 0.7rem 1.5rem !important;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.15) !important;
            transition: all 0.2s ease-in-out !important;
            width: 100% !important;
        }

        button[data-testid="stBaseButton-primary"]:hover {
            background: linear-gradient(135deg, #1E293B 0%, #334155 100%) !important;
            box-shadow: 0 6px 16px rgba(15, 23, 42, 0.22) !important;
            transform: translateY(-1px) !important;
        }

        /* 5. Secondary Outline Buttons (Create Account / Vendor Register) */
        button[data-testid="stBaseButton-secondary"] {
            background-color: #FFFFFF !important;
            color: #334155 !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
            font-size: 13.5px !important;
            padding: 0.6rem 1.25rem !important;
            transition: all 0.2s ease-in-out !important;
            width: 100% !important;
        }

        button[data-testid="stBaseButton-secondary"]:hover {
            background-color: #F8FAFC !important;
            border-color: #94A3B8 !important;
            color: #0F172A !important;
        }

        /* 1. Scoped Forgot Password Action Container & Button */
        .forgot-pw-container {
            display: flex !important;
            justify-content: flex-end !important;
            align-items: center !important;
            width: 100% !important;
        }

        .forgot-pw-container div[data-testid="stButton"] {
            width: auto !important;
        }

        .forgot-pw-container button {
            background-color: transparent !important;
            color: #4F46E5 !important;
            border: none !important;
            font-weight: 600 !important;
            font-size: 13.5px !important;
            padding: 4px 14px !important;
            margin: 0 !important;
            box-shadow: none !important;
            width: auto !important;
            height: auto !important;
            min-height: unset !important;
            display: inline-flex !important;
            align-items: center !important;
            justify-content: center !important;
            border-radius: 6px !important;
            transition: all 0.2s ease-in-out !important;
        }

        .forgot-pw-container button:hover {
            color: #4338CA !important;
            background-color: #EEF2FF !important;
            text-decoration: none !important;
        }

        /* Divider Line */
        .divider-line {
            display: flex;
            align-items: center;
            text-align: center;
            margin: 1.25rem 0;
            color: #94A3B8;
            font-size: 11.5px;
            font-weight: 600;
            letter-spacing: 0.08em;
        }
        .divider-line::before, .divider-line::after {
            content: '';
            flex: 1;
            border-bottom: 1px solid #E2E8F0;
        }
        .divider-line:not(:empty)::before { margin-right: 0.8em; }
        .divider-line:not(:empty)::after { margin-left: 0.8em; }

        div[data-testid="stCheckbox"] label p {
            color: #475569 !important;
            font-size: 13.5px !important;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    left_column, right_column = st.columns([1.1, 1], gap="large")

    with left_column:
        st.markdown(
            '<section style="padding: 2.5rem 1rem 1rem 1rem;">'
            '<div style="display: flex; align-items: center; margin-bottom: 2.5rem;">'
            '<div style="background: linear-gradient(135deg, #4F46E5 0%, #0F172A 100%); color: #FFFFFF; width: 44px; height: 44px; border-radius: 12px; display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 17px; box-shadow: 0 4px 14px rgba(79, 70, 229, 0.3); letter-spacing: -0.02em;">CP</div>'
            '<div style="margin-left: 14px;">'
            '<div style="font-size: 22px; font-weight: 800; color: #0F172A; letter-spacing: -0.03em; line-height: 1.1;">CustomerPulse AI</div>'
            '<div style="font-size: 11px; font-weight: 600; color: #64748B; letter-spacing: 0.05em; text-transform: uppercase;">Decision Intelligence Platform</div>'
            '</div>'
            '</div>'
            '<div style="inline-block; background-color: #EEF2FF; color: #4F46E5; border: 1px solid #E0E7FF; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 700; letter-spacing: 0.05em; margin-bottom: 1.25rem;">ENTERPRISE ANALYTICS</div>'
            '<h1 style="font-size: 40px; font-weight: 800; color: #0F172A; line-height: 1.2; margin-bottom: 1.25rem; letter-spacing: -0.03em;">Smart business decisions powered by AI intelligence.</h1>'
            '<p style="font-size: 15.5px; color: #475569; line-height: 1.6; max-width: 480px; margin-bottom: 2.5rem;">Unify customer profiles, multi-vendor inventory, AI consulting, and real-time operational metrics into one powerful workspace.</p>'
            '<div style="display: flex; gap: 2rem; border-top: 1px solid #E2E8F0; padding-top: 2rem; max-width: 480px;">'
            '<div><strong style="display: block; font-size: 15px; color: #0F172A; font-weight: 700;">Customer 360</strong><span style="color: #64748B; font-size: 12.5px;">Behavior Analytics</span></div>'
            '<div><strong style="display: block; font-size: 15px; color: #0F172A; font-weight: 700;">AI Consultant</strong><span style="color: #64748B; font-size: 12.5px;">Smart Business Guidance</span></div>'
            '<div><strong style="display: block; font-size: 15px; color: #0F172A; font-weight: 700;">Multi-Vendor</strong><span style="color: #64748B; font-size: 12.5px;">Inventory & Orders</span></div>'
            '</div>'
            '</section>',
            unsafe_allow_html=True,
        )

    with right_column:
        with st.container():
            if view == "forgot":
                st.markdown('<div style="text-align: center; margin-bottom: 1.75rem;"><h2 style="font-size: 24px; font-weight: 700; color: #0F172A; margin-bottom: 0.35rem; letter-spacing: -0.02em;">Reset Password</h2><p style="color: #64748B; font-size: 13.5px;">Enter your details below to set a new password.</p></div>', unsafe_allow_html=True)
                forgot_email = st.text_input("Email address", placeholder="name@company.com", key="forgot_email")
                forgot_new_password = st.text_input("New password", type="password", placeholder="Create a new password", key="forgot_new_password")
                st.write("")
                if st.button("Update password", type="primary", use_container_width=True, key="forgot_btn"):
                    if not forgot_email or not forgot_new_password:
                        st.error("Please fill in both fields.")
                    elif reset_password(forgot_email, forgot_new_password):
                        state["auth_view"] = "login"
                        st.success("Password updated. You can now sign in.")
                        st.rerun()
                    else:
                        st.error("We could not find an account with that email address.")
                if st.button("Back to sign in", type="secondary", key="back_to_login_btn", use_container_width=True):
                    state["auth_view"] = "login"
                    st.rerun()

            elif view == "vendor_register":
                st.markdown(
                    '<div style="text-align: center; margin-bottom: 1.75rem;"><h2 style="font-size: 24px; font-weight: 700; color: #0F172A; margin-bottom: 0.35rem; letter-spacing: -0.02em;">Become a CustomerPulse Vendor</h2><p style="color: #64748B; font-size: 13.5px;">Create your vendor profile for administrator verification.</p></div>',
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

                if st.button("Submit vendor application", type="primary", use_container_width=True, key="vendor_register_btn"):
                    # Debug Audit logging to console
                    print("\n--- VENDOR REGISTRATION DEBUG AUDIT ---")
                    print(f"Business Name: {'OK' if vendor_business_name and vendor_business_name.strip() else 'MISSING'}")
                    print(f"Owner Name: {'OK' if vendor_owner_name and vendor_owner_name.strip() else 'MISSING'}")
                    print(f"Email: {'OK' if vendor_email and vendor_email.strip() else 'MISSING'}")
                    print(f"Phone: {'OK' if vendor_phone and vendor_phone.strip() else 'MISSING'}")
                    print(f"GST: {'OK' if vendor_gst and vendor_gst.strip() else 'MISSING'}")
                    print(f"Address: {'OK' if vendor_address and vendor_address.strip() else 'MISSING'}")
                    print(f"City: {'OK' if vendor_city_value and vendor_city_value.strip() else 'MISSING'}")
                    print(f"State: {'OK' if vendor_state_value and vendor_state_value.strip() else 'MISSING'}")
                    print(f"Password: {'OK' if vendor_password else 'MISSING'}")
                    print(f"Confirm Password: {'OK' if vendor_confirm_password else 'MISSING'}")
                    print("---------------------------------------\n")

                    errors = []
                    if not vendor_business_name or not vendor_business_name.strip():
                        errors.append("Business Name is required.")
                    if not vendor_owner_name or not vendor_owner_name.strip():
                        errors.append("Owner Name is required.")
                    if not vendor_email or not vendor_email.strip():
                        errors.append("Business Email is required.")
                    if not vendor_phone or not vendor_phone.strip():
                        errors.append("Phone Number is required.")
                    elif len(vendor_phone.strip()) < 10:
                        errors.append("Phone Number is invalid.")
                    if not vendor_gst or not vendor_gst.strip():
                        errors.append("GST Number is required.")
                    if not vendor_address or not vendor_address.strip():
                        errors.append("Business Address is required.")
                    if not vendor_city_value or not vendor_city_value.strip():
                        errors.append("City is required.")
                    if not vendor_state_value or not vendor_state_value.strip():
                        errors.append("State is required.")
                    if not vendor_password:
                        errors.append("Password is required.")
                    if not vendor_confirm_password:
                        errors.append("Confirm Password is required.")

                    if errors:
                        for err in errors:
                            st.error(err)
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

                if st.button("Back to sign in", type="secondary", key="back_to_login_from_vendor_btn", use_container_width=True):
                    state["auth_view"] = "login"
                    st.rerun()

            elif view == "register":
                st.markdown('<div style="text-align: center; margin-bottom: 1.75rem;"><h2 style="font-size: 24px; font-weight: 700; color: #0F172A; margin-bottom: 0.35rem; letter-spacing: -0.02em;">Create Account</h2><p style="color: #64748B; font-size: 13.5px;">Set up your CustomerPulse AI workspace.</p></div>', unsafe_allow_html=True)
                reg_name = st.text_input("Full name", placeholder="Your full name", key="reg_name")
                reg_company = st.text_input("Company name", placeholder="Your company", key="reg_company")
                reg_email = st.text_input("Work email", placeholder="name@company.com", key="reg_email")
                reg_password = st.text_input("Password", type="password", placeholder="Create a password", key="reg_password")
                reg_confirm = st.text_input("Confirm password", type="password", placeholder="Repeat your password", key="reg_confirm")
                st.write("")
                if st.button("Create account", type="primary", use_container_width=True, key="reg_btn"):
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
                if st.button("Sign in to existing account", type="secondary", key="back_to_login_from_reg_btn", use_container_width=True):
                    state["auth_view"] = "login"
                    st.rerun()

            else:
                st.markdown('<div style="text-align: center; margin-bottom: 1.75rem;"><h2 style="font-size: 26px; font-weight: 700; color: #0F172A; margin-bottom: 0.35rem; letter-spacing: -0.02em;">Welcome Back</h2><p style="color: #64748B; font-size: 14px;">Sign in to access your workspace</p></div>', unsafe_allow_html=True)
                
                login_email = st.text_input("Email", placeholder="name@company.com", key="login_email")
                login_password = st.text_input("Password", type="password", placeholder="Password", key="login_password")
                login_role = st.selectbox(
                    "Role",
                    ["Choose your role", "Admin", "Vendor"],
                    key="login_role"
                )
                
                utils_col1, utils_col2 = st.columns([1, 1], vertical_alignment="center")
                with utils_col1:
                    st.checkbox("Remember me", key="login_remember_me")
                with utils_col2:
                    st.markdown('<div class="forgot-pw-container">', unsafe_allow_html=True)
                    if st.button("Forgot password?", key="forgot_password_link"):
                        state["auth_view"] = "forgot"
                        st.rerun()
                    st.markdown('</div>', unsafe_allow_html=True)
                
                st.write("")
                if st.button("Sign In", type="primary", use_container_width=True, key="login_btn"):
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
                            default_p = "vendor_dashboard" if user["role"] == "Vendor" else "dashboard"
                            st.session_state["current_page"] = default_p
                            state["saved_current_page"] = default_p
                            
                            # Create persistent session token
                            token = create_persistent_session(user["email"], user["role"], extra_state=state)
                            state["session_token"] = token
                            st.rerun()
                        else:
                            st.error("Your credentials or selected role are incorrect.")
                            
                st.markdown('<div class="divider-line">OR</div>', unsafe_allow_html=True)
                
                if st.button("Don't have an account? Create one", type="secondary", key="go_to_register_link", use_container_width=True):
                    state["auth_view"] = "register"
                    st.rerun()

                if st.button("Register as a vendor", type="secondary", key="go_to_vendor_register_link", use_container_width=True):
                    state["auth_view"] = "vendor_register"
                    st.rerun()

            st.markdown('<div style="margin-top: 2rem; font-size: 11.5px; color: #94A3B8; text-align: center; border-top: 1px solid #F1F5F9; padding-top: 1.25rem; font-weight: 600; letter-spacing: 0.04em;">SECURE ENTERPRISE ENCRYPTION</div>', unsafe_allow_html=True)


def main():
    state = get_session_state()

    if not state.get("authenticated", False):
        render_login()
        return

    # Sync current page state to persistent session data
    if "current_page" in st.session_state:
        state["saved_current_page"] = st.session_state["current_page"]
        if state.get("session_token"):
            update_persistent_session_data(state["session_token"], state)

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