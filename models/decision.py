"""
SQLAlchemy DB Schema model representing logged decisions.
"""
from sqlalchemy import Column, Integer, String, Text, DateTime
from datetime import datetime
from database.connection import Base

class Decision(Base):
    __tablename__ = "decision_recommendations"
    
    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, index=True)
    recommendation_text = Column(Text, nullable=False)
    status = Column(String, default="Pending")  # Draft, Approved, Rejected
    feedback_rating = Column(Integer, nullable=True)  # 1-5 Stars
    logged_at = Column(DateTime, default=datetime.utcnow)
