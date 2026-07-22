import streamlit as st
from utils.state import get_session_state
from utils.session_manager import revoke_session

# Page registry mapping keys to labels and icons
# Page registry mapping keys to labels
PAGE_REGISTRY = {
    "dashboard":        {"label": "Dashboard",            "section": "MAIN NAVIGATION", "roles": ["Admin", "Manager", "Analyst"]},
    "dataset_upload":   {"label": "Dataset Upload",       "section": "MAIN NAVIGATION", "roles": ["Admin", "Manager", "Analyst"]},
    "data_cleaning":    {"label": "Data Cleaning",        "section": "MAIN NAVIGATION", "roles": ["Admin", "Manager", "Analyst"]},
    "customer_360":     {"label": "Customer 360",         "section": "MAIN NAVIGATION", "roles": ["Admin", "Manager", "Analyst"]},
    "analytics":        {"label": "Diagnostic Analytics", "section": "MAIN NAVIGATION", "roles": ["Admin", "Manager", "Analyst"]},
    "ai_consultant":    {"label": "AI Consultant",        "section": "BUSINESS INTELLIGENCE", "roles": ["Admin", "Manager", "Analyst"]},
    "decision_center":  {"label": "Decision Center",      "section": "BUSINESS INTELLIGENCE", "roles": ["Admin", "Manager", "Analyst"]},
    "scenario_sim":     {"label": "Scenario Simulator",   "section": "BUSINESS INTELLIGENCE", "roles": ["Admin", "Manager", "Analyst"]},
    "reports":          {"label": "Reports Export",       "section": "MANAGEMENT", "roles": ["Admin", "Manager", "Analyst"]},
    "vendor_management": {"label": "Vendor Management", "section": "MANAGEMENT", "roles": ["Admin"]},
    "settings":         {"label": "System Settings",      "section": "MANAGEMENT", "roles": ["Admin", "Manager", "Analyst"]},
    "vendor_dashboard": {"label": "Vendor Dashboard", "section": "VENDOR PORTAL", "roles": ["Vendor"]},
    "vendor_products":  {"label": "Vendor Products",  "section": "VENDOR PORTAL", "roles": ["Vendor"]},
    "inventory_management": {"label": "Inventory", "section": "INVENTORY", "roles": ["Admin", "Vendor"]},
    "orders_management": {"label": "Orders", "section": "ORDERS", "roles": ["Admin", "Vendor"]},
}


def render_sidebar():
    state = get_session_state()
    role = state.get("role", "Analyst")
    user_email = state.get("email", "Keshav")
    user_initial = user_email[0].upper() if user_email else "K"
    current_page = st.session_state.get("current_page", "dashboard")

    with st.sidebar:
        # Product Branding Header Scaled (~75%)
        st.markdown(
            '<div style="display: flex; align-items: center; gap: 6px; margin-bottom: 14px;">'
            '<div style="width: 22px; height: 22px; border-radius: 50%; background-color: #111111; display: flex; align-items: center; justify-content: center; font-size: 11px; color: #FFFFFF; font-weight: 800;">C</div>'
            '<div style="font-size: 13px; font-weight: 800; color: #111111; line-height: 1;">CustomerPulse</div>'
            '<span style="background-color: #111111; color: #FFFFFF; font-size: 8px; font-weight: 700; padding: 1px 4px; border-radius: 3px; text-transform: uppercase;">AI</span>'
            '</div>',
            unsafe_allow_html=True
        )

        # User profile card inside Sidebar
        st.markdown(
            f'<div class="user-profile-box">'
            f'<div class="user-info-inner">'
            f'<div class="user-avatar">{user_initial}</div>'
            f'<div class="user-details">'
            f'<div class="user-email">Keshav Sharma</div>'
            f'<div class="user-role">{role}</div>'
            f'</div>'
            f'</div>'
            f'<span style="color:#6B7280; font-size: 9px;">▼</span>'
            f'</div>',
            unsafe_allow_html=True
        )

        # Group pages by section
        last_section = None
        for page_key, page_info in PAGE_REGISTRY.items():
            if role not in page_info.get("roles", []):
                continue
            section = page_info["section"]
            if section != last_section:
                st.caption(section)
                last_section = section

            is_active = (current_page == page_key)
            label = page_info['label']

            if is_active:
                # Active page - styled as selected with active-nav-item class
                st.markdown(
                    f'<div class="active-nav-item">{label}</div>',
                    unsafe_allow_html=True
                )
            else:
                if st.button(label, key=f"nav_{page_key}", use_container_width=True):
                    st.session_state["current_page"] = page_key
                    st.rerun()

        st.divider()

        # Sidebar Footer
        st.markdown(
            '<div style="background-color: #F8FAFC; border: 1px solid #E5E7EB; border-radius: 8px; padding: 14px; font-size: 11px; text-align: left; margin-bottom: 20px;">'
            '<div style="font-weight: 700; color: #111111; display: flex; align-items: center; gap: 6px;">'
            'CustomerPulse AI'
            '</div>'
            '<div style="color: #6B7280; margin-top: 4px; font-size: 10px; line-height: 1.2;">AI-Powered Decision Intelligence Platform</div>'
            '<div style="color: #9CA3AF; margin-top: 6px; font-size: 10px;">© 2026 All rights reserved.</div>'
            '</div>',
            unsafe_allow_html=True
        )

        if st.button("Sign Out", use_container_width=True, key="sidebar_logout_btn"):
            token = state.get("session_token")
            revoke_session(token)
            state.clear()
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()



def render_header(title, action_label="Action", action_key="header_action_btn"):
    st.markdown(
        f'<div class="workspace-header-bar">'
        f'  <div style="font-size: 13px; font-weight: 600; color: #374151; display: flex; align-items: center; gap: 10px;">'
        f'    <span style="font-size: 16px; cursor: pointer;">☰</span>'
        f'    <span>{title}</span>'
        f'  </div>'
        f'  <div class="header-actions">'
        f'    <div class="search-container">'
        f'      <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#6B7280" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-search"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>'
        f'      <input type="text" class="search-input-mock" placeholder="Search anything..." readonly>'
        f'    </div>'
        f'    <span style="color:#6B7280; cursor: pointer; position: relative; display: flex; align-items: center;">'
        f'      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#6B7280" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" class="lucide lucide-bell"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/></svg>'
        f'      <span style="position:absolute; top:-2px; right:-2px; background-color:#EF4444; width:5px; height:5px; border-radius:50%;"></span>'
        f'    </span>'
        f'    <div class="header-avatar">KS</div>'
        f'  </div>'
        f'</div>',
        unsafe_allow_html=True
    )
