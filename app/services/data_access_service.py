"""Data access service for per-user data isolation and query filtering."""
from typing import List, Optional
from sqlalchemy.orm import Session, Query
from sqlalchemy import and_, or_
import uuid
from datetime import datetime

from app.models.user import User, UserRole
from app.models.document import Document
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.models.share_code import ShareCode
from app.services.authorization_service import AuthorizationService


class DataAccessService:
    """Service for accessing data with per-user isolation."""
    
    def __init__(self, db: Session):
        """Initialize the data access service.
        
        Args:
            db: Database session for queries
        """
        self.db = db
        self.auth_service = AuthorizationService(db)
    
    def get_documents_for_user(
        self,
        user_id: uuid.UUID,
        share_codes: Optional[List[str]] = None
    ) -> List[Document]:
        """Get all documents accessible to a user with per-user isolation.
        
        This implements the core data isolation logic:
        - Regular users see only their own documents
        - Documents accessible via valid share codes are included
        - Superusers see all documents
        
        Args:
            user_id: UUID of the user
            share_codes: Optional list of share codes for additional access
            
        Returns:
            List of Document objects the user can access
            
        Validates: Requirements 2.1, 2.2, 2.4
        """
        # Get user to check role
        user = self.db.query(User).filter(User.user_id == user_id).first()
        
        if not user:
            return []
        
        # Superusers can access all documents
        if user.role == UserRole.SUPERUSER:
            return self.db.query(Document).all()
        
        # Regular users: build query with owner_id filter
        query = self.db.query(Document).filter(Document.owner_id == user_id)
        
        # Add documents accessible via share codes
        if share_codes:
            # Get valid share code entries
            valid_share_codes = self.db.query(ShareCode).filter(
                ShareCode.code.in_(share_codes),
                ShareCode.expires_at >= datetime.utcnow()
            ).all()
            
            if valid_share_codes:
                shared_doc_ids = [sc.document_id for sc in valid_share_codes]
                
                # Combine owned documents and shared documents
                query = self.db.query(Document).filter(
                    or_(
                        Document.owner_id == user_id,
                        Document.document_id.in_(shared_doc_ids)
                    )
                )
        
        return query.all()
    
    def get_document_by_id(
        self,
        user_id: uuid.UUID,
        document_id: uuid.UUID,
        share_code: Optional[str] = None
    ) -> Optional[Document]:
        """Get a specific document if user has access.
        
        Args:
            user_id: UUID of the user
            document_id: UUID of the document
            share_code: Optional share code for access
            
        Returns:
            Document object if accessible, None otherwise
            
        Validates: Requirements 2.2, 2.3
        """
        # Check permissions
        access_result = self.auth_service.check_permissions(
            user_id=user_id,
            document_id=document_id,
            share_code=share_code
        )
        
        if not access_result['allowed']:
            return None
        
        return self.db.query(Document).filter(
            Document.document_id == document_id
        ).first()
    
    def get_chunks_for_user(
        self,
        user_id: uuid.UUID,
        document_ids: Optional[List[uuid.UUID]] = None,
        share_codes: Optional[List[str]] = None
    ) -> List[VectorChunk]:
        """Get all chunks accessible to a user with owner_id filtering.
        
        This ensures vector database queries respect per-user isolation.
        
        Args:
            user_id: UUID of the user
            document_ids: Optional list of specific document IDs to filter by
            share_codes: Optional list of share codes for additional access
            
        Returns:
            List of VectorChunk objects the user can access
            
        Validates: Requirements 2.4, 2.5
        """
        # Get accessible document IDs
        accessible_doc_ids = self.auth_service.get_accessible_documents(
            user_id=user_id,
            share_codes=share_codes
        )
        
        if not accessible_doc_ids:
            return []
        
        # Build query with owner_id and document_id filters
        query = self.db.query(VectorChunk).filter(
            VectorChunk.owner_id == user_id
        )
        
        # If specific document IDs provided, filter by those
        if document_ids:
            # Only include documents the user can access
            allowed_doc_ids = [
                doc_id for doc_id in document_ids
                if doc_id in accessible_doc_ids
            ]
            
            if allowed_doc_ids:
                query = query.filter(VectorChunk.document_id.in_(allowed_doc_ids))
            else:
                return []
        else:
            # Filter by all accessible documents
            query = query.filter(VectorChunk.document_id.in_(accessible_doc_ids))
        
        return query.all()
    
    def filter_chunks_by_access(
        self,
        user_id: uuid.UUID,
        chunks: List[VectorChunk],
        share_codes: Optional[List[str]] = None
    ) -> List[VectorChunk]:
        """Filter a list of chunks to only include those the user can access.
        
        This is useful for filtering similarity search results from the vector database.
        
        Args:
            user_id: UUID of the user
            chunks: List of VectorChunk objects to filter
            share_codes: Optional list of share codes for additional access
            
        Returns:
            Filtered list of VectorChunk objects the user can access
            
        Validates: Requirements 2.2, 2.4
        """
        # Get accessible document IDs
        accessible_doc_ids = self.auth_service.get_accessible_documents(
            user_id=user_id,
            share_codes=share_codes
        )
        
        if not accessible_doc_ids:
            return []
        
        # Filter chunks by accessible documents
        filtered_chunks = [
            chunk for chunk in chunks
            if chunk.document_id in accessible_doc_ids
        ]
        
        return filtered_chunks
    
    def get_images_for_user(
        self,
        user_id: uuid.UUID,
        document_id: Optional[uuid.UUID] = None,
        share_codes: Optional[List[str]] = None
    ) -> List[Image]:
        """Get all images accessible to a user with owner_id filtering.
        
        Args:
            user_id: UUID of the user
            document_id: Optional specific document ID to filter by
            share_codes: Optional list of share codes for additional access
            
        Returns:
            List of Image objects the user can access
            
        Validates: Requirements 2.1, 2.2, 2.5
        """
        # Get accessible document IDs
        accessible_doc_ids = self.auth_service.get_accessible_documents(
            user_id=user_id,
            share_codes=share_codes
        )
        
        if not accessible_doc_ids:
            return []
        
        # Build query with owner_id filter
        query = self.db.query(Image).filter(Image.owner_id == user_id)
        
        # Filter by specific document if provided
        if document_id:
            if document_id in accessible_doc_ids:
                query = query.filter(Image.document_id == document_id)
            else:
                return []
        else:
            # Filter by all accessible documents
            query = query.filter(Image.document_id.in_(accessible_doc_ids))
        
        return query.all()
    
    def create_query_filter_for_user(
        self,
        user_id: uuid.UUID,
        model_class,
        share_codes: Optional[List[str]] = None
    ) -> Query:
        """Create a SQLAlchemy query with per-user isolation filters applied.
        
        This is a generic method that can be used to filter any model with owner_id.
        
        Args:
            user_id: UUID of the user
            model_class: SQLAlchemy model class to query (must have owner_id field)
            share_codes: Optional list of share codes for additional access
            
        Returns:
            SQLAlchemy Query object with filters applied
            
        Validates: Requirements 2.1, 2.2, 2.4, 2.5
        """
        # Check if user is superuser
        if self.auth_service.is_superuser(user_id):
            # Superusers can access all data
            return self.db.query(model_class)
        
        # Regular users: filter by owner_id
        query = self.db.query(model_class).filter(model_class.owner_id == user_id)
        
        # If model has document_id and share codes provided, expand access
        if hasattr(model_class, 'document_id') and share_codes:
            accessible_doc_ids = self.auth_service.get_accessible_documents(
                user_id=user_id,
                share_codes=share_codes
            )
            
            if accessible_doc_ids:
                query = self.db.query(model_class).filter(
                    or_(
                        model_class.owner_id == user_id,
                        model_class.document_id.in_(accessible_doc_ids)
                    )
                )
        
        return query
    
    def get_accessible_document_ids(
        self,
        user_id: uuid.UUID,
        share_codes: Optional[List[str]] = None
    ) -> List[uuid.UUID]:
        """Get list of document IDs accessible to a user.
        
        This is a convenience method that wraps the authorization service.
        
        Args:
            user_id: UUID of the user
            share_codes: Optional list of share codes for additional access
            
        Returns:
            List of document UUIDs the user can access
            
        Validates: Requirements 2.1, 2.2, 2.4
        """
        return self.auth_service.get_accessible_documents(
            user_id=user_id,
            share_codes=share_codes
        )
