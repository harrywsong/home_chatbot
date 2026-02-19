"""Vector chunk model for document text segments."""
from sqlalchemy import Column, String, Integer, ForeignKey, JSON, Text
from sqlalchemy.dialects.postgresql import UUID
from pgvector.sqlalchemy import Vector
import uuid

from app.database import Base


class VectorChunk(Base):
    """Vector chunk model for document text segments with embeddings."""
    __tablename__ = "vector_chunks"
    
    chunk_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.document_id"), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    embedding = Column(Vector(768), nullable=False)  # 768-dimensional vector for nomic-embed-text
    position = Column(Integer, nullable=False)  # Position in document
    page_number = Column(Integer, nullable=True)  # Page number if available
    previous_chunk_id = Column(UUID(as_uuid=True), nullable=True)  # Link to previous chunk
    next_chunk_id = Column(UUID(as_uuid=True), nullable=True)  # Link to next chunk
    image_references = Column(JSON, nullable=True)  # Array of image IDs referenced in this chunk
    
    def __repr__(self):
        return f"<VectorChunk(chunk_id={self.chunk_id}, document_id={self.document_id}, position={self.position})>"
