"""
SQLAlchemy DB Schema model representing ingested Dataset catalogs.
"""
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from datetime import datetime
from database.connection import Base

class Dataset(Base):
    __tablename__ = "datasets"
    
    id = Column(Integer, primary_key=True, index=True)
    dataset_name = Column(String, nullable=False)
    original_filename = Column(String, nullable=False)
    stored_filename = Column(String, nullable=False)
    upload_time = Column(DateTime, default=datetime.utcnow)
    file_size = Column(Integer, nullable=False)
    rows = Column(Integer, nullable=False)
    columns = Column(Integer, nullable=False)
    status = Column(String, nullable=False, default="Uploaded")
    uploaded_by = Column(String, nullable=True)
    file_path = Column(String, nullable=False)
    encoding = Column(String, nullable=True)
    delimiter = Column(String, nullable=True)
    is_active = Column(Boolean, default=False)
