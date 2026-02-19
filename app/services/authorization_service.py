"""Authorization service for permission checking and access control."""
from typing import List, Optional, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy import or_
import uuid
import logging

from app.models.user import User, UserRole
from app.models.document import Document
from app.models.share_code import ShareCode
from app.services.security_exceptions import (
    handle_unauthorized_document_access,
    handle_unauthorized_user_access,
    handle_unauthorized_admin_access
)

logger = logging.getLogger(__name__)


class AccessDeniedError(Exception):
    """Exception raised when access is denied."""
    pass


class AuthorizationService:
    """Service for handling authorization and access control."""
    
    def __init__(self, db: Session):
        """Initialize the authorization service.
        
        Args:
            db: Database session for queries
        """
        self.db = db
    
    def check_permissions(
        self,
        user_id: uuid.UUID,
        document_id: Optional[uuid.UUID] = None,
        share_code: Optional[str] = None
    ) -> Dict[str, Any]:
        """Check if a user has permission to access a document or resource.
        
        This function implements the core permission checking logic for the system.
        It handles:
        - Regular users can only access their own documents
        - Superusers can access all documents
        - Share codes grant temporary access to specific documents
        
        Args:
            user_id: UUID of the user requesting access
            document_id: Optional UUID of the document to check access for
            share_code: Optional share code for cross-user access
            
        Returns:
            Dictionary containing:
                - allowed: Boolean indicating if access is granted
                - accessible_documents: List of document IDs the user can access
                - reason: Optional string explaining denial reason
                
        Validates: Requirements 2.3, 3.1, 3.2
        """
        # Get user from database
        user = self.db.query(User).filter(User.user_id == user_id).first()
        
        if not user:
            return {
                'allowed': False,
                'accessible_documents': [],
                'reason': 'User not found'
            }
        
        # Superusers have access to everything
        if user.role == UserRole.SUPERUSER:
            if document_id:
                # Check if specific document exists
                doc = self.db.query(Document).filter(
                    Document.document_id == document_id
                ).first()
                
                if not doc:
                    return {
                        'allowed': False,
                        'accessible_documents': [],
                        'reason': 'Document not found'
                    }
                
                return {
                    'allowed': True,
                    'accessible_documents': [document_id],
                    'reason': 'Superuser access'
                }
            else:
                # Return all document IDs for superuser
                all_docs = self.db.query(Document.document_id).all()
                return {
                    'allowed': True,
                    'accessible_documents': [doc.document_id for doc in all_docs],
                    'reason': 'Superuser access'
                }
        
        # For regular users, start with their own documents
        accessible_docs = []
        
        if document_id:
            # Check if user owns the document
            doc = self.db.query(Document).filter(
                Document.document_id == document_id,
                Document.owner_id == user_id
            ).first()
            
            if doc:
                accessible_docs.append(document_id)
            
            # Check if share code provides access
            if share_code and not doc:
                share_code_entry = self.db.query(ShareCode).filter(
                    ShareCode.code == share_code,
                    ShareCode.document_id == document_id
                ).first()
                
                if share_code_entry:
                    # Validate share code hasn't expired
                    if datetime.utcnow() <= share_code_entry.expires_at:
                        accessible_docs.append(document_id)
                        
                        # Update usage tracking
                        share_code_entry.usage_count += 1
                        share_code_entry.last_used_by = user_id
                        share_code_entry.last_used_at = datetime.utcnow()
                        self.db.commit()
            
            # Determine if access is allowed
            allowed = document_id in accessible_docs
            
            return {
                'allowed': allowed,
                'accessible_documents': accessible_docs,
                'reason': None if allowed else 'Access denied without valid share code'
            }
        else:
            # Return all documents the user owns
            user_docs = self.db.query(Document.document_id).filter(
                Document.owner_id == user_id
            ).all()
            
            accessible_docs = [doc.document_id for doc in user_docs]
            
            # Add documents accessible via share codes if provided
            if share_code:
                share_code_entry = self.db.query(ShareCode).filter(
                    ShareCode.code == share_code,
                    ShareCode.expires_at >= datetime.utcnow()
                ).first()
                
                if share_code_entry:
                    accessible_docs.append(share_code_entry.document_id)
                    
                    # Update usage tracking
                    share_code_entry.usage_count += 1
                    share_code_entry.last_used_by = user_id
                    share_code_entry.last_used_at = datetime.utcnow()
                    self.db.commit()
            
            return {
                'allowed': True,
                'accessible_documents': accessible_docs,
                'reason': None
            }
    
    def get_accessible_documents(
        self,
        user_id: uuid.UUID,
        share_codes: Optional[List[str]] = None
    ) -> List[uuid.UUID]:
        """Get all document IDs accessible to a user.
        
        This includes:
        - Documents owned by the user
        - Documents accessible via valid share codes
        - All documents if user is a superuser
        
        Args:
            user_id: UUID of the user
            share_codes: Optional list of share codes to check
            
        Returns:
            List of document UUIDs the user can access
            
        Validates: Requirements 2.1, 2.2, 2.4, 2.5
        """
        # Get user from database
        user = self.db.query(User).filter(User.user_id == user_id).first()
        
        if not user:
            return []
        
        # Superusers can access all documents
        if user.role == UserRole.SUPERUSER:
            all_docs = self.db.query(Document.document_id).all()
            return [doc.document_id for doc in all_docs]
        
        # Regular users: start with their own documents
        accessible_doc_ids = set()
        
        # Add user's own documents
        user_docs = self.db.query(Document.document_id).filter(
            Document.owner_id == user_id
        ).all()
        accessible_doc_ids.update([doc.document_id for doc in user_docs])
        
        # Add documents accessible via share codes
        if share_codes:
            for code in share_codes:
                share_code_entry = self.db.query(ShareCode).filter(
                    ShareCode.code == code,
                    ShareCode.expires_at >= datetime.utcnow()
                ).first()
                
                if share_code_entry:
                    accessible_doc_ids.add(share_code_entry.document_id)
                    
                    # Update usage tracking
                    share_code_entry.usage_count += 1
                    share_code_entry.last_used_by = user_id
                    share_code_entry.last_used_at = datetime.utcnow()
            
            if share_codes:
                self.db.commit()
        
        return list(accessible_doc_ids)
    
    def verify_document_ownership(
        self,
        user_id: uuid.UUID,
        document_id: uuid.UUID,
        raise_on_failure: bool = False
    ) -> bool:
        """Verify that a user owns a specific document.
        
        Args:
            user_id: UUID of the user
            document_id: UUID of the document
            raise_on_failure: If True, raise exception on unauthorized access
            
        Returns:
            True if user owns the document, False otherwise
            
        Raises:
            UnauthorizedAccessError: If raise_on_failure=True and access denied
            
        Validates: Requirement 12.1, 13.6
        """
        doc = self.db.query(Document).filter(
            Document.document_id == document_id,
            Document.owner_id == user_id
        ).first()
        
        is_owner = doc is not None
        
        if not is_owner and raise_on_failure:
            # Log and raise without revealing document existence
            raise handle_unauthorized_document_access(
                user_id=str(user_id),
                document_id=str(document_id),
                action="access"
            )
        
        return is_owner
    
    def is_superuser(self, user_id: uuid.UUID) -> bool:
        """Check if a user has superuser role.
        
        Args:
            user_id: UUID of the user
            
        Returns:
            True if user is a superuser, False otherwise
            
        Validates: Requirements 3.1, 3.2
        """
        user = self.db.query(User).filter(User.user_id == user_id).first()
        
        if not user:
            return False
        
        return user.role == UserRole.SUPERUSER

    def verify_superuser_access(
        self,
        user_id: uuid.UUID,
        endpoint: str,
        raise_on_failure: bool = True
    ) -> bool:
        """Verify that a user has superuser access.
        
        Args:
            user_id: UUID of the user
            endpoint: Endpoint being accessed (for logging)
            raise_on_failure: If True, raise exception on unauthorized access
            
        Returns:
            True if user is superuser, False otherwise
            
        Raises:
            UnauthorizedAccessError: If raise_on_failure=True and not superuser
            
        Validates: Requirements 3.1, 3.2, 13.6
        """
        is_super = self.is_superuser(user_id)
        
        if not is_super and raise_on_failure:
            raise handle_unauthorized_admin_access(
                user_id=str(user_id),
                endpoint=endpoint
            )
        
        return is_super
    
    def verify_document_access(
        self,
        user_id: uuid.UUID,
        document_id: uuid.UUID,
        share_code: Optional[str] = None,
        raise_on_failure: bool = True
    ) -> bool:
        """Verify that a user can access a document.
        
        Checks ownership, share codes, and superuser status.
        
        Args:
            user_id: UUID of the user
            document_id: UUID of the document
            share_code: Optional share code for access
            raise_on_failure: If True, raise exception on unauthorized access
            
        Returns:
            True if user can access document, False otherwise
            
        Raises:
            UnauthorizedAccessError: If raise_on_failure=True and access denied
            
        Validates: Requirements 2.3, 13.6
        """
        result = self.check_permissions(
            user_id=user_id,
            document_id=document_id,
            share_code=share_code
        )
        
        has_access = result['allowed']
        
        if not has_access and raise_on_failure:
            raise handle_unauthorized_document_access(
                user_id=str(user_id),
                document_id=str(document_id),
                action="access"
            )
        
        return has_access
