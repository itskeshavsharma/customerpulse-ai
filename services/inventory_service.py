from database.connection import SessionLocal
from models.product import Product
from models.stock_movement import StockMovement
from models.vendor import Vendor
from utils.logger import logger


def get_inventory(vendor_id: int | None = None) -> list:
    """Return products with vendor info attached."""
    db = SessionLocal()
    try:
        query = db.query(Product, Vendor.business_name).outerjoin(Vendor, Product.vendor_id == Vendor.id)
        if vendor_id is not None:
            query = query.filter(Product.vendor_id == vendor_id)
        return query.order_by(Product.created_at.desc()).all()
    finally:
        db.close()


def update_stock(product_id: int, new_stock: int, action: str, reason: str, updated_by: str) -> bool:
    """Update stock and log movement."""
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return False

        previous_stock = product.stock_quantity
        product.stock_quantity = new_stock

        movement = StockMovement(
            product_id=product_id,
            action=action,
            previous_stock=previous_stock,
            new_stock=new_stock,
            reason=reason,
            updated_by=updated_by
        )
        db.add(movement)
        db.commit()
        logger.info(f"Stock updated for Product {product_id}: {previous_stock} -> {new_stock}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Stock update error: {error}")
        return False
    finally:
        db.close()


def update_min_max_stock(product_id: int, min_stock: int, max_stock: int) -> bool:
    """Update thresholds."""
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return False

        product.min_stock = min_stock
        product.max_stock = max_stock
        db.commit()
        logger.info(f"Thresholds updated for Product {product_id}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Threshold update error: {error}")
        return False
    finally:
        db.close()


def transfer_warehouse(product_id: int, new_warehouse: str, updated_by: str) -> bool:
    """Update warehouse and log movement."""
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            return False
        
        old_warehouse = product.warehouse
        product.warehouse = new_warehouse

        movement = StockMovement(
            product_id=product_id,
            action="Transfer",
            previous_stock=product.stock_quantity,
            new_stock=product.stock_quantity,
            reason=f"Transferred from {old_warehouse} to {new_warehouse}",
            updated_by=updated_by
        )
        db.add(movement)
        db.commit()
        logger.info(f"Warehouse transferred for Product {product_id}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Warehouse transfer error: {error}")
        return False
    finally:
        db.close()


def get_stock_movements(vendor_id: int | None = None) -> list:
    """Return history. Filter by vendor_id if not admin."""
    db = SessionLocal()
    try:
        query = db.query(StockMovement, Product.name).join(Product, StockMovement.product_id == Product.id)
        if vendor_id is not None:
            query = query.filter(Product.vendor_id == vendor_id)
        return query.order_by(StockMovement.created_at.desc()).limit(200).all()
    finally:
        db.close()
