from datetime import datetime

from sqlalchemy import Column, DateTime, Float, Integer, String, Text

from database.connection import Base


class Vendor(Base):
    __tablename__ = "vendors"

    id = Column(Integer, primary_key=True, index=True)

    # This will be linked to the Vendor user account in the next step.
    user_id = Column(Integer, nullable=True, unique=True, index=True)

    business_name = Column(String(120), nullable=False)
    owner_name = Column(String(120), nullable=False)
    email = Column(String(120), unique=True, nullable=False, index=True)
    phone = Column(String(20), nullable=False)
    gst_number = Column(String(30), unique=True, nullable=False)

    address = Column(Text, nullable=False)
    city = Column(String(60), nullable=False)
    state = Column(String(60), nullable=False)

    commission = Column(Float, default=10.0)
    status = Column(String(30), default="Pending")
    created_at = Column(DateTime, default=datetime.utcnow)
