import streamlit as st
from utils.navigation import render_header
from utils.state import get_session_state
from database.connection import SessionLocal
from models.user import User
from models.product import Product
from sqlalchemy import func
from services.vendor_service import get_vendor_by_user_id


@st.dialog("Add New Product", width="large")
def add_product_modal(vendor_id):
    st.markdown("<p style='color:#6B7280; font-size:14px; margin-top:-10px; margin-bottom:20px;'>Fill in the details to add a new product to your catalog.</p>", unsafe_allow_html=True)
    with st.form("add_product_form", clear_on_submit=True, border=False):
        c1, c2 = st.columns(2)
        with c1:
            p_name = st.text_input("Product Name *", placeholder="E.g. Wireless Earbuds")
            p_cat = st.selectbox("Category *", ["Electronics", "Fashion", "Home", "Books", "Sports", "Others"])
            p_brand = st.text_input("Brand", placeholder="E.g. Sony")
            p_sku = st.text_input("SKU *", placeholder="Unique identifier")
            p_status = st.selectbox("Status *", ["Active", "Inactive"])
        with c2:
            p_sell = st.number_input("Selling Price ($) *", min_value=0.0, format="%.2f", step=1.0)
            p_cost = st.number_input("Cost Price ($) *", min_value=0.0, format="%.2f", step=1.0)
            p_stock = st.number_input("Stock Quantity *", min_value=0, step=1)
            p_warehouse = st.text_input("Warehouse", placeholder="E.g. WH-East")
        
        p_desc = st.text_area("Description", placeholder="Detailed product description...")
        
        st.markdown("<br>", unsafe_allow_html=True)
        sub_col1, sub_col2, sub_col3 = st.columns([1, 1, 1])
        with sub_col2:
            if st.form_submit_button("Save Product", type="primary", use_container_width=True):
                if not p_name or not p_sku:
                    st.error("Product Name and SKU are required.")
                else:
                    db = SessionLocal()
                    try:
                        # Check SKU uniqueness for this vendor
                        existing = db.query(Product).filter(Product.vendor_id == vendor_id, Product.sku == p_sku).first()
                        if existing:
                            st.error("Failed to add product. SKU might already exist.")
                        else:
                            new_product = Product(
                                vendor_id=vendor_id,
                                name=p_name,
                                category=p_cat,
                                brand=p_brand,
                                sku=p_sku,
                                status=p_status,
                                selling_price=p_sell,
                                cost_price=p_cost,
                                stock_quantity=p_stock,
                                warehouse=p_warehouse,
                                description=p_desc,
                            )
                            db.add(new_product)
                            db.commit()
                            st.success("Product added successfully!")
                            st.rerun()
                    except Exception as e:
                        db.rollback()
                        st.error(f"Error adding product: {e}")
                    finally:
                        db.close()


@st.dialog("Edit Product", width="large")
def edit_product_modal(vendor_id, product_id):
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id, Product.vendor_id == vendor_id).first()
        if not product:
            st.error("Product not found.")
            return
            
        st.markdown(f"<p style='color:#6B7280; font-size:14px; margin-top:-10px; margin-bottom:20px;'>Updating details for <strong>{product.name}</strong></p>", unsafe_allow_html=True)
        with st.form(f"edit_form_{product.id}", border=False):
            c1, c2 = st.columns(2)
            with c1:
                e_name = st.text_input("Product Name *", value=product.name)
                cats = ["Electronics", "Fashion", "Home", "Books", "Sports", "Others"]
                e_cat = st.selectbox("Category *", cats, index=cats.index(product.category) if product.category in cats else 0)
                e_brand = st.text_input("Brand", value=product.brand or "")
                e_sku = st.text_input("SKU *", value=product.sku)
                e_status = st.selectbox("Status *", ["Active", "Inactive"], index=0 if product.status == "Active" else 1)
            with c2:
                e_sell = st.number_input("Selling Price ($) *", min_value=0.0, format="%.2f", value=float(product.selling_price), step=1.0)
                e_cost = st.number_input("Cost Price ($) *", min_value=0.0, format="%.2f", value=float(product.cost_price), step=1.0)
                e_stock = st.number_input("Stock Quantity *", min_value=0, step=1, value=int(product.stock_quantity))
                e_warehouse = st.text_input("Warehouse", value=product.warehouse or "")
                
            e_desc = st.text_area("Description", value=product.description or "")
            
            st.markdown("<br>", unsafe_allow_html=True)
            sub_col1, sub_col2, sub_col3 = st.columns([1, 1, 1])
            with sub_col2:
                if st.form_submit_button("Update Product", type="primary", use_container_width=True):
                    if not e_name or not e_sku:
                        st.error("Product Name and SKU are required.")
                    else:
                        # Check SKU uniqueness
                        existing = db.query(Product).filter(Product.vendor_id == vendor_id, Product.sku == e_sku, Product.id != product_id).first()
                        if existing:
                            st.error("Failed to update. SKU already exists.")
                        else:
                            product.name = e_name
                            product.category = e_cat
                            product.brand = e_brand
                            product.sku = e_sku
                            product.status = e_status
                            product.selling_price = e_sell
                            product.cost_price = e_cost
                            product.stock_quantity = e_stock
                            product.warehouse = e_warehouse
                            product.description = e_desc
                            db.commit()
                            st.success("Updated successfully!")
                            st.rerun()
    finally:
        db.close()


@st.dialog("Delete Product")
def delete_product_modal(vendor_id, product_id):
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id, Product.vendor_id == vendor_id).first()
        if not product:
            st.error("Product not found.")
            return
            
        st.markdown(f"Are you sure you want to permanently delete **{product.name}**? This action cannot be undone.")
        c1, c2 = st.columns(2)
        with c1:
            if st.button("Cancel", use_container_width=True):
                st.rerun()
        with c2:
            if st.button("Delete Product", type="primary", use_container_width=True):
                db.delete(product)
                db.commit()
                st.success("Product deleted!")
                st.rerun()
    finally:
        db.close()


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

    render_header("Products")

    st.markdown(
        """
        <style>
        /* Modern SaaS Typography & Variables */
        :root {
            --surface-bg: #FFFFFF;
            --border-light: #E5E7EB;
            --text-primary: #111827;
            --text-secondary: #6B7280;
            --accent-black: #000000;
        }

        /* Smooth Fade In */
        @keyframes fadeIn { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: translateY(0); } }
        .animate-fade { animation: fadeIn 0.4s ease-out forwards; }

        /* KPI Cards */
        .kpi-container { display: flex; gap: 16px; margin-bottom: 24px; }
        .kpi-card {
            flex: 1;
            background: var(--surface-bg);
            border: 1px solid var(--border-light);
            border-radius: 16px;
            padding: 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.03);
            transition: all 0.2s ease;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .kpi-card:hover {
            transform: translateY(-2px);
            box-shadow: 0 8px 16px rgba(0,0,0,0.06);
            border-color: #D1D5DB;
        }
        .kpi-label { font-size: 13px; font-weight: 600; color: var(--text-secondary); text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 8px; }
        .kpi-value { font-size: 28px; font-weight: 700; color: var(--text-primary); line-height: 1.1; }

        /* Floating Header/Filters */
        .filter-bar {
            background: var(--surface-bg);
            border: 1px solid var(--border-light);
            border-radius: 12px;
            padding: 16px;
            margin-bottom: 24px;
            display: flex;
            align-items: center;
            gap: 16px;
            box-shadow: 0 1px 3px rgba(0,0,0,0.02);
        }

        /* Modern Table Setup */
        .table-header {
            background-color: #F9FAFB;
            border-bottom: 1px solid var(--border-light);
            border-top: 1px solid var(--border-light);
            padding: 12px 16px;
            font-size: 12px;
            font-weight: 600;
            color: var(--text-secondary);
            text-transform: uppercase;
            letter-spacing: 0.05em;
            position: sticky;
            top: 0;
            z-index: 10;
        }
        .table-row {
            padding: 16px;
            border-bottom: 1px solid #F3F4F6;
            transition: background-color 0.15s ease;
            align-items: center;
        }
        .table-row:hover { background-color: #F9FAFB; }
        .table-row:nth-child(even) { background-color: #FAFAFA; }

        /* Badges */
        .badge { padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; display: inline-block; }
        .badge-active { background: #ECFDF5; color: #059669; border: 1px solid #A7F3D0; }
        .badge-inactive { background: #F3F4F6; color: #4B5563; border: 1px solid #E5E7EB; }
        .badge-danger { background: #FEF2F2; color: #DC2626; border: 1px solid #FECACA; }

        /* Empty State */
        .empty-state {
            text-align: center;
            padding: 60px 20px;
            background: var(--surface-bg);
            border: 1px dashed #D1D5DB;
            border-radius: 16px;
            margin-top: 24px;
        }
        .empty-icon { font-size: 48px; margin-bottom: 16px; }
        .empty-title { font-size: 18px; font-weight: 600; color: var(--text-primary); margin-bottom: 8px; }
        .empty-desc { font-size: 14px; color: var(--text-secondary); margin-bottom: 24px; }
        
        .img-thumb { width: 40px; height: 40px; background: #F3F4F6; border-radius: 8px; display: flex; align-items: center; justify-content: center; font-size: 10px; color: #9CA3AF; border: 1px solid #E5E7EB; }
        
        /* Floating Button Wrapper for aesthetic */
        .floating-action { text-align: right; margin-bottom: 16px; }
        </style>
        """,
        unsafe_allow_html=True
    )

    db = SessionLocal()
    try:
        # Get categories and statuses from database records of the vendor to populate filters
        db_categories = db.query(Product.category).filter(Product.vendor_id == vendor.id).distinct().all()
        categories_list = ["All"] + sorted([c[0] for c in db_categories if c[0]])
        
        db_statuses = db.query(Product.status).filter(Product.vendor_id == vendor.id).distinct().all()
        statuses_list = ["All"] + sorted([s[0] for s in db_statuses if s[0]])
        
        # Total products count
        total_products = db.query(Product).filter(Product.vendor_id == vendor.id).count()
        
        # Active products count
        active_products = db.query(Product).filter(
            Product.vendor_id == vendor.id, 
            Product.status == "Active"
        ).count()
        
        # Out of stock count
        out_of_stock = db.query(Product).filter(
            Product.vendor_id == vendor.id, 
            Product.stock_quantity == 0
        ).count()
        
        # Low stock count (stock_quantity > 0 and stock_quantity < 10)
        low_stock = db.query(Product).filter(
            Product.vendor_id == vendor.id, 
            Product.stock_quantity > 0, 
            Product.stock_quantity < 10
        ).count()
        
        # Average price
        avg_price_res = db.query(func.avg(Product.selling_price)).filter(
            Product.vendor_id == vendor.id
        ).scalar()
        avg_price = float(avg_price_res) if avg_price_res is not None else 0.0

        # We need to know if the vendor has any products at all to render the initial empty state
        has_any_products = total_products > 0
    finally:
        db.close()

    st.markdown(
        f"""
        <div class="kpi-container animate-fade">
            <div class="kpi-card">
                <div class="kpi-label">Total Products</div>
                <div class="kpi-value">{total_products}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Active</div>
                <div class="kpi-value">{active_products}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Out of Stock</div>
                <div class="kpi-value">{out_of_stock}</div>
            </div>
            <div class="kpi-card" style="{'border-color: #FECACA; background-color: #FEF2F2;' if low_stock > 0 else ''}">
                <div class="kpi-label" style="{'color: #DC2626;' if low_stock > 0 else ''}">Low Stock</div>
                <div class="kpi-value" style="{'color: #DC2626;' if low_stock > 0 else ''}">{low_stock}</div>
            </div>
            <div class="kpi-card">
                <div class="kpi-label">Avg Price</div>
                <div class="kpi-value">${avg_price:.2f}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # --- Floating Add Button & Filters ---
    action_col, filter_c1, filter_c2, filter_c3 = st.columns([1.5, 2, 1.2, 1.2], vertical_alignment="bottom")
    with action_col:
        if st.button("➕ Add Product", type="primary", use_container_width=True):
            add_product_modal(vendor.id)
    with filter_c1:
        search_query = st.text_input("Search", placeholder="Search by name, SKU, brand...", label_visibility="collapsed")
    with filter_c2:
        cat_filter = st.selectbox("Category", categories_list, label_visibility="collapsed")
    with filter_c3:
        status_filter = st.selectbox("Status", statuses_list, label_visibility="collapsed")

    # --- Query and Filter Products from SQLite ---
    db = SessionLocal()
    try:
        query = db.query(Product).filter(Product.vendor_id == vendor.id)
        
        if search_query:
            search_pattern = f"%{search_query}%"
            query = query.filter(
                (Product.name.like(search_pattern)) |
                (Product.sku.like(search_pattern)) |
                (Product.brand.like(search_pattern))
            )
            
        if cat_filter != "All":
            query = query.filter(Product.category == cat_filter)
            
        if status_filter != "All":
            query = query.filter(Product.status == status_filter)
            
        filtered_products = query.order_by(Product.created_at.desc()).all()
    finally:
        db.close()

    # --- Empty State ---
    if not has_any_products:
        st.markdown(
            """
            <div class="empty-state animate-fade">
                <div class="empty-icon">📦</div>
                <div class="empty-title">No Products Yet</div>
                <div class="empty-desc">Get started by adding your first product to your catalog.</div>
            </div>
            """,
            unsafe_allow_html=True
        )
        return
    elif not filtered_products:
        st.info("No products match the selected filters.")
        return

    # --- Modern Data Table ---
    st.markdown('<div class="table-header animate-fade">', unsafe_allow_html=True)
    h1, h2, h3, h4, h5, h6, h7 = st.columns([0.5, 3, 1.5, 1, 1, 1, 1])
    with h1: st.markdown("Img")
    with h2: st.markdown("Product Details")
    with h3: st.markdown("Category")
    with h4: st.markdown("Price")
    with h5: st.markdown("Stock")
    with h6: st.markdown("Status")
    with h7: st.markdown("Actions")
    st.markdown('</div>', unsafe_allow_html=True)

    for p in filtered_products:
        st.markdown('<div class="table-row animate-fade">', unsafe_allow_html=True)
        c1, c2, c3, c4, c5, c6, c7 = st.columns([0.5, 3, 1.5, 1, 1, 1, 1], vertical_alignment="center")
        with c1:
            st.markdown('<div class="img-thumb">IMG</div>', unsafe_allow_html=True)
        with c2:
            st.markdown(f"<div style='font-weight:600; color:#111827; font-size:14px; margin-bottom:2px;'>{p.name}</div><div style='font-size:12px; color:#6B7280; font-family:monospace;'>{p.sku} • {p.brand or 'No Brand'}</div>", unsafe_allow_html=True)
        with c3:
            st.markdown(f"<div style='font-size:14px; color:#374151;'>{p.category}</div>", unsafe_allow_html=True)
        with c4:
            st.markdown(f"<div style='font-weight:500; font-size:14px; color:#111827;'>${p.selling_price:.2f}</div>", unsafe_allow_html=True)
        with c5:
            if p.stock_quantity < 10:
                st.markdown(f"<div style='font-weight:600; color:#DC2626; font-size:14px;'>{p.stock_quantity} <span style='font-size:10px; margin-left:4px; border:1px solid #FECACA; padding:2px 6px; border-radius:4px; background:#FEF2F2;'>LOW</span></div>", unsafe_allow_html=True)
            else:
                st.markdown(f"<div style='font-size:14px; color:#374151;'>{p.stock_quantity}</div>", unsafe_allow_html=True)
        with c6:
            badge_class = "badge-active" if p.status == "Active" else "badge-inactive"
            st.markdown(f"<div class='badge {badge_class}'>{p.status}</div>", unsafe_allow_html=True)
        with c7:
            ac1, ac2 = st.columns(2)
            with ac1:
                if st.button("✎", key=f"edit_{p.id}", help="Edit Product"):
                    edit_product_modal(vendor.id, p.id)
            with ac2:
                if st.button("🗑️", key=f"del_{p.id}", help="Delete Product"):
                    delete_product_modal(vendor.id, p.id)
        st.markdown('</div>', unsafe_allow_html=True)
