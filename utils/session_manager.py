"""
Session token persistence service for CustomerPulse AI.
Stores secure session tokens in a local SQLite table or persistent file store,
and reads/writes session cookies via Query Parameters / Local Browser Storage.
"""
import os
import json
import uuid
import secrets
from datetime import datetime, timedelta
import streamlit as st

from database.connection import SessionLocal, Base, engine
from sqlalchemy import Column, String, DateTime, Text, Boolean

class UserSession(Base):
    __tablename__ = "user_sessions"

    session_id = Column(String(64), primary_key=True, index=True)
    user_email = Column(String(255), nullable=False, index=True)
    user_role = Column(String(50), nullable=False)
    session_data = Column(Text, nullable=True)  # JSON string of extra state (active_dataset, current_page, etc.)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False)

# Ensure user_sessions table exists
try:
    Base.metadata.create_all(bind=engine)
except Exception:
    pass

SESSION_DURATION_DAYS = 30

def create_persistent_session(email: str, role: str, extra_state: dict = None) -> str:
    """Generate a secure session token and store in database."""
    session_id = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(days=SESSION_DURATION_DAYS)
    
    state_payload = {}
    if extra_state:
        # Save serializable keys
        for k, v in extra_state.items():
            if isinstance(v, (str, int, float, bool, dict, list)) or v is None:
                state_payload[k] = v

    db = SessionLocal()
    try:
        # Delete existing sessions for this user if any (or keep multiple devices)
        sess = UserSession(
            session_id=session_id,
            user_email=email,
            user_role=role,
            session_data=json.dumps(state_payload),
            expires_at=expires_at
        )
        db.add(sess)
        db.commit()
    except Exception as e:
        db.rollback()
    finally:
        db.close()

    # Store token in query parameters for URL/refresh persistence
    st.query_params["session_token"] = session_id
    return session_id

def validate_and_restore_session() -> dict | None:
    """Check query params for session_token and restore user session if valid."""
    session_token = st.query_params.get("session_token")
    if not session_token:
        return None

    db = SessionLocal()
    try:
        sess = db.query(UserSession).filter(UserSession.session_id == session_token).first()
        if sess:
            if sess.expires_at < datetime.utcnow():
                # Session expired
                db.delete(sess)
                db.commit()
                st.query_params.clear()
                return None
            
            # Session valid! Parse session data
            extra_data = {}
            if sess.session_data:
                try:
                    extra_data = json.loads(sess.session_data)
                except Exception:
                    pass
            
            return {
                "session_id": sess.session_id,
                "email": sess.user_email,
                "role": sess.user_role,
                "extra_data": extra_data
            }
        else:
            # Token invalid
            st.query_params.clear()
            return None
    except Exception:
        return None
    finally:
        db.close()

def update_persistent_session_data(session_token: str, extra_state: dict):
    """Update saved session state in database."""
    if not session_token:
        return
    state_payload = {}
    for k, v in extra_state.items():
        if isinstance(v, (str, int, float, bool, dict, list)) or v is None:
            state_payload[k] = v

    db = SessionLocal()
    try:
        sess = db.query(UserSession).filter(UserSession.session_id == session_token).first()
        if sess:
            sess.session_data = json.dumps(state_payload)
            db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()

def revoke_session(session_token: str = None):
    """Revoke and delete persistent session."""
    token_to_remove = session_token or st.query_params.get("session_token")
    if token_to_remove:
        db = SessionLocal()
        try:
            db.query(UserSession).filter(UserSession.session_id == token_to_remove).delete()
            db.commit()
        except Exception:
            db.rollback()
        finally:
            db.close()

    # Clear query parameters
    st.query_params.clear()
