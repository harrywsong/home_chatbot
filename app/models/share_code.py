"""ShareCode model for time-limited document sharing."""
from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid

from app.database import Base


class ShareCode(Base):
    """ShareCode model for time-limited document sharing."""
    __tablename__ = "share_codes"
    
    code = Column(String(12), primary_key=True)  # 12-character alphanumeric code
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    expires_at = Column(DateTime, nullable=False, index=True)  # Indexed for efficient cleanup
    usage_count = Column(Integer, nullable=False, default=0)
    last_used_by = Column(UUID(as_uuid=True), nullable=True)
    last_used_at = Column(DateTime, nullable=True)
    
    # Relationships
    document = relationship("Document", back_populates="share_codes")
    
    def __repr__(self):
        return f"<ShareCode(code={self.code}, document_id={self.document_id}, expires_at={self.expires_at})>"


# Create index on expires_at for efficient cleanup of expired codes
Index('idx_share_codes_expires_at', ShareCode.expires_at)
