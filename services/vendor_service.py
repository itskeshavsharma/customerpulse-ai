"""Database operations for the ShopSense vendor-management module."""

from database.connection import SessionLocal
from models.user import User
from models.vendor import Vendor
from services.auth_service import hash_password
from utils.logger import logger


def register_vendor(
    business_name: str,
    owner_name: str,
    email: str,
    password: str,
    phone: str,
    gst_number: str,
    address: str,
    city: str,
    state: str,
) -> dict | None:
    """Create a pending Vendor account and its linked login user."""
    db = SessionLocal()
    try:
        if db.query(User).filter(User.email == email).first():
            logger.warning(f"Vendor registration failed: email already exists: {email}")
            return None

        if db.query(Vendor).filter(Vendor.gst_number == gst_number).first():
            logger.warning(f"Vendor registration failed: GST already exists: {gst_number}")
            return None

        user = User(
            email=email,
            hashed_password=hash_password(password),
            role="Vendor",
        )
        db.add(user)
        db.flush()

        vendor = Vendor(
            user_id=user.id,
            business_name=business_name,
            owner_name=owner_name,
            email=email,
            phone=phone,
            gst_number=gst_number,
            address=address,
            city=city,
            state=state,
            status="Pending",
        )
        db.add(vendor)
        db.commit()
        db.refresh(vendor)

        logger.info(f"Vendor registered successfully: {email}")
        return {
            "id": vendor.id,
            "email": vendor.email,
            "business_name": vendor.business_name,
            "status": vendor.status,
        }
    except Exception as error:
        db.rollback()
        logger.error(f"Vendor registration error: {error}")
        return None
    finally:
        db.close()


def get_all_vendors() -> list[Vendor]:
    """Return vendors for the future Admin Vendor Management screen."""
    db = SessionLocal()
    try:
        return db.query(Vendor).order_by(Vendor.created_at.desc()).all()
    finally:
        db.close()


def update_vendor_status(vendor_id: int, status: str) -> bool:
    """Activate, suspend, or return a vendor to Pending status."""
    valid_statuses = {"Pending", "Active", "Suspended"}
    if status not in valid_statuses:
        return False

    db = SessionLocal()
    try:
        vendor = db.query(Vendor).filter(Vendor.id == vendor_id).first()
        if not vendor:
            return False

        vendor.status = status
        db.commit()
        logger.info(f"Vendor {vendor_id} status changed to {status}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Vendor status update error: {error}")
        return False
    finally:
        db.close()


def update_vendor_commission(vendor_id: int, commission: float) -> bool:
    """Update a vendor's commission percentage."""
    db = SessionLocal()
    try:
        vendor = db.query(Vendor).filter(Vendor.id == vendor_id).first()
        if not vendor:
            return False

        vendor.commission = commission
        db.commit()
        logger.info(f"Vendor {vendor_id} commission changed to {commission}")
        return True
    except Exception as error:
        db.rollback()
        logger.error(f"Vendor commission update error: {error}")
        return False
    finally:
        db.close()


def get_vendor_by_user_id(user_id: int) -> Vendor | None:
    """Return the vendor profile linked to a signed-in Vendor account."""
    db = SessionLocal()
    try:
        return db.query(Vendor).filter(Vendor.user_id == user_id).first()
    finally:
        db.close()
