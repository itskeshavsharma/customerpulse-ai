"""
SQLAlchemy DB Schema model representing detected outlier anomalies.
"""
from sqlalchemy import Column, Integer, String, Float, DateTime
from datetime import datetime
from database.connection import Base

class Anomaly(Base):
    __tablename__ = "anomalies"
    
    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(Integer, index=True)
    column_name = Column(String, nullable=False)
    anomaly_index = Column(Integer, nullable=False)  # Row index in dataset
    value = Column(Float, nullable=False)
    severity = Column(String, default="Low")  # Low, Medium, Critical
    detected_at = Column(DateTime, default=datetime.utcnow)
