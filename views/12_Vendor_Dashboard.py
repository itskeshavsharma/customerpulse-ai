import streamlit as st
import pandas as pd
from utils.navigation import render_header
from utils.state import get_session_state
from database.connection import SessionLocal
from models.user import User
from services.vendor_service import get_vendor_by_user_id


def render():
    state = get_session_state()
    if state.get("role") != "Vendor":
        st.error("Access Denied: Vendors only.")
        return

    # Fetch vendor info
    db = SessionLocal()
    user = db.query(User).filter(User.email == state.get("email")).first()
    vendor = None
    if user:
        vendor = get_vendor_by_user_id(user.id)
    db.close()

    if not vendor:
        st.error("Vendor profile not found.")
        return

    render_header(f"{vendor.business_name} - Dashboard")

    st.markdown(
        """
        <style>
        .metric-card {
            background-color: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 12px;
            padding: 24px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.05);
            margin-bottom: 24px;
        }
        .metric-title {
            font-size: 13px;
            font-weight: 600;
            color: #6B7280;
            margin-bottom: 8px;
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }
        .metric-value {
            font-size: 32px;
            font-weight: 700;
            color: #111111;
            line-height: 1.2;
        }
        .metric-trend {
            font-size: 14px;
            font-weight: 500;
            margin-top: 8px;
        }
        .trend-up { color: #10B981; }
        .trend-down { color: #EF4444; }
        .section-header {
            font-size: 18px;
            font-weight: 700;
            color: #111111;
            margin-bottom: 16px;
            margin-top: 16px;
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
        
        .profile-card {
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 24px;
        }
        </style>
        """,
        unsafe_allow_html=True
    )

    # Business Profile and Status
    st.markdown(
        f"""
        <div class="profile-card">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <h2 style="margin: 0; font-size: 20px; color: #0F172A;">{vendor.business_name}</h2>
                    <p style="margin: 4px 0 0 0; color: #64748B; font-size: 14px;">Owner: {vendor.owner_name} | GST: {vendor.gst_number}</p>
                </div>
                <div>
                    <span class="status-badge status-{vendor.status}">{vendor.status}</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Stats Row (Mock Data)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(
            '<div class="metric-card">'
            '<div class="metric-title">Total Revenue</div>'
            '<div class="metric-value">$24,592</div>'
            '<div class="metric-trend trend-up">↑ 12.5% vs last month</div>'
            '</div>', unsafe_allow_html=True
        )
    with col2:
        st.markdown(
            '<div class="metric-card">'
            '<div class="metric-title">Total Orders</div>'
            '<div class="metric-value">842</div>'
            '<div class="metric-trend trend-up">↑ 8.2% vs last month</div>'
            '</div>', unsafe_allow_html=True
        )
    with col3:
        st.markdown(
            '<div class="metric-card">'
            '<div class="metric-title">Active Products</div>'
            '<div class="metric-value">156</div>'
            '<div class="metric-trend trend-up">↑ 4 new this week</div>'
            '</div>', unsafe_allow_html=True
        )
    with col4:
        st.markdown(
            '<div class="metric-card">'
            '<div class="metric-title">Low Stock Alerts</div>'
            '<div class="metric-value">12</div>'
            '<div class="metric-trend trend-down">Requires attention</div>'
            '</div>', unsafe_allow_html=True
        )

    # Tables Row (Mock Data)
    col_orders, col_products = st.columns(2)
    
    with col_orders:
        st.markdown('<div class="section-header">Recent Orders</div>', unsafe_allow_html=True)
        recent_orders = pd.DataFrame({
            "Order ID": ["ORD-9021", "ORD-9020", "ORD-9019", "ORD-9018", "ORD-9017"],
            "Date": ["Today", "Today", "Yesterday", "Yesterday", "Yesterday"],
            "Amount": ["$124.50", "$89.99", "$450.00", "$32.00", "$210.75"],
            "Status": ["Processing", "Shipped", "Delivered", "Processing", "Shipped"]
        })
        st.dataframe(recent_orders, use_container_width=True, hide_index=True)

    with col_products:
        st.markdown('<div class="section-header">Best Selling Products</div>', unsafe_allow_html=True)
        best_sellers = pd.DataFrame({
            "Product": ["Wireless Earbuds Pro", "Smart Fitness Watch", "Ergonomic Keyboard", "USB-C Hub", "Laptop Stand"],
            "Sales": [142, 98, 86, 74, 62],
            "Revenue": ["$12,765", "$14,690", "$7,731", "$2,582", "$2,163"],
            "Stock": [45, 12, 110, 8, 34]
        })
        st.dataframe(best_sellers, use_container_width=True, hide_index=True)
