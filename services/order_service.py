import random
import uuid
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Optional

from database.connection import SessionLocal
from models.order import Order
from models.product import Product
from models.stock_movement import StockMovement
from models.vendor import Vendor
from utils.logger import logger


# ── Return type for create_order ─────────────────────────────────────────────
@dataclass
class OrderResult:
    success: bool
    message: str
    order_id: Optional[str] = None


def create_order(
    product_id: int,
    quantity: int,
    customer_name: str,
    customer_email: str,
    shipping_address: str,
    payment_method: str,
    placed_by: str,           # email of the user placing the order (for audit log)
) -> OrderResult:
    """
    Place a new order with full inventory validation.

    Steps (all inside a single transaction):
      1. Lock the Product row and verify stock.
      2. If quantity > stock_quantity → return failure (no DB changes).
      3. Deduct stock_quantity.
      4. Create a StockMovement record (type OUT).
      5. Create and persist the Order.

    Returns an OrderResult indicating success/failure and the new order_id.
    """
    db = SessionLocal()
    try:
        # 1. Fetch product (with a lock so concurrent orders don't race)
        product = db.query(Product).filter(Product.id == product_id).with_for_update().first()

        if not product:
            return OrderResult(success=False, message="Product not found.")

        # 2. Stock validation — prevents negative stock
        if quantity <= 0:
            return OrderResult(success=False, message="Quantity must be at least 1.")

        if quantity > product.stock_quantity:
            return OrderResult(
                success=False,
                message=(
                    f"Insufficient stock. Requested: {quantity}, "
                    f"Available: {product.stock_quantity}."
                ),
            )

        previous_stock = product.stock_quantity
        new_stock = previous_stock - quantity

        # 3. Deduct stock
        product.stock_quantity = new_stock
        product.updated_at = datetime.utcnow()

        # 4. Create StockMovement (OUT)
        movement = StockMovement(
            product_id=product.id,
            action="Reduce",          # matches the existing action vocabulary used in Inventory
            previous_stock=previous_stock,
            new_stock=new_stock,
            reason=f"Order placed — quantity {quantity}",
            updated_by=placed_by,
            created_at=datetime.utcnow(),
        )
        db.add(movement)

        # 5. Create Order
        new_order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
        order = Order(
            order_id=new_order_id,
            vendor_id=product.vendor_id,
            product_id=product.id,
            customer_name=customer_name,
            customer_email=customer_email,
            shipping_address=shipping_address,
            sku=product.sku,
            product_name=product.name,
            quantity=quantity,
            unit_price=product.selling_price,
            total_amount=product.selling_price * quantity,
            payment_method=payment_method,
            payment_status="Pending",
            order_status="Pending",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        db.add(order)

        # Commit everything atomically
        db.commit()

        logger.info(
            f"Order {new_order_id} created — product_id={product.id}, "
            f"qty={quantity}, stock {previous_stock}→{new_stock}, placed_by={placed_by}"
        )
        return OrderResult(success=True, message="Order placed successfully.", order_id=new_order_id)

    except Exception as exc:
        db.rollback()
        logger.error(f"create_order failed: {exc}")
        return OrderResult(success=False, message="An unexpected error occurred. Please try again.")
    finally:
        db.close()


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
