"""
SQLAlchemy DB Schema model representing corporate Users.
"""
from sqlalchemy import Column, Integer, String, DateTime
from datetime import datetime
from database.connection import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="Analyst")  # Admin, Analyst, Manager
    created_at = Column(DateTime, default=datetime.utcnow)
