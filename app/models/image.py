"""Image model for document images with analysis data."""
from sqlalchemy import Column, String, LargeBinary, ForeignKey, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
import uuid

from app.database import Base


class Image(Base):
    """Image model for document images with analysis data."""
    __tablename__ = "images"
    
    image_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    image_data = Column(LargeBinary, nullable=False)  # Raw image bytes
    format = Column(String(10), nullable=False)  # png, jpg, jpeg, gif, bmp
    description = Column(Text, nullable=True)  # Natural language description from vision model
    ocr_text = Column(Text, nullable=True)  # Extracted text from OCR
    image_type = Column(String(20), nullable=True)  # receipt, certificate, embedded, standalone
    structured_data = Column(JSON, nullable=True)  # Receipt or certificate data
    confidence = Column(String(10), nullable=True)  # Confidence score for analysis
    
    # Relationships
    document = relationship("Document", back_populates="image_records")
    
    def __repr__(self):
        return f"<Image(image_id={self.image_id}, document_id={self.document_id}, format={self.format})>"
