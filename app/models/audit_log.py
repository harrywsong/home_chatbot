"""AuditLog model for comprehensive system activity logging."""
from sqlalchemy import Column, String, DateTime, Boolean, ForeignKey, JSON, Index, Enum
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
import uuid
import enum

from app.database import Base


class AuditAction(str, enum.Enum):
    """Audit action enumeration."""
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
    """AuditLog model for comprehensive system activity logging."""
    __tablename__ = "audit_logs"
    
    entry_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow, index=True)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(Enum(AuditAction), nullable=False, index=True)
    resource_id = Column(UUID(as_uuid=True), nullable=True)  # Document/user/etc ID
    ip_address = Column(String(45), nullable=True)  # IPv4 or IPv6
    success = Column(Boolean, nullable=False, default=True)
    details = Column(JSON, nullable=True, default=dict)  # Additional context
    
    def __repr__(self):
        return f"<AuditLog(entry_id={self.entry_id}, action={self.action}, timestamp={self.timestamp})>"


# Create composite indexes for efficient querying
Index('idx_audit_logs_user_id', AuditLog.user_id)
Index('idx_audit_logs_action', AuditLog.action)
Index('idx_audit_logs_timestamp', AuditLog.timestamp)
Index('idx_audit_logs_user_action', AuditLog.user_id, AuditLog.action)
Index('idx_audit_logs_timestamp_action', AuditLog.timestamp, AuditLog.action)
