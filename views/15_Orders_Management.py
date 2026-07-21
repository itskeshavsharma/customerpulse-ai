import streamlit as st
import pandas as pd
from datetime import date, timedelta, datetime as dt
from utils.navigation import render_header
from utils.state import get_session_state
from database.connection import SessionLocal
from models.user import User
from models.order import Order
from models.vendor import Vendor
from sqlalchemy import func
import uuid
from services.vendor_service import get_vendor_by_user_id
from services.order_service import update_order_status, update_payment_status
from models.product import Product
from models.stock_movement import StockMovement


@st.dialog("Create New Order", width="large")
def create_order_modal(role, current_vendor_id):
    state = get_session_state()
    user_email = state.get("email")
    db = SessionLocal()
    try:
        # Load products dynamically (filtered by vendor if Vendor role)
        p_query = db.query(Product).filter(Product.status == "Active")
        if role == "Vendor" and current_vendor_id is not None:
            p_query = p_query.filter(Product.vendor_id == current_vendor_id)
        products_list = p_query.all()
    finally:
        db.close()

    if not products_list:
        st.warning("No active products available to order.")
        return

    # Create mapping for selectbox
    product_options = {p.id: f"{p.name} (SKU: {p.sku})" for p in products_list}
    product_details = {p.id: p for p in products_list}

    # Form Fields
    customer_name = st.text_input("Customer Name *")
    customer_email = st.text_input("Customer Email")
    shipping_address = st.text_area("Shipping Address *")

    selected_product_id = st.selectbox("Product *", options=list(product_options.keys()), format_func=lambda x: product_options[x])
    
    # Display auto-loaded Product information
    prod = product_details[selected_product_id]
    
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("SKU", prod.sku)
    with c2:
        st.metric("Available Stock", prod.stock_quantity)
    with c3:
        st.metric("Unit Price", f"${prod.selling_price:,.2f}")

    quantity = st.number_input("Quantity *", min_value=1, value=1, step=1)
    
    col_pm, col_ps = st.columns(2)
    with col_pm:
        payment_method = st.selectbox("Payment Method", ["Cash", "UPI", "Card", "Net Banking"])
    with col_ps:
        payment_status = st.selectbox("Payment Status", ["Paid", "Pending", "Failed"])

    st.markdown("<br>", unsafe_allow_html=True)
    
    if st.button("Save Order", type="primary", use_container_width=True):
        if not customer_name.strip():
            st.error("Customer name is required.")
            return
        if not shipping_address.strip():
            st.error("Shipping Address is required.")
            return
        if quantity <= 0:
            st.error("Quantity must be greater than zero.")
            return
        if quantity > prod.stock_quantity:
            st.error(f"Insufficient stock available. Maximum available: {prod.stock_quantity}.")
            return

        # Save order and update inventory into SQLite database atomically
        db_write = SessionLocal()
        try:
            # Lock the product row for update during the transaction to prevent race conditions
            p_record = db_write.query(Product).filter(Product.id == selected_product_id).with_for_update().first()
            if not p_record:
                st.error("Selected product not found.")
                return

            if quantity <= 0:
                st.error("Quantity must be greater than zero.")
                return

            # Re-validate stock inside transaction
            if quantity > p_record.stock_quantity:
                st.error(f"Insufficient stock available. Maximum available: {p_record.stock_quantity}.")
                return

            previous_stock = p_record.stock_quantity
            new_stock = previous_stock - quantity

            # 1. Update Product stock
            p_record.stock_quantity = new_stock
            p_record.updated_at = dt.utcnow()

            new_order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"

            # 2. Log StockMovement
            movement_reason = (
                f"Order ID: {new_order_id} | "
                f"Product Name: {p_record.name} | "
                f"Vendor ID: {p_record.vendor_id} | "
                f"Movement Type: OUT | "
                f"Quantity Changed: -{quantity}"
            )
            
            movement = StockMovement(
                product_id=p_record.id,
                action="Reduce",  # Represents "OUT" stock reduction
                previous_stock=previous_stock,
                new_stock=new_stock,
                reason=movement_reason,
                updated_by=user_email if user_email else "System",
                created_at=dt.utcnow()
            )
            db_write.add(movement)

            # 3. Create Order
            new_order = Order(
                order_id=new_order_id,
                vendor_id=p_record.vendor_id,
                product_id=p_record.id,
                customer_name=customer_name.strip(),
                customer_email=customer_email.strip(),
                shipping_address=shipping_address.strip(),
                sku=p_record.sku,
                product_name=p_record.name,
                quantity=quantity,
                unit_price=p_record.selling_price,
                total_amount=p_record.selling_price * quantity,
                payment_method=payment_method,
                payment_status=payment_status,
                order_status="Pending",  # Default order status
                created_at=dt.utcnow(),
                updated_at=dt.utcnow()
            )
            db_write.add(new_order)
            
            # Commit atomically
            db_write.commit()
            st.success(f"Order {new_order_id} created and inventory updated successfully!")
            st.rerun()
        except Exception as e:
            db_write.rollback()
            st.error(f"Failed to create order: {e}")
        finally:
            db_write.close()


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
        st.markdown(f"<div style='font-size:14px;'>{order.quantity}x {order.product_name} ({order.sku})<br>Unit Price: ${order.unit_price:,.2f}<br>Total: <strong>${order.total_amount:,.2f}</strong></div>", unsafe_allow_html=True)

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
            st.download_button(
                "Download Invoice",
                data=(
                    f"INVOICE\n\n"
                    f"Order:    {order.order_id}\n"
                    f"Customer: {order.customer_name}\n"
                    f"Product:  {order.quantity}x {order.product_name} ({order.sku})\n"
                    f"Unit Price: ${order.unit_price:,.2f}\n"
                    f"Total:    ${order.total_amount:,.2f}\n"
                    f"Payment:  {order.payment_method} — {order.payment_status}\n"
                    f"Status:   {order.order_status}\n"
                ),
                file_name=f"invoice_{order.order_id}.txt",
                use_container_width=True,
            )


def get_status_badge(status):
    color_map = {
        "Pending":          ("#FEF3C7", "#D97706", "#FDE68A"),
        "Confirmed":        ("#DBEAFE", "#2563EB", "#BFDBFE"),
        "Processing":       ("#E0E7FF", "#4F46E5", "#C7D2FE"),
        "Packed":           ("#F3E8FF", "#9333EA", "#E9D5FF"),
        "Shipped":          ("#FAE8FF", "#C026D3", "#F5D0FE"),
        "Out For Delivery": ("#FFE4E6", "#E11D48", "#FECDD3"),
        "Delivered":        ("#ECFDF5", "#059669", "#A7F3D0"),
        "Cancelled":        ("#F3F4F6", "#4B5563", "#E5E7EB"),
        "Returned":         ("#FEF2F2", "#DC2626", "#FECACA"),
        "Paid":             ("#ECFDF5", "#059669", "#A7F3D0"),
        "Failed":           ("#FEF2F2", "#DC2626", "#FECACA"),
        "Refunded":         ("#F3F4F6", "#4B5563", "#E5E7EB"),
    }
    bg, fg, border = color_map.get(status, ("#F3F4F6", "#4B5563", "#E5E7EB"))
    return (
        f"<div style='background:{bg}; color:{fg}; border:1px solid {border}; "
        f"padding:4px 10px; border-radius:999px; font-size:11px; font-weight:600; "
        f"display:inline-block; text-align:center;'>{status}</div>"
    )


def render():
    state = get_session_state()
    role = state.get("role")
    user_email = state.get("email")
    
    if role not in ["Admin", "Vendor"]:
        st.error("Access Denied.")
        return

    # ── Resolve vendor_id (role-based access) ─────────────────────────────────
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

    col_title, col_action = st.columns([4, 1])
    with col_title:
        st.write("")  # space filler
    with col_action:
        if st.button("➕ New Order", type="primary", use_container_width=True):
            create_order_modal(role, vendor_id)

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
        unsafe_allow_html=True,
    )

    # ── Search & Filters (rendered first so widgets exist before queries) ──────
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        search_q = st.text_input("Search", placeholder="Order ID, Customer, Product...", label_visibility="collapsed")
    with c2:
        filter_status = st.selectbox(
            "Order Status",
            ["All", "Pending", "Confirmed", "Processing", "Packed",
             "Shipped", "Out For Delivery", "Delivered", "Cancelled", "Returned"],
            label_visibility="collapsed",
        )
    with c3:
        filter_payment = st.selectbox(
            "Payment",
            ["All", "Paid", "Pending", "Failed", "Refunded"],
            label_visibility="collapsed",
        )

    date_col1, date_col2 = st.columns(2)
    with date_col1:
        date_from = st.date_input("From Date", value=date.today() - timedelta(days=90))
    with date_col2:
        date_to = st.date_input("To Date", value=date.today())

    # ── All database work in a single session ─────────────────────────────────
    db = SessionLocal()
    try:
        # ---------- KPI aggregates (headline numbers, no search/date filter) --
        kpi_base = db.query(Order)
        if vendor_id is not None:
            kpi_base = kpi_base.filter(Order.vendor_id == vendor_id)

        total_orders      = kpi_base.count()
        pending_orders    = kpi_base.filter(Order.order_status == "Pending").count()
        processing_orders = kpi_base.filter(
            Order.order_status.in_(["Confirmed", "Processing", "Packed", "Shipped", "Out For Delivery"])
        ).count()
        delivered_orders  = kpi_base.filter(Order.order_status == "Delivered").count()
        cancelled_orders  = kpi_base.filter(Order.order_status == "Cancelled").count()

        rev_q = db.query(func.sum(Order.total_amount))
        if vendor_id is not None:
            rev_q = rev_q.filter(Order.vendor_id == vendor_id)
        revenue = float(rev_q.filter(Order.order_status.notin_(["Cancelled", "Returned"])).scalar() or 0.0)

        # ---------- Filtered table query (search + filters applied in SQL) ----
        q = db.query(Order, Vendor.business_name).join(Vendor, Order.vendor_id == Vendor.id)
        if vendor_id is not None:
            q = q.filter(Order.vendor_id == vendor_id)

        # Search — Order ID, Customer Name, Product Name
        if search_q and search_q.strip():
            p = f"%{search_q.strip()}%"
            q = q.filter(
                (Order.order_id.like(p)) |
                (Order.customer_name.like(p)) |
                (Order.product_name.like(p))
            )

        # Order status filter
        if filter_status != "All":
            q = q.filter(Order.order_status == filter_status)

        # Payment status filter
        if filter_payment != "All":
            q = q.filter(Order.payment_status == filter_payment)

        # Date range filter
        if date_from:
            q = q.filter(Order.created_at >= dt.combine(date_from, dt.min.time()))
        if date_to:
            q = q.filter(Order.created_at <= dt.combine(date_to, dt.max.time()))

        filtered = q.order_by(Order.created_at.desc()).all()

        # Build CSV export data while the session is still open
        export_rows = [
            {
                "Order ID":       o.order_id,
                "Customer":       o.customer_name,
                "Email":          o.customer_email,
                "Product":        o.product_name,
                "SKU":            o.sku,
                "Quantity":       o.quantity,
                "Unit Price":     o.unit_price,
                "Total Amount":   o.total_amount,
                "Payment Method": o.payment_method,
                "Order Status":   o.order_status,
                "Payment Status": o.payment_status,
                "Date":           o.created_at.strftime("%Y-%m-%d %H:%M"),
                "Vendor":         vname if role == "Admin" else "",
            }
            for o, vname in filtered
        ]

    finally:
        db.close()

    # ── KPI Cards ──────────────────────────────────────────────────────────────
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
        """,
        unsafe_allow_html=True,
    )

    # ── Export ─────────────────────────────────────────────────────────────────
    st.download_button(
        "📥 Export Orders",
        data=pd.DataFrame(export_rows).to_csv(index=False),
        file_name="orders.csv",
        mime="text/csv",
    )

    # ── Table ─────────────────────────────────────────────────────────────────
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
        status_html = (
            get_status_badge(o.order_status)
            + "<div style='height:4px;'></div>"
            + get_status_badge(o.payment_status)
        )
        if role == "Admin":
            c1, c2, c3, c4, c5, c6 = st.columns([1, 1.5, 2, 1, 1, 1], vertical_alignment="center")
            with c1: st.markdown(f"<div style='font-size:13px; font-weight:600;'>{vname}</div>", unsafe_allow_html=True)
            with c2: st.markdown(f"<div style='font-weight:600; font-size:13px;'>{o.order_id}</div><div style='font-size:11px; color:#6B7280;'>{o.created_at.strftime('%Y-%m-%d %H:%M')}</div>", unsafe_allow_html=True)
            with c3: st.markdown(f"<div style='font-size:13px; font-weight:500;'>{o.customer_name}</div><div style='font-size:12px; color:#6B7280;'>{o.quantity}x {o.product_name} ({o.sku})</div>", unsafe_allow_html=True)
            with c4: st.markdown(f"<div style='font-weight:700;'>${o.total_amount:,.2f}</div>", unsafe_allow_html=True)
            with c5: st.markdown(status_html, unsafe_allow_html=True)
            with c6:
                if st.button("View", key=f"view_{o.id}"):
                    order_details_modal(item, role)
        else:
            c1, c2, c3, c4, c5 = st.columns([1.5, 2.5, 1, 1, 1], vertical_alignment="center")
            with c1: st.markdown(f"<div style='font-weight:600; font-size:13px;'>{o.order_id}</div><div style='font-size:11px; color:#6B7280;'>{o.created_at.strftime('%Y-%m-%d %H:%M')}</div>", unsafe_allow_html=True)
            with c2: st.markdown(f"<div style='font-size:13px; font-weight:500;'>{o.customer_name}</div><div style='font-size:12px; color:#6B7280;'>{o.quantity}x {o.product_name} ({o.sku})</div>", unsafe_allow_html=True)
            with c3: st.markdown(f"<div style='font-weight:700;'>${o.total_amount:,.2f}</div>", unsafe_allow_html=True)
            with c4: st.markdown(status_html, unsafe_allow_html=True)
            with c5:
                if st.button("View", key=f"view_{o.id}"):
                    order_details_modal(item, role)
        st.markdown('</div>', unsafe_allow_html=True)
