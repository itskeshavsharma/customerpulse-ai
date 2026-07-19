from datetime import datetime, timedelta
import uuid

from sqlalchemy import Column, DateTime, Float, Integer, String, Text, ForeignKey

from database.connection import Base


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(50), unique=True, nullable=False, index=True, default=lambda: f"ORD-{uuid.uuid4().hex[:8].upper()}")
    
    vendor_id = Column(Integer, ForeignKey("vendors.id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)

    # Customer Info
    customer_name = Column(String(150), nullable=False)
    customer_email = Column(String(150), nullable=False)
    shipping_address = Column(Text, nullable=False)

    # Order Details
    sku = Column(String(100), nullable=False)
    product_name = Column(String(200), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False)
    total_amount = Column(Float, nullable=False)

    # Status
    payment_method = Column(String(50), nullable=False, default="Credit Card")
    payment_status = Column(String(50), nullable=False, default="Pending") # Paid, Pending, Failed, Refunded
    order_status = Column(String(50), nullable=False, default="Pending") # Pending, Confirmed, Processing, Packed, Shipped, Out For Delivery, Delivered, Cancelled, Returned

    # Timestamps
    expected_delivery = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(days=5))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
