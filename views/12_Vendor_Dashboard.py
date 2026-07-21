import streamlit as st
import pandas as pd
from utils.navigation import render_header
from utils.state import get_session_state
from database.connection import SessionLocal
from models.user import User
from services.vendor_service import get_vendor_by_user_id


from models.order import Order
from models.product import Product
from sqlalchemy import func

def render():
    state = get_session_state()
    if state.get("role") != "Vendor":
        st.error("Access Denied: Vendors only.")
        return

    # Fetch vendor info and calculate dynamic KPIs
    db = SessionLocal()
    user = db.query(User).filter(User.email == state.get("email")).first()
    vendor = None
    total_revenue = 0.0
    total_orders = 0
    active_products = 0
    low_stock_alerts = 0
    
    recent_orders_df = pd.DataFrame()
    best_sellers_df = pd.DataFrame()
    
    if user:
        vendor = get_vendor_by_user_id(user.id)
        if vendor:
            # 1. Total Revenue (exclude Cancelled/Returned orders)
            rev_res = db.query(func.sum(Order.total_amount))\
                        .filter(Order.vendor_id == vendor.id)\
                        .filter(Order.order_status.notin_(["Cancelled", "Returned"]))\
                        .scalar()
            total_revenue = float(rev_res) if rev_res is not None else 0.0
            
            # 2. Total Orders
            total_orders = db.query(Order).filter(Order.vendor_id == vendor.id).count()
            
            # 3. Active Products
            active_products = db.query(Product)\
                                .filter(Product.vendor_id == vendor.id)\
                                .filter(Product.status == "Active")\
                                .count()
                                
            # 4. Low Stock Alerts
            low_stock_alerts = db.query(Product)\
                                 .filter(Product.vendor_id == vendor.id)\
                                 .filter(Product.stock_quantity <= Product.min_stock)\
                                 .count()

            # 5. Recent 5 Orders
            recent_orders_list = db.query(Order)\
                                   .filter(Order.vendor_id == vendor.id)\
                                   .order_by(Order.created_at.desc())\
                                   .limit(5)\
                                   .all()
            if recent_orders_list:
                recent_orders_df = pd.DataFrame([
                    {
                        "Order ID": o.order_id,
                        "Date": o.created_at.strftime("%Y-%m-%d %H:%M"),
                        "Amount": f"${o.total_amount:,.2f}",
                        "Status": o.order_status
                    }
                    for o in recent_orders_list
                ])

            # 6. Best Selling Top 5 Products
            best_sellers_list = db.query(
                Product.name,
                func.sum(Order.quantity).label("units_sold"),
                func.sum(Order.total_amount).label("revenue"),
                Product.stock_quantity
            ).join(Order, Product.id == Order.product_id)\
             .filter(Product.vendor_id == vendor.id)\
             .filter(Order.order_status.notin_(["Cancelled", "Returned"]))\
             .group_by(Product.id)\
             .order_by(func.sum(Order.quantity).desc())\
             .limit(5)\
             .all()
            if best_sellers_list:
                best_sellers_df = pd.DataFrame([
                    {
                        "Product": item[0],
                        "Sales": item[1],
                        "Revenue": f"${item[2]:,.2f}",
                        "Stock": item[3]
                    }
                    for item in best_sellers_list
                ])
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

    # Business Profile and Status — values loaded from Vendor table in SQLite
    _owner  = vendor.owner_name  if vendor.owner_name  else "Not Available"
    _gst    = vendor.gst_number  if vendor.gst_number  else "Not Provided"
    _status = vendor.status      if vendor.status      else "Pending"

    st.markdown(
        f"""
        <div class="profile-card">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <h2 style="margin: 0; font-size: 20px; color: #0F172A;">{vendor.business_name}</h2>
                    <p style="margin: 4px 0 0 0; color: #64748B; font-size: 14px;">Owner: {_owner} | GST: {_gst}</p>
                </div>
                <div>
                    <span class="status-badge status-{_status}">{_status}</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Stats Row (Dynamic Data)
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-title">Total Revenue</div>'
            f'<div class="metric-value">${total_revenue:,.2f}</div>'
            f'<div class="metric-trend trend-up">Live calculation</div>'
            f'</div>', unsafe_allow_html=True
        )
    with col2:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-title">Total Orders</div>'
            f'<div class="metric-value">{total_orders}</div>'
            f'<div class="metric-trend trend-up">Live calculation</div>'
            f'</div>', unsafe_allow_html=True
        )
    with col3:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-title">Active Products</div>'
            f'<div class="metric-value">{active_products}</div>'
            f'<div class="metric-trend trend-up">Live calculation</div>'
            f'</div>', unsafe_allow_html=True
        )
    with col4:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-title">Low Stock Alerts</div>'
            f'<div class="metric-value">{low_stock_alerts}</div>'
            f'<div class="metric-trend trend-down">Requires attention</div>'
            f'</div>', unsafe_allow_html=True
        )

    # Tables Row (Dynamic Data)
    col_orders, col_products = st.columns(2)
    
    with col_orders:
        st.markdown('<div class="section-header">Recent Orders</div>', unsafe_allow_html=True)
        if not recent_orders_df.empty:
            st.dataframe(recent_orders_df, use_container_width=True, hide_index=True)
        else:
            st.info("No Orders Yet")

    with col_products:
        st.markdown('<div class="section-header">Best Selling Products</div>', unsafe_allow_html=True)
        if not best_sellers_df.empty:
            st.dataframe(best_sellers_df, use_container_width=True, hide_index=True)
        else:
            st.info("No Sales Yet")
