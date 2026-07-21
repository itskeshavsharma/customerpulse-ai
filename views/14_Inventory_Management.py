import streamlit as st
import pandas as pd
from utils.navigation import render_header
from utils.state import get_session_state
from database.connection import SessionLocal
from models.user import User
from services.vendor_service import get_vendor_by_user_id
from models.product import Product
from models.stock_movement import StockMovement
from models.vendor import Vendor
import datetime
from sqlalchemy import func


@st.dialog("Update Stock")
def update_stock_modal(product_id, current_user_email):
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            st.error("Product not found.")
            return
            
        st.markdown(f"Update stock for **{product.name}**")
        c1, c2 = st.columns(2)
        with c1:
            action = st.selectbox("Action", ["Increase", "Reduce", "Set Exact"])
        with c2:
            amount = st.number_input("Amount / New Stock", min_value=0, step=1)
        
        reason = st.text_input("Reason (Optional)")
        
        if st.button("Save Changes", type="primary", use_container_width=True):
            previous_stock = product.stock_quantity
            new_stock = previous_stock
            if action == "Increase":
                new_stock += amount
            elif action == "Reduce":
                new_stock = max(0, new_stock - amount)
            elif action == "Set Exact":
                new_stock = amount
                
            product.stock_quantity = new_stock
            
            # Log movement
            movement = StockMovement(
                product_id=product_id,
                action=action,
                previous_stock=previous_stock,
                new_stock=new_stock,
                reason=reason,
                updated_by=current_user_email
            )
            db.add(movement)
            db.commit()
            st.success("Stock updated!")
            st.rerun()
    except Exception as e:
        db.rollback()
        st.error(f"Error updating stock: {e}")
    finally:
        db.close()


@st.dialog("Transfer Warehouse")
def transfer_warehouse_modal(product_id, current_user_email):
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            st.error("Product not found.")
            return
            
        st.markdown(f"Transfer **{product.name}** to a new warehouse.")
        new_wh = st.text_input("New Warehouse Name", value=product.warehouse or "")
        
        if st.button("Transfer", type="primary", use_container_width=True):
            old_warehouse = product.warehouse
            product.warehouse = new_wh
            
            movement = StockMovement(
                product_id=product_id,
                action="Transfer",
                previous_stock=product.stock_quantity,
                new_stock=product.stock_quantity,
                reason=f"Transferred from {old_warehouse} to {new_wh}",
                updated_by=current_user_email
            )
            db.add(movement)
            db.commit()
            st.success("Warehouse updated!")
            st.rerun()
    except Exception as e:
        db.rollback()
        st.error(f"Error transferring warehouse: {e}")
    finally:
        db.close()


@st.dialog("Update Thresholds")
def update_thresholds_modal(product_id):
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            st.error("Product not found.")
            return
            
        st.markdown(f"Set Min/Max stock for **{product.name}**")
        c1, c2 = st.columns(2)
        with c1:
            min_s = st.number_input("Minimum Stock", min_value=0, step=1, value=int(product.min_stock))
        with c2:
            max_s = st.number_input("Maximum Stock", min_value=0, step=1, value=int(product.max_stock))
            
        if st.button("Save Thresholds", type="primary", use_container_width=True):
            product.min_stock = min_s
            product.max_stock = max_s
            db.commit()
            st.success("Thresholds updated!")
            st.rerun()
    except Exception as e:
        db.rollback()
        st.error(f"Error updating thresholds: {e}")
    finally:
        db.close()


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

    render_header("Inventory Management")

    st.markdown(
        """
        <style>
        :root { --surface-bg: #FFFFFF; --border-light: #E5E7EB; --text-primary: #111827; --text-secondary: #6B7280; }
        .kpi-container { display: flex; gap: 16px; margin-bottom: 24px; flex-wrap: wrap; }
        .kpi-card { flex: 1; min-width: 150px; background: var(--surface-bg); border: 1px solid var(--border-light); border-radius: 12px; padding: 16px; box-shadow: 0 1px 3px rgba(0,0,0,0.02); transition: all 0.2s ease; }
        .kpi-card:hover { transform: translateY(-2px); box-shadow: 0 4px 12px rgba(0,0,0,0.05); }
        .kpi-label { font-size: 12px; font-weight: 600; color: var(--text-secondary); text-transform: uppercase; margin-bottom: 8px; }
        .kpi-value { font-size: 24px; font-weight: 700; color: var(--text-primary); }
        
        .alert-panel { background: #FEF2F2; border: 1px solid #FECACA; border-radius: 12px; padding: 16px; margin-bottom: 24px; }
        .alert-item { display: flex; align-items: center; gap: 8px; color: #DC2626; font-size: 14px; font-weight: 500; margin-bottom: 4px; }
        
        .filter-bar { background: var(--surface-bg); border: 1px solid var(--border-light); border-radius: 12px; padding: 16px; margin-bottom: 24px; display: flex; gap: 16px; }
        
        .table-header { background: #F9FAFB; border-top: 1px solid var(--border-light); border-bottom: 1px solid var(--border-light); padding: 12px 16px; font-size: 11px; font-weight: 600; color: var(--text-secondary); text-transform: uppercase; position: sticky; top: 0; z-index: 10; }
        .table-row { padding: 12px 16px; border-bottom: 1px solid #F3F4F6; align-items: center; transition: background-color 0.15s ease; }
        .table-row:hover { background-color: #F9FAFB; }
        
        .badge { padding: 4px 10px; border-radius: 999px; font-size: 11px; font-weight: 600; }
        .badge-healthy { background: #ECFDF5; color: #059669; border: 1px solid #A7F3D0; }
        .badge-low { background: #FFFBEB; color: #D97706; border: 1px solid #FDE68A; }
        .badge-out { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }
        </style>
        """,
        unsafe_allow_html=True
    )

    db = SessionLocal()
    try:
        # Load products with vendor info from the database
        query = db.query(Product, Vendor.business_name).outerjoin(Vendor, Product.vendor_id == Vendor.id)
        if vendor_id is not None:
            query = query.filter(Product.vendor_id == vendor_id)
        inventory_data = query.order_by(Product.created_at.desc()).all()
        
        # Load stock movements
        mov_query = db.query(StockMovement, Product.name).join(Product, StockMovement.product_id == Product.id)
        if vendor_id is not None:
            mov_query = mov_query.filter(Product.vendor_id == vendor_id)
        movements_data = mov_query.order_by(StockMovement.created_at.desc()).limit(200).all()

        # --- SQLAlchemy direct KPI Calculations ---
        # 1. Total Products
        total_products_query = db.query(Product)
        if vendor_id is not None:
            total_products_query = total_products_query.filter(Product.vendor_id == vendor_id)
        total_items = total_products_query.count()

        # 2. Total Stock
        total_stock_query = db.query(func.sum(Product.stock_quantity))
        if vendor_id is not None:
            total_stock_query = total_stock_query.filter(Product.vendor_id == vendor_id)
        total_stock_res = total_stock_query.scalar()
        total_stock = int(total_stock_res) if total_stock_res is not None else 0

        # 3. Inventory Value
        total_value_query = db.query(func.sum(Product.stock_quantity * Product.selling_price))
        if vendor_id is not None:
            total_value_query = total_value_query.filter(Product.vendor_id == vendor_id)
        total_value_res = total_value_query.scalar()
        total_value = float(total_value_res) if total_value_res is not None else 0.0

        # 4. Low Stock Products (stock_quantity <= min_stock)
        low_stock_query = db.query(Product).filter(Product.stock_quantity <= Product.min_stock)
        if vendor_id is not None:
            low_stock_query = low_stock_query.filter(Product.vendor_id == vendor_id)
        low_stock_count = low_stock_query.count()

        # 5. Out Of Stock Products (stock_quantity == 0)
        out_of_stock_query = db.query(Product).filter(Product.stock_quantity == 0)
        if vendor_id is not None:
            out_of_stock_query = out_of_stock_query.filter(Product.vendor_id == vendor_id)
        out_of_stock_count = out_of_stock_query.count()

        # 6. Average Stock
        avg_stock_query = db.query(func.avg(Product.stock_quantity))
        if vendor_id is not None:
            avg_stock_query = avg_stock_query.filter(Product.vendor_id == vendor_id)
        avg_stock_res = avg_stock_query.scalar()
        avg_stock = float(avg_stock_res) if avg_stock_res is not None else 0.0

    finally:
        db.close()

    # --- Calculations ---
    out_of_stock_prods = [p for p in inventory_data if p.Product.stock_quantity == 0]
    low_stock_prods = [p for p in inventory_data if 0 < p.Product.stock_quantity <= p.Product.min_stock]
    
    # Calculate today's stock movements
    today = datetime.date.today()
    stock_in_today = sum(
        m.StockMovement.new_stock - m.StockMovement.previous_stock 
        for m in movements_data 
        if m.StockMovement.created_at.date() == today and m.StockMovement.new_stock > m.StockMovement.previous_stock
    )
    stock_out_today = sum(
        m.StockMovement.previous_stock - m.StockMovement.new_stock 
        for m in movements_data 
        if m.StockMovement.created_at.date() == today and m.StockMovement.new_stock < m.StockMovement.previous_stock
    )

    # --- Alerts Panel ---
    if low_stock_prods or out_of_stock_prods:
        st.markdown('<div class="alert-panel">', unsafe_allow_html=True)
        st.markdown('<div style="font-weight:700; color:#991B1B; margin-bottom:8px;">Action Required</div>', unsafe_allow_html=True)
        for p in out_of_stock_prods[:3]:
            st.markdown(f'<div class="alert-item">⚠ <strong>{p.Product.name}</strong> - Out of Stock!</div>', unsafe_allow_html=True)
        for p in low_stock_prods[:5]:
            st.markdown(f'<div class="alert-item">⚠ <strong>{p.Product.name}</strong> - Only {p.Product.stock_quantity} items remaining.</div>', unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)

    tab1, tab2 = st.tabs(["Inventory", "Stock Movement History"])

    with tab1:
        # --- KPIs ---
        st.markdown(
            f"""
            <div class="kpi-container">
                <div class="kpi-card"><div class="kpi-label">Total Products</div><div class="kpi-value">{total_items}</div></div>
                <div class="kpi-card"><div class="kpi-label">Total Stock</div><div class="kpi-value">{total_stock}</div></div>
                <div class="kpi-card"><div class="kpi-label">Inventory Value</div><div class="kpi-value">${total_value:,.2f}</div></div>
                <div class="kpi-card"><div class="kpi-label">Low Stock</div><div class="kpi-value">{low_stock_count}</div></div>
                <div class="kpi-card"><div class="kpi-label">Out Of Stock</div><div class="kpi-value">{out_of_stock_count}</div></div>
                <div class="kpi-card"><div class="kpi-label">Average Stock</div><div class="kpi-value">{avg_stock:.1f}</div></div>
            </div>
            """, unsafe_allow_html=True
        )

        # --- Filters ---
        c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
        with c1: search_q = st.text_input("Search", placeholder="Search Name, SKU, Category...", label_visibility="collapsed")
        with c2: filter_status = st.selectbox("Status", ["All", "Healthy", "Low Stock", "Out Of Stock"], label_visibility="collapsed")
        
        warehouses = list(set(p.Product.warehouse for p in inventory_data if p.Product.warehouse))
        with c3: filter_wh = st.selectbox("Warehouse", ["All"] + warehouses, label_visibility="collapsed")
        
        # Export logic
        with c4:
            export_data = []
            for p in inventory_data:
                export_data.append({
                    "Product": p.Product.name, "SKU": p.Product.sku, "Category": p.Product.category,
                    "Stock": p.Product.stock_quantity, "Min": p.Product.min_stock, "Max": p.Product.max_stock,
                    "Warehouse": p.Product.warehouse, "Vendor": p.business_name if role == "Admin" else ""
                })
            df_export = pd.DataFrame(export_data)
            st.download_button("📥 Export CSV", data=df_export.to_csv(index=False), file_name="inventory.csv", mime="text/csv", use_container_width=True)

        # Apply Filters
        filtered = inventory_data
        if search_q:
            sq = search_q.lower()
            filtered = [p for p in filtered if sq in p.Product.name.lower() or sq in p.Product.sku.lower() or sq in p.Product.category.lower()]
        if filter_status != "All":
            if filter_status == "Out Of Stock": filtered = [p for p in filtered if p.Product.stock_quantity == 0]
            elif filter_status == "Low Stock": filtered = [p for p in filtered if 0 < p.Product.stock_quantity < p.Product.min_stock]
            elif filter_status == "Healthy": filtered = [p for p in filtered if p.Product.stock_quantity >= p.Product.min_stock]
        if filter_wh != "All":
            filtered = [p for p in filtered if p.Product.warehouse == filter_wh]

        # --- Table ---
        st.markdown('<div class="table-header">', unsafe_allow_html=True)
        if role == "Admin":
            h1, h2, h3, h4, h5, h6 = st.columns([1, 2, 1, 1, 1, 1.5])
            with h1: st.markdown("Vendor")
            with h2: st.markdown("Product / SKU")
            with h3: st.markdown("Category")
            with h4: st.markdown("Stock (Min/Max)")
            with h5: st.markdown("Status")
            with h6: st.markdown("Actions")
        else:
            h1, h2, h3, h4, h5 = st.columns([2.5, 1.5, 1.5, 1, 1.5])
            with h1: st.markdown("Product / SKU")
            with h2: st.markdown("Category / WH")
            with h3: st.markdown("Stock (Min/Max)")
            with h4: st.markdown("Status")
            with h5: st.markdown("Actions")
        st.markdown('</div>', unsafe_allow_html=True)

        for p in filtered:
            prod = p.Product
            st.markdown('<div class="table-row">', unsafe_allow_html=True)
            
            # Calc Status
            if prod.stock_quantity == 0:
                s_class, s_text = "badge-out", "Out Of Stock"
            elif prod.stock_quantity < prod.min_stock:
                s_class, s_text = "badge-low", "Low Stock"
            else:
                s_class, s_text = "badge-healthy", "Healthy"

            if role == "Admin":
                c1, c2, c3, c4, c5, c6 = st.columns([1, 2, 1, 1, 1, 1.5], vertical_alignment="center")
                with c1: st.markdown(f"<div style='font-size:13px; font-weight:600;'>{p.business_name}</div>", unsafe_allow_html=True)
                with c2: st.markdown(f"<div style='font-weight:600; font-size:13px;'>{prod.name}</div><div style='font-size:11px; color:#6B7280; font-family:monospace;'>{prod.sku}</div>", unsafe_allow_html=True)
                with c3: st.markdown(f"<div style='font-size:13px;'>{prod.category}</div>", unsafe_allow_html=True)
                with c4: st.markdown(f"<div style='font-weight:700;'>{prod.stock_quantity}</div><div style='font-size:10px; color:#6B7280;'>({prod.min_stock} / {prod.max_stock})</div>", unsafe_allow_html=True)
                with c5: st.markdown(f"<div class='badge {s_class}'>{s_text}</div>", unsafe_allow_html=True)
                with c6:
                    ac1, ac2, ac3 = st.columns(3)
                    with ac1:
                        if st.button("±", key=f"st_{prod.id}", help="Update Stock"): update_stock_modal(prod.id, user_email)
                    with ac2:
                        if st.button("📍", key=f"wh_{prod.id}", help="Transfer Warehouse"): transfer_warehouse_modal(prod.id, user_email)
                    with ac3:
                        if st.button("⚙", key=f"th_{prod.id}", help="Update Min/Max"): update_thresholds_modal(prod.id)
            else:
                c1, c2, c3, c4, c5 = st.columns([2.5, 1.5, 1.5, 1, 1.5], vertical_alignment="center")
                with c1: st.markdown(f"<div style='font-weight:600; font-size:14px;'>{prod.name}</div><div style='font-size:12px; color:#6B7280; font-family:monospace;'>{prod.sku}</div>", unsafe_allow_html=True)
                with c2: st.markdown(f"<div style='font-size:13px;'>{prod.category}</div><div style='font-size:11px; color:#6B7280;'>{prod.warehouse or '-'}</div>", unsafe_allow_html=True)
                with c3: st.markdown(f"<div style='font-weight:700; font-size:14px;'>{prod.stock_quantity}</div><div style='font-size:11px; color:#6B7280;'>Min: {prod.min_stock} | Max: {prod.max_stock}</div>", unsafe_allow_html=True)
                with c4: st.markdown(f"<div class='badge {s_class}'>{s_text}</div>", unsafe_allow_html=True)
                with c5:
                    ac1, ac2, ac3 = st.columns(3)
                    with ac1:
                        if st.button("±", key=f"st_{prod.id}", help="Update Stock"): update_stock_modal(prod.id, user_email)
                    with ac2:
                        if st.button("📍", key=f"wh_{prod.id}", help="Transfer Warehouse"): transfer_warehouse_modal(prod.id, user_email)
                    with ac3:
                        if st.button("⚙", key=f"th_{prod.id}", help="Update Min/Max"): update_thresholds_modal(prod.id)
            st.markdown('</div>', unsafe_allow_html=True)

    with tab2:
        st.markdown("### Stock Movement History")
        if not movements_data:
            st.info("No stock movements recorded yet.")
        else:
            hist_data = []
            for m in movements_data:
                hist_data.append({
                    "Date": m.StockMovement.created_at.strftime("%Y-%m-%d %H:%M"),
                    "Product": m.name,
                    "Action": m.StockMovement.action,
                    "Prev Stock": m.StockMovement.previous_stock,
                    "New Stock": m.StockMovement.new_stock,
                    "Reason": m.StockMovement.reason or "-",
                    "Updated By": m.StockMovement.updated_by
                })
            st.dataframe(pd.DataFrame(hist_data), use_container_width=True, hide_index=True)
