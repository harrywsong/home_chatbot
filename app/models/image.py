"""Image model for extracted and analyzed images."""
from sqlalchemy import Column, String, ForeignKey, JSON, LargeBinary, Text
from sqlalchemy.dialects.postgresql import UUID
import uuid
import enum

from app.database import Base


class ImageType(str, enum.Enum):
    """Image type classification."""
    RECEIPT = "receipt"
    CERTIFICATE = "certificate"
    EMBEDDED = "embedded"
    STANDALONE = "standalone"


class Image(Base):
    """Image model for extracted and analyzed images."""
    __tablename__ = "images"
    
    image_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.document_id"), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False, index=True)
    image_data = Column(LargeBinary, nullable=False)  # Raw image bytes
    format = Column(String(10), nullable=False)  # png, jpg, etc.
    description = Column(Text, nullable=True)  # Natural language description from vision model
    ocr_text = Column(Text, nullable=True)  # Extracted text from OCR
    image_type = Column(String(20), nullable=True)  # receipt, certificate, embedded, standalone
    structured_data = Column(JSON, nullable=True)  # Structured data (receipt/certificate details)
    confidence = Column(String(10), nullable=True)  # Confidence score from analysis
    
    def __repr__(self):
        return f"<Image(image_id={self.image_id}, document_id={self.document_id}, image_type={self.image_type})>"
