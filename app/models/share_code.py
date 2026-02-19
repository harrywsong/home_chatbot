"""Share code model for time-limited document sharing."""
from sqlalchemy import Column, String, DateTime, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from datetime import datetime
import uuid

from app.database import Base


class ShareCode(Base):
    """Share code model for time-limited document sharing."""
    __tablename__ = "share_codes"
    
    code = Column(String(12), primary_key=True, unique=True, index=True)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.document_id"), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False, index=True)
    usage_count = Column(Integer, nullable=False, default=0)
    last_used_by = Column(UUID(as_uuid=True), nullable=True)
    last_used_at = Column(DateTime, nullable=True)
    
    def __repr__(self):
        return f"<ShareCode(code={self.code}, document_id={self.document_id}, expires_at={self.expires_at})>"
