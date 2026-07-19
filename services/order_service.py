import random
import uuid
from datetime import datetime, timedelta

from database.connection import SessionLocal
from models.order import Order
from models.product import Product
from models.vendor import Vendor
from utils.logger import logger


def get_orders(vendor_id: int | None = None) -> list:
    """Return orders, optionally filtered by vendor."""
    db = SessionLocal()
    try:
        query = db.query(Order, Vendor.business_name).join(Vendor, Order.vendor_id == Vendor.id)
        if vendor_id is not None:
            query = query.filter(Order.vendor_id == vendor_id)
        return query.order_by(Order.created_at.desc()).all()
    finally:
        db.close()


def update_order_status(order_id: int, status: str) -> bool:
    """Update order status."""
    db = SessionLocal()
    try:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return False
        order.order_status = status
        db.commit()
        logger.info(f"Order {order_id} status updated to {status}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Error updating order status: {error}")
        return False
    finally:
        db.close()


def update_payment_status(order_id: int, status: str) -> bool:
    """Update payment status."""
    db = SessionLocal()
    try:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            return False
        order.payment_status = status
        db.commit()
        logger.info(f"Order {order_id} payment status updated to {status}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Error updating payment status: {error}")
        return False
    finally:
        db.close()


def seed_mock_orders():
    """Generates mock orders for testing if none exist."""
    db = SessionLocal()
    try:
        existing_count = db.query(Order).count()
        if existing_count > 0:
            return

        products = db.query(Product).all()
        if not products:
            logger.warning("No products available to generate mock orders.")
            return

        statuses = ["Pending", "Confirmed", "Processing", "Packed", "Shipped", "Out For Delivery", "Delivered", "Cancelled", "Returned"]
        pay_statuses = ["Paid", "Pending", "Failed", "Refunded"]
        names = ["Alice Smith", "Bob Jones", "Charlie Brown", "Diana Prince", "Evan Wright", "Fiona Gallagher"]
        
        for _ in range(15):
            p = random.choice(products)
            qty = random.randint(1, 4)
            order_stat = random.choice(statuses)
            pay_stat = "Paid" if order_stat in ["Shipped", "Out For Delivery", "Delivered"] else random.choice(pay_statuses)
            
            created = datetime.utcnow() - timedelta(days=random.randint(0, 30))
            
            order = Order(
                order_id=f"ORD-{uuid.uuid4().hex[:8].upper()}",
                vendor_id=p.vendor_id,
                product_id=p.id,
                customer_name=random.choice(names),
                customer_email=f"{random.choice(names).split()[0].lower()}@example.com",
                shipping_address="123 Commerce St, Seattle, WA 98101",
                sku=p.sku,
                product_name=p.name,
                quantity=qty,
                unit_price=p.selling_price,
                total_amount=p.selling_price * qty,
                payment_method=random.choice(["Credit Card", "PayPal", "Stripe"]),
                payment_status=pay_stat,
                order_status=order_stat,
                created_at=created,
                updated_at=created + timedelta(hours=2)
            )
            db.add(order)
            
        db.commit()
        logger.info("Successfully seeded mock orders.")
    except Exception as error:
        db.rollback()
        logger.error(f"Error seeding mock orders: {error}")
    finally:
        db.close()
