from database.connection import SessionLocal
from models.product import Product
from utils.logger import logger


def get_products_by_vendor(vendor_id: int) -> list[Product]:
    """Return all products for a specific vendor."""
    db = SessionLocal()
    try:
        return db.query(Product).filter(Product.vendor_id == vendor_id).order_by(Product.created_at.desc()).all()
    finally:
        db.close()


def add_product(
    vendor_id: int,
    name: str,
    category: str,
    description: str,
    brand: str,
    sku: str,
    selling_price: float,
    cost_price: float,
    stock_quantity: int,
    warehouse: str,
    status: str = "Active",
) -> Product | None:
    """Create a new product."""
    db = SessionLocal()
    try:
        # Check if SKU already exists for this vendor
        if db.query(Product).filter(Product.vendor_id == vendor_id, Product.sku == sku).first():
            logger.warning(f"Product creation failed: SKU {sku} already exists for vendor {vendor_id}")
            return None

        product = Product(
            vendor_id=vendor_id,
            name=name,
            category=category,
            description=description,
            brand=brand,
            sku=sku,
            selling_price=selling_price,
            cost_price=cost_price,
            stock_quantity=stock_quantity,
            warehouse=warehouse,
            status=status,
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        logger.info(f"Product added successfully: {name} (SKU: {sku})")
        return product
    except Exception as error:
        db.rollback()
        logger.error(f"Product addition error: {error}")
        return None
    finally:
        db.close()


def update_product(
    product_id: int,
    vendor_id: int,
    name: str,
    category: str,
    description: str,
    brand: str,
    sku: str,
    selling_price: float,
    cost_price: float,
    stock_quantity: int,
    warehouse: str,
    status: str,
) -> bool:
    """Update an existing product."""
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id, Product.vendor_id == vendor_id).first()
        if not product:
            return False

        # Check SKU uniqueness if changed
        if product.sku != sku:
            if db.query(Product).filter(Product.vendor_id == vendor_id, Product.sku == sku).first():
                logger.warning(f"Product update failed: SKU {sku} already exists for vendor {vendor_id}")
                return False

        product.name = name
        product.category = category
        product.description = description
        product.brand = brand
        product.sku = sku
        product.selling_price = selling_price
        product.cost_price = cost_price
        product.stock_quantity = stock_quantity
        product.warehouse = warehouse
        product.status = status

        db.commit()
        logger.info(f"Product updated successfully: {product_id}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Product update error: {error}")
        return False
    finally:
        db.close()


def delete_product(product_id: int, vendor_id: int) -> bool:
    """Delete a product."""
    db = SessionLocal()
    try:
        product = db.query(Product).filter(Product.id == product_id, Product.vendor_id == vendor_id).first()
        if not product:
            return False
            
        db.delete(product)
        db.commit()
        logger.info(f"Product deleted successfully: {product_id}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Product deletion error: {error}")
        return False
    finally:
        db.close()
