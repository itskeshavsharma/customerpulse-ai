"""
Handles user credential verification and role lookup.
"""
import bcrypt
from database.connection import SessionLocal
from models.user import User
from models.vendor import Vendor
from utils.logger import logger

def hash_password(password: str) -> str:
    """Hash a password using bcrypt."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def check_password(password: str, hashed_password: str) -> bool:
    """Check a password against a hash using bcrypt."""
    return bcrypt.checkpw(password.encode('utf-8'), hashed_password.encode('utf-8'))

def authenticate_user(email: str, password: str) -> dict | None:
    """Verify user credentials and return user info if valid."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if user and check_password(password, user.hashed_password):
            if user.role == "Vendor":
                vendor = db.query(Vendor).filter(Vendor.user_id == user.id).first()
                if not vendor or vendor.status != "Active":
                    logger.warning(f"Vendor login blocked because account is not active: {email}")
                    return None
            logger.info(f"Successfully authenticated user: {email}")
            return {"email": user.email, "role": user.role}
        logger.warning(f"Failed authentication attempt for user: {email}")
        return None
    except Exception as e:
        logger.error(f"Error during authentication: {str(e)}")
        return None
    finally:
        db.close()

def register_user(email: str, password: str, role: str = "Analyst") -> dict | None:
    """Register a new user in the database."""
    db = SessionLocal()
    try:
        # Check if user already exists
        existing_user = db.query(User).filter(User.email == email).first()
        if existing_user:
            logger.warning(f"Registration failed: User {email} already exists")
            return None
        
        # Enforce valid roles
        if role not in ["Admin", "Analyst", "Manager", "Vendor"]:
            role = "Analyst"
            
        hashed = hash_password(password)
        new_user = User(
            email=email,
            hashed_password=hashed,
            role=role
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        logger.info(f"Registered new user: {email} with role: {role}")
        return {"email": new_user.email, "role": new_user.role}
    except Exception as e:
        db.rollback()
        logger.error(f"Error during registration: {str(e)}")
        return None
    finally:
        db.close()

def reset_password(email: str, new_password: str) -> bool:
    """Reset a user's password in the database (Forgot Password helper)."""
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            logger.warning(f"Password reset failed: User {email} not found")
            return False
        
        user.hashed_password = hash_password(new_password)
        db.commit()
        logger.info(f"Password successfully reset for user: {email}")
        return True
    except Exception as e:
        db.rollback()
        logger.error(f"Error during password reset: {str(e)}")
        return False
    finally:
        db.close()

def seed_default_users():
    """Seed default roles if the database is empty."""
    db = SessionLocal()
    try:
        user_count = db.query(User).count()
        if user_count == 0:
            logger.info("No registered users found. Seeding default accounts...")
            register_user("admin@company.com", "admin123", "Admin")
            register_user("manager@company.com", "manager123", "Manager")
            register_user("analyst@company.com", "analyst123", "Analyst")
            logger.info("Default user seed complete.")
    except Exception as e:
        logger.error(f"Error seeding users: {str(e)}")
    finally:
        db.close()


