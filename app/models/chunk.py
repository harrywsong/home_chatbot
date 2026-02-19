"""VectorChunk model for document text chunks with embeddings."""
from sqlalchemy import Column, Text, Integer, ForeignKey, JSON, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from pgvector.sqlalchemy import Vector
import uuid

from app.database import Base


class VectorChunk(Base):
    """VectorChunk model for document text chunks with embeddings."""
    __tablename__ = "vector_chunks"
    
    chunk_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    document_id = Column(UUID(as_uuid=True), ForeignKey("documents.document_id", ondelete="CASCADE"), nullable=False, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("users.user_id", ondelete="CASCADE"), nullable=False, index=True)
    content = Column(Text, nullable=False)
    embedding = Column(Vector(768), nullable=False)  # 768 dimensions for common embedding models
    position = Column(Integer, nullable=False)  # Chunk position in document
    page_number = Column(Integer, nullable=True)  # Page number if available
    previous_chunk_id = Column(UUID(as_uuid=True), nullable=True)  # For context continuity
    next_chunk_id = Column(UUID(as_uuid=True), nullable=True)  # For context continuity
    image_references = Column(JSON, nullable=True, default=list)  # Images in this chunk
    
    # Relationships
    document = relationship("Document", back_populates="vector_chunks")
    
    def __repr__(self):
        return f"<VectorChunk(chunk_id={self.chunk_id}, document_id={self.document_id}, position={self.position})>"


# Create indexes for efficient querying
Index('idx_vector_chunks_owner_id', VectorChunk.owner_id)
Index('idx_vector_chunks_document_id', VectorChunk.document_id)

# Vector similarity search index (HNSW for fast approximate nearest neighbor search)
# This is created in the migration using raw SQL:
# CREATE INDEX vector_chunks_embedding_idx ON vector_chunks USING hnsw (embedding vector_cosine_ops);
