import streamlit as st
import pandas as pd
from utils.navigation import render_header
from services.vendor_service import get_all_vendors, update_vendor_status, update_vendor_commission
from utils.state import get_session_state


def render():
    state = get_session_state()
    if state.get("role") != "Admin":
        st.error("Access Denied: Admins only.")
        return

    render_header("Vendor Management")

    st.markdown(
        """
        <style>
        .vendor-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 16px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.05);
        }
        .status-badge {
            padding: 4px 10px;
            border-radius: 9999px;
            font-size: 12px;
            font-weight: 600;
        }
        .status-Pending { background-color: #FEF3C7; color: #92400E; }
        .status-Active { background-color: #D1FAE5; color: #065F46; }
        .status-Suspended { background-color: #FEE2E2; color: #991B1B; }
        </style>
        """,
        unsafe_allow_html=True
    )

    st.markdown('<div style="margin-bottom: 24px;"></div>', unsafe_allow_html=True)
    
    # Header controls
    col_search, col_filter, _ = st.columns([2, 1, 1])
    with col_search:
        search_term = st.text_input("Search vendors...", placeholder="Search by name, email or GST", label_visibility="collapsed")
    with col_filter:
        status_filter = st.selectbox("Filter by Status", ["All", "Pending", "Active", "Suspended"], label_visibility="collapsed")

    st.markdown('<div style="margin-bottom: 24px;"></div>', unsafe_allow_html=True)

    vendors = get_all_vendors()

    # Filter vendors
    if search_term:
        vendors = [v for v in vendors if search_term.lower() in v.business_name.lower() or 
                                          search_term.lower() in v.email.lower() or
                                          search_term.lower() in v.gst_number.lower()]
    
    if status_filter != "All":
        vendors = [v for v in vendors if v.status == status_filter]

    if not vendors:
        st.info("No vendors found matching your criteria.")
        return

    # Table Header
    th_col1, th_col2, th_col3, th_col4, th_col5, th_col6 = st.columns([2, 2, 1.5, 1, 1.5, 2])
    with th_col1: st.markdown("**Business**")
    with th_col2: st.markdown("**Owner / Email**")
    with th_col3: st.markdown("**GST Number**")
    with th_col4: st.markdown("**Comm. %**")
    with th_col5: st.markdown("**Status**")
    with th_col6: st.markdown("**Actions**")
    
    st.markdown("<hr style='margin-top: 0px; margin-bottom: 10px;'>", unsafe_allow_html=True)

    for vendor in vendors:
        c1, c2, c3, c4, c5, c6 = st.columns([2, 2, 1.5, 1, 1.5, 2])
        
        with c1:
            st.markdown(f"**{vendor.business_name}**<br><span style='font-size:12px;color:#6B7280;'>{vendor.city}, {vendor.state}</span>", unsafe_allow_html=True)
        
        with c2:
            st.markdown(f"{vendor.owner_name}<br><span style='font-size:12px;color:#6B7280;'>{vendor.email}</span>", unsafe_allow_html=True)
            
        with c3:
            st.markdown(f"<span style='font-family:monospace;'>{vendor.gst_number}</span>", unsafe_allow_html=True)
            
        with c4:
            new_comm = st.number_input("Comm", value=float(vendor.commission), min_value=0.0, max_value=100.0, key=f"comm_{vendor.id}", label_visibility="collapsed")
            if new_comm != float(vendor.commission):
                if update_vendor_commission(vendor.id, new_comm):
                    st.success("Updated!")
                    st.rerun()

        with c5:
            st.markdown(f"<span class='status-badge status-{vendor.status}'>{vendor.status}</span>", unsafe_allow_html=True)
            
        with c6:
            ac1, ac2 = st.columns(2)
            with ac1:
                if vendor.status == "Pending" or vendor.status == "Suspended":
                    if st.button("Activate", key=f"act_{vendor.id}", use_container_width=True, type="primary"):
                        if update_vendor_status(vendor.id, "Active"):
                            st.rerun()
                elif vendor.status == "Active":
                    if st.button("Suspend", key=f"susp_{vendor.id}", use_container_width=True):
                        if update_vendor_status(vendor.id, "Suspended"):
                            st.rerun()
            with ac2:
                if st.button("Delete", key=f"del_{vendor.id}", use_container_width=True):
                    # Soft delete by suspending for now since there's no delete in service layer
                    if update_vendor_status(vendor.id, "Suspended"):
                        st.rerun()
                        
        st.markdown("<hr style='margin-top: 10px; margin-bottom: 10px;'>", unsafe_allow_html=True)
