"""Audit log model for tracking all user actions."""
from sqlalchemy import Column, String, DateTime, Boolean, ForeignKey, JSON, Enum
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
import uuid
import enum

from app.database import Base


class AuditAction(str, enum.Enum):
    """Audit action types."""
    LOGIN = "login"
    LOGOUT = "logout"
    LOGIN_FAILED = "login_failed"
    UPLOAD = "upload"
    QUERY = "query"
    DELETE = "delete"
    SHARE_CODE_GENERATED = "share_code_generated"
    SHARE_CODE_USED = "share_code_used"
    SHARE_CODE_REVOKED = "share_code_revoked"
    SHARE_CODE_REFRESH = "share_code_refresh"
    USER_CREATED = "user_created"
    USER_DELETED = "user_deleted"


class AuditLog(Base):
    """Audit log model for tracking all user actions."""
    __tablename__ = "audit_logs"
    
    entry_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    user_id = Column(UUID(as_uuid=True), nullable=True, index=True)  # Nullable for system actions
    action = Column(Enum(AuditAction), nullable=False, index=True)
    resource_id = Column(UUID(as_uuid=True), nullable=True)  # Document/user/etc ID
    ip_address = Column(String(45), nullable=True)  # IPv4 or IPv6
    success = Column(Boolean, nullable=False, default=True)
    details = Column(JSON, nullable=True)  # Additional details (query text, error messages, etc.)
    
    def __repr__(self):
        return f"<AuditLog(entry_id={self.entry_id}, action={self.action}, user_id={self.user_id}, timestamp={self.timestamp})>"
