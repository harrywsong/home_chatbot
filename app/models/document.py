"""Document model for uploaded files."""
from sqlalchemy import Column, String, DateTime, Integer, Enum, ForeignKey, JSON, ARRAY
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from datetime import datetime
import uuid
import enum

from app.database import Base


class FileType(str, enum.Enum):
    """File type enumeration."""
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"
    TXT = "txt"
    IMAGE = "image"


class ProcessingStatus(str, enum.Enum):
    """Document processing status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class Document(Base):
    """Document model for uploaded files."""
    __tablename__ = "documents"
    
    document_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    file_name = Column(String(255), nullable=False)
    file_type = Column(Enum(FileType), nullable=False)
    upload_date = Column(DateTime, nullable=False, default=datetime.utcnow)
    size = Column(Integer, nullable=False)  # File size in bytes
    status = Column(Enum(ProcessingStatus), nullable=False, default=ProcessingStatus.PENDING)
    doc_metadata = Column(JSON, nullable=True, default=dict)  # Flexible metadata storage
    chunks = Column(ARRAY(UUID(as_uuid=True)), nullable=True)  # Array of chunk IDs
    images = Column(ARRAY(UUID(as_uuid=True)), nullable=True)  # Array of image IDs
    error_message = Column(String(1000), nullable=True)  # Error message if processing failed
    
    # Relationships
    vector_chunks = relationship("VectorChunk", back_populates="document", cascade="all, delete-orphan")
    image_records = relationship("Image", back_populates="document", cascade="all, delete-orphan")
    share_codes = relationship("ShareCode", back_populates="document", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Document(document_id={self.document_id}, file_name={self.file_name}, status={self.status})>"
