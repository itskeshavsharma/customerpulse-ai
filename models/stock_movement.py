from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, String, Text, ForeignKey

from database.connection import Base


class StockMovement(Base):
    __tablename__ = "stock_movements"

    id = Column(Integer, primary_key=True, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    
    action = Column(String(50), nullable=False) # e.g., "Increase", "Decrease", "Transfer", "Set"
    previous_stock = Column(Integer, nullable=False)
    new_stock = Column(Integer, nullable=False)
    
    reason = Column(String(200), nullable=True)
    updated_by = Column(String(120), nullable=False) # email of user who did it

    created_at = Column(DateTime, default=datetime.utcnow)
