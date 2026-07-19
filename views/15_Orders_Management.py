import streamlit as st
import pandas as pd
from utils.navigation import render_header
from utils.state import get_session_state
from database.connection import SessionLocal
from models.user import User
from services.vendor_service import get_vendor_by_user_id
from services.order_service import get_orders, update_order_status, update_payment_status


@st.dialog("Order Details & Actions", width="large")
def order_details_modal(order_data, role):
    order, vendor_name = order_data
    
    st.markdown(f"### Order {order.order_id}")
    st.markdown(f"<span style='color: #6B7280; font-size:14px;'>Placed on {order.created_at.strftime('%B %d, %Y at %I:%M %p')}</span>", unsafe_allow_html=True)
    st.markdown("<hr style='margin: 12px 0;'>", unsafe_allow_html=True)
    
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Customer Information**")
        st.markdown(f"<div style='font-size:14px;'>{order.customer_name}<br>{order.customer_email}</div>", unsafe_allow_html=True)
        st.markdown("<br>**Shipping Address**", unsafe_allow_html=True)
        st.markdown(f"<div style='font-size:14px;'>{order.shipping_address}</div>", unsafe_allow_html=True)
    with c2:
        st.markdown("**Payment Summary**")
        st.markdown(f"<div style='font-size:14px;'>Method: {order.payment_method}<br>Status: {order.payment_status}</div>", unsafe_allow_html=True)
        st.markdown("<br>**Order Summary**", unsafe_allow_html=True)
        st.markdown(f"<div style='font-size:14px;'>1x {order.product_name} ({order.sku})<br>Total: <strong>${order.total_amount:,.2f}</strong></div>", unsafe_allow_html=True)

    st.markdown("<br>#### Order Timeline", unsafe_allow_html=True)
    timeline_states = ["Pending", "Confirmed", "Processing", "Packed", "Shipped", "Out For Delivery", "Delivered"]
    
    if order.order_status in ["Cancelled", "Returned"]:
        st.error(f"Order was {order.order_status}")
    else:
        current_idx = timeline_states.index(order.order_status) if order.order_status in timeline_states else 0
        timeline_html = "<div style='display:flex; justify-content:space-between; align-items:center; margin-top: 10px; margin-bottom: 20px; font-size: 12px; color: #6B7280;'>"
        for i, state in enumerate(timeline_states):
            color = "#000000" if i <= current_idx else "#E5E7EB"
            weight = "bold" if i == current_idx else "normal"
            timeline_html += f"<div style='text-align:center; color:{color}; font-weight:{weight};'>•<br>{state}</div>"
            if i < len(timeline_states) - 1:
                line_color = "#000000" if i < current_idx else "#E5E7EB"
                timeline_html += f"<div style='flex-grow: 1; height: 2px; background: {line_color}; margin: 0 8px; margin-top: -14px;'></div>"
        timeline_html += "</div>"
        st.markdown(timeline_html, unsafe_allow_html=True)

    if role == "Vendor":
        st.markdown("<hr style='margin: 16px 0;'>", unsafe_allow_html=True)
        st.markdown("#### Actions")
        ac1, ac2, ac3, ac4 = st.columns(4)
        with ac1:
            if order.order_status == "Pending":
                if st.button("Accept Order", type="primary", use_container_width=True):
                    update_order_status(order.id, "Confirmed")
                    st.rerun()
            elif order.order_status == "Confirmed":
                if st.button("Start Processing", type="primary", use_container_width=True):
                    update_order_status(order.id, "Processing")
                    st.rerun()
            elif order.order_status == "Processing":
                if st.button("Mark Packed", type="primary", use_container_width=True):
                    update_order_status(order.id, "Packed")
                    st.rerun()
            elif order.order_status == "Packed":
                if st.button("Mark Shipped", type="primary", use_container_width=True):
                    update_order_status(order.id, "Shipped")
                    st.rerun()
            elif order.order_status == "Shipped":
                if st.button("Out for Delivery", type="primary", use_container_width=True):
                    update_order_status(order.id, "Out For Delivery")
                    st.rerun()
            elif order.order_status == "Out For Delivery":
                if st.button("Mark Delivered", type="primary", use_container_width=True):
                    update_order_status(order.id, "Delivered")
                    update_payment_status(order.id, "Paid")
                    st.rerun()
        with ac2:
            if order.order_status in ["Pending", "Confirmed", "Processing"]:
                if st.button("Reject / Cancel", use_container_width=True):
                    update_order_status(order.id, "Cancelled")
                    update_payment_status(order.id, "Refunded")
                    st.rerun()
        with ac4:
            st.download_button("Download Invoice", data=f"INVOICE\n\nOrder: {order.order_id}\nTotal: ${order.total_amount:,.2f}", file_name=f"invoice_{order.order_id}.txt", use_container_width=True)


def get_status_badge(status):
    color_map = {
        "Pending": ("#FEF3C7", "#D97706", "#FDE68A"),
        "Confirmed": ("#DBEAFE", "#2563EB", "#BFDBFE"),
        "Processing": ("#E0E7FF", "#4F46E5", "#C7D2FE"),
        "Packed": ("#F3E8FF", "#9333EA", "#E9D5FF"),
        "Shipped": ("#FAE8FF", "#C026D3", "#F5D0FE"),
        "Out For Delivery": ("#FFE4E6", "#E11D48", "#FECDD3"),
        "Delivered": ("#ECFDF5", "#059669", "#A7F3D0"),
        "Cancelled": ("#F3F4F6", "#4B5563", "#E5E7EB"),
        "Returned": ("#FEF2F2", "#DC2626", "#FECACA"),
        
        "Paid": ("#ECFDF5", "#059669", "#A7F3D0"),
        "Failed": ("#FEF2F2", "#DC2626", "#FECACA"),
        "Refunded": ("#F3F4F6", "#4B5563", "#E5E7EB")
    }
    bg, fg, border = color_map.get(status, ("#F3F4F6", "#4B5563", "#E5E7EB"))
    return f"<div style='background:{bg}; color:{fg}; border:1px solid {border}; padding:4px 10px; border-radius:999px; font-size:11px; font-weight:600; display:inline-block; text-align:center;'>{status}</div>"


def render():
    state = get_session_state()
    role = state.get("role")
    user_email = state.get("email")
    
    if role not in ["Admin", "Vendor"]:
        st.error("Access Denied.")
        return

    db = SessionLocal()
    vendor_id = None
    if role == "Vendor":
        user = db.query(User).filter(User.email == user_email).first()
        if user:
            vendor = get_vendor_by_user_id(user.id)
            if vendor:
                vendor_id = vendor.id
    db.close()

    render_header("Orders Management")

    st.markdown(
        """
        <style>
        :root { --surface-bg: #FFFFFF; --border-light: #E5E7EB; --text-primary: #111827; --text-secondary: #6B7280; }
        .kpi-container { display: flex; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }
        .kpi-card { flex: 1; min-width: 150px; background: var(--surface-bg); border: 1px solid var(--border-light); border-radius: 12px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.02); transition: all 0.2s ease; }
        .kpi-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.05); }
        .kpi-label { font-size: 12px; font-weight: 600; color: var(--text-secondary); text-transform: uppercase; margin-bottom: 8px; }
        .kpi-value { font-size: 24px; font-weight: 700; color: var(--text-primary); }
        
        .table-header { background: #F9FAFB; border-top: 1px solid var(--border-light); border-bottom: 1px solid var(--border-light); padding: 12px 16px; font-size: 11px; font-weight: 600; color: var(--text-secondary); text-transform: uppercase; position: sticky; top: 0; z-index: 10; }
        .table-row { padding: 12px 16px; border-bottom: 1px solid #F3F4F6; align-items: center; transition: background-color 0.15s ease; }
        .table-row:hover { background-color: #F9FAFB; }
        </style>
        """,
        unsafe_allow_html=True
    )

    orders_data = get_orders(vendor_id)

    # --- KPIs ---
    total_orders = len(orders_data)
    pending_orders = sum(1 for o, _ in orders_data if o.order_status == "Pending")
    processing_orders = sum(1 for o, _ in orders_data if o.order_status in ["Confirmed", "Processing", "Packed", "Shipped", "Out For Delivery"])
    delivered_orders = sum(1 for o, _ in orders_data if o.order_status == "Delivered")
    cancelled_orders = sum(1 for o, _ in orders_data if o.order_status == "Cancelled")
    revenue = sum(o.total_amount for o, _ in orders_data if o.order_status not in ["Cancelled", "Returned"])

    st.markdown(
        f"""
        <div class="kpi-container">
            <div class="kpi-card"><div class="kpi-label">Total Orders</div><div class="kpi-value">{total_orders}</div></div>
            <div class="kpi-card"><div class="kpi-label">Pending</div><div class="kpi-value" style="color:#D97706;">{pending_orders}</div></div>
            <div class="kpi-card"><div class="kpi-label">Processing</div><div class="kpi-value" style="color:#4F46E5;">{processing_orders}</div></div>
            <div class="kpi-card"><div class="kpi-label">Delivered</div><div class="kpi-value" style="color:#059669;">{delivered_orders}</div></div>
            <div class="kpi-card"><div class="kpi-label">Cancelled</div><div class="kpi-value" style="color:#4B5563;">{cancelled_orders}</div></div>
            <div class="kpi-card"><div class="kpi-label">Total Revenue</div><div class="kpi-value">${revenue:,.2f}</div></div>
        </div>
        """, unsafe_allow_html=True
    )

    # --- Filters ---
    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    with c1: search_q = st.text_input("Search", placeholder="Order ID, Customer, Product...", label_visibility="collapsed")
    with c2: filter_status = st.selectbox("Order Status", ["All", "Pending", "Processing", "Shipped", "Delivered", "Cancelled"], label_visibility="collapsed")
    with c3: filter_payment = st.selectbox("Payment", ["All", "Paid", "Pending", "Failed", "Refunded"], label_visibility="collapsed")
    
    with c4:
        export_data = []
        for o, vname in orders_data:
            export_data.append({
                "OrderID": o.order_id, "Customer": o.customer_name, "Product": o.product_name,
                "Amount": o.total_amount, "OrderStatus": o.order_status, "PaymentStatus": o.payment_status,
                "Vendor": vname if role == "Admin" else ""
            })
        df_export = pd.DataFrame(export_data)
        st.download_button("📥 Export Orders", data=df_export.to_csv(index=False), file_name="orders.csv", mime="text/csv", use_container_width=True)

    # Apply Filters
    filtered = orders_data
    if search_q:
        sq = search_q.lower()
        filtered = [(o, v) for o, v in filtered if sq in o.order_id.lower() or sq in o.customer_name.lower() or sq in o.product_name.lower()]
    if filter_status != "All":
        if filter_status == "Processing":
            filtered = [(o, v) for o, v in filtered if o.order_status in ["Confirmed", "Processing", "Packed", "Out For Delivery"]]
        else:
            filtered = [(o, v) for o, v in filtered if o.order_status == filter_status]
    if filter_payment != "All":
        filtered = [(o, v) for o, v in filtered if o.payment_status == filter_payment]

    # --- Table ---
    st.markdown('<div class="table-header">', unsafe_allow_html=True)
    if role == "Admin":
        h1, h2, h3, h4, h5, h6 = st.columns([1, 1.5, 2, 1, 1, 1])
        with h1: st.markdown("Vendor")
        with h2: st.markdown("Order ID & Date")
        with h3: st.markdown("Customer & Product")
        with h4: st.markdown("Amount")
        with h5: st.markdown("Status")
        with h6: st.markdown("Actions")
    else:
        h1, h2, h3, h4, h5 = st.columns([1.5, 2.5, 1, 1, 1])
        with h1: st.markdown("Order ID & Date")
        with h2: st.markdown("Customer & Product")
        with h3: st.markdown("Amount")
        with h4: st.markdown("Status")
        with h5: st.markdown("Actions")
    st.markdown('</div>', unsafe_allow_html=True)

    if not filtered:
        st.info("No orders found matching the filters.")

    for item in filtered:
        o, vname = item
        st.markdown('<div class="table-row">', unsafe_allow_html=True)
        
        status_html = get_status_badge(o.order_status) + "<div style='height:4px;'></div>" + get_status_badge(o.payment_status)

        if role == "Admin":
            c1, c2, c3, c4, c5, c6 = st.columns([1, 1.5, 2, 1, 1, 1], vertical_alignment="center")
            with c1: st.markdown(f"<div style='font-size:13px; font-weight:600;'>{vname}</div>", unsafe_allow_html=True)
            with c2: st.markdown(f"<div style='font-weight:600; font-size:13px;'>{o.order_id}</div><div style='font-size:11px; color:#6B7280;'>{o.created_at.strftime('%Y-%m-%d %H:%M')}</div>", unsafe_allow_html=True)
            with c3: st.markdown(f"<div style='font-size:13px; font-weight:500;'>{o.customer_name}</div><div style='font-size:12px; color:#6B7280;'>{o.quantity}x {o.product_name}</div>", unsafe_allow_html=True)
            with c4: st.markdown(f"<div style='font-weight:700;'>${o.total_amount:,.2f}</div>", unsafe_allow_html=True)
            with c5: st.markdown(status_html, unsafe_allow_html=True)
            with c6:
                if st.button("View", key=f"view_{o.id}"): order_details_modal(item, role)
        else:
            c1, c2, c3, c4, c5 = st.columns([1.5, 2.5, 1, 1, 1], vertical_alignment="center")
            with c1: st.markdown(f"<div style='font-weight:600; font-size:13px;'>{o.order_id}</div><div style='font-size:11px; color:#6B7280;'>{o.created_at.strftime('%Y-%m-%d %H:%M')}</div>", unsafe_allow_html=True)
            with c2: st.markdown(f"<div style='font-size:13px; font-weight:500;'>{o.customer_name}</div><div style='font-size:12px; color:#6B7280;'>{o.quantity}x {o.product_name}</div>", unsafe_allow_html=True)
            with c3: st.markdown(f"<div style='font-weight:700;'>${o.total_amount:,.2f}</div>", unsafe_allow_html=True)
            with c4: st.markdown(status_html, unsafe_allow_html=True)
            with c5:
                if st.button("View", key=f"view_{o.id}"): order_details_modal(item, role)
                
        st.markdown('</div>', unsafe_allow_html=True)
