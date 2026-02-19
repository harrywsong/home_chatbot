"""Document deletion service for removing documents and associated data."""
from typing import Dict, Any
from sqlalchemy.orm import Session
import uuid

from app.models.document import Document
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.models.share_code import ShareCode
from app.models.user import UserRole
from app.services.authorization_service import AuthorizationService
from app.services.audit_service import AuditService


class DocumentDeletionError(Exception):
    """Exception raised when document deletion fails."""
    pass


class DocumentDeletionService:
    """Service for deleting documents and all associated data."""
    
    def __init__(self):
        """Initialize the document deletion service."""
        pass
    
    def deleteDocument(
        self,
        db: Session,
        user_id: uuid.UUID,
        document_id: uuid.UUID
    ) -> Dict[str, Any]:
        """Delete a document and all associated data.
        
        This function implements complete document deletion with cascade:
        - Verifies user owns document (or is superuser)
        - Deletes document record
        - Deletes all associated chunks from vector database
        - Deletes all associated images
        - Invalidates all share codes for document
        
        Args:
            db: Database session
            user_id: UUID of the user requesting deletion
            document_id: UUID of the document to delete
            
        Returns:
            Dictionary containing:
                - success: Boolean indicating if deletion succeeded
                - document_id: UUID of deleted document
                - chunks_deleted: Number of chunks deleted
                - images_deleted: Number of images deleted
                - share_codes_deleted: Number of share codes deleted
                - error: Optional error message
                
        Raises:
            DocumentDeletionError: If deletion fails
            
        Validates: Requirements 12.1, 12.2, 12.3, 12.4, 12.5
        """
        try:
            # Step 1: Get document from database
            document = db.query(Document).filter(
                Document.document_id == document_id
            ).first()
            
            if not document:
                raise DocumentDeletionError("Document not found")
            
            # Step 2: Verify ownership or superuser status
            auth_service = AuthorizationService(db)
            
            # Check if user is superuser
            is_superuser = auth_service.is_superuser(user_id)
            
            # Check if user owns the document
            is_owner = auth_service.verify_document_ownership(
                user_id=user_id,
                document_id=document_id
            )
            
            if not is_owner and not is_superuser:
                raise DocumentDeletionError(
                    "Permission denied: User does not own this document"
                )
            
            # Step 3: Count associated data before deletion
            chunks_count = db.query(VectorChunk).filter(
                VectorChunk.document_id == document_id
            ).count()
            
            images_count = db.query(Image).filter(
                Image.document_id == document_id
            ).count()
            
            share_codes_count = db.query(ShareCode).filter(
                ShareCode.document_id == document_id
            ).count()
            
            # Step 4: Delete all associated chunks from vector database
            db.query(VectorChunk).filter(
                VectorChunk.document_id == document_id
            ).delete(synchronize_session=False)
            
            # Step 5: Delete all associated images
            db.query(Image).filter(
                Image.document_id == document_id
            ).delete(synchronize_session=False)
            
            # Step 6: Invalidate all share codes for document
            db.query(ShareCode).filter(
                ShareCode.document_id == document_id
            ).delete(synchronize_session=False)
            
            # Step 7: Delete document record
            db.delete(document)
            
            # Step 8: Commit transaction
            db.commit()
            
            # Step 9: Log deletion in audit log
            audit_service = AuditService(db)
            audit_service.log_delete(
                user_id=str(user_id),
                document_id=str(document_id),
                file_name=document.file_name
            )
            
            return {
                'success': True,
                'document_id': str(document_id),
                'chunks_deleted': chunks_count,
                'images_deleted': images_count,
                'share_codes_deleted': share_codes_count,
                'error': None
            }
            
        except DocumentDeletionError:
            db.rollback()
            raise
        except Exception as e:
            db.rollback()
            raise DocumentDeletionError(f"Document deletion failed: {str(e)}")
