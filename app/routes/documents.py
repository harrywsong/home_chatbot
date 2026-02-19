"""Document routes for upload and retrieval."""
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from datetime import datetime
import uuid

from app.database import get_db
from app.routes.auth import get_current_user
from app.services.document_processing_service import (
    DocumentProcessingService,
    DocumentProcessingError
)
from app.services.authorization_service import AuthorizationService
from app.models.document import Document, ProcessingStatus, FileType
from app.models.user import UserRole


# Create router
router = APIRouter()


# Response models
class DocumentUploadResponse(BaseModel):
    """Document upload response model."""
    success: bool
    document_id: str
    status: str
    message: str
    chunks_count: int = 0
    images_count: int = 0
    error: Optional[str] = None


class DocumentMetadata(BaseModel):
    """Document metadata model."""
    document_id: str
    file_name: str
    file_type: str
    upload_date: str
    size: int
    status: str
    chunks_count: int
    images_count: int
    owner_id: str
    error_message: Optional[str] = None


class DocumentListResponse(BaseModel):
    """Document list response model."""
    success: bool
    documents: List[DocumentMetadata]
    total_count: int


class DocumentDetailResponse(BaseModel):
    """Document detail response model."""
    success: bool
    document: DocumentMetadata


@router.post("/upload", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Upload and process a document.
    
    This endpoint accepts multipart file uploads, validates the file,
    and processes it asynchronously through the document processing service.
    
    Args:
        file: Uploaded file (PDF, DOCX, XLSX, TXT, or image)
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        DocumentUploadResponse with document ID and processing status
        
    Raises:
        HTTPException: 400 for validation errors, 500 for processing errors
        
    Validates: Requirements 2.1, 14.1, 14.2, 14.3, 14.4, 14.5
    """
    try:
        # Extract user ID
        user_id = uuid.UUID(current_user['user_id'])
        
        # Read file data
        file_data = await file.read()
        
        if not file_data:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Empty file uploaded"
            )
        
        # Initialize document processing service
        doc_service = DocumentProcessingService()
        
        # Process document (this validates file size and type)
        result = doc_service.processDocument(
            db=db,
            user_id=user_id,
            file_name=file.filename,
            file_data=file_data
        )
        
        # Check if processing failed
        if result['status'] == ProcessingStatus.FAILED.value:
            return DocumentUploadResponse(
                success=False,
                document_id=result['document_id'] or '',
                status=result['status'],
                message="Document processing failed",
                chunks_count=0,
                images_count=0,
                error=result['error']
            )
        
        # Processing succeeded
        return DocumentUploadResponse(
            success=True,
            document_id=result['document_id'],
            status=result['status'],
            message="Document uploaded and processed successfully",
            chunks_count=len(result['chunks']),
            images_count=len(result['images'])
        )
        
    except DocumentProcessingError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document upload failed: {str(e)}"
        )


@router.get("", response_model=DocumentListResponse, status_code=status.HTTP_200_OK)
async def get_documents(
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get list of user's documents with metadata.
    
    For regular users, returns only their own documents.
    For superusers, returns all documents in the system.
    
    Args:
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        DocumentListResponse with list of documents
        
    Validates: Requirements 2.2, 3.1, 17.6
    """
    try:
        user_id = uuid.UUID(current_user['user_id'])
        user_role = current_user['role']
        
        # Query documents based on user role
        if user_role == UserRole.SUPERUSER.value:
            # Superusers see all documents
            documents = db.query(Document).all()
        else:
            # Regular users see only their own documents
            documents = db.query(Document).filter(
                Document.owner_id == user_id
            ).all()
        
        # Convert to response format
        document_list = []
        for doc in documents:
            document_list.append(DocumentMetadata(
                document_id=str(doc.document_id),
                file_name=doc.file_name,
                file_type=doc.file_type.value,
                upload_date=doc.upload_date.isoformat(),
                size=doc.size,
                status=doc.status.value,
                chunks_count=len(doc.chunks) if doc.chunks else 0,
                images_count=len(doc.images) if doc.images else 0,
                owner_id=str(doc.owner_id),
                error_message=doc.error_message
            ))
        
        return DocumentListResponse(
            success=True,
            documents=document_list,
            total_count=len(document_list)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve documents: {str(e)}"
        )


@router.get("/{document_id}", response_model=DocumentDetailResponse, status_code=status.HTTP_200_OK)
async def get_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get document details and metadata.
    
    Verifies user has access to the document before returning details.
    
    Args:
        document_id: UUID of the document
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        DocumentDetailResponse with document details
        
    Raises:
        HTTPException: 404 if document not found, 403 if access denied
        
    Validates: Requirements 2.3, 17.6
    """
    try:
        user_id = uuid.UUID(current_user['user_id'])
        doc_id = uuid.UUID(document_id)
        
        # Get document from database
        document = db.query(Document).filter(
            Document.document_id == doc_id
        ).first()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Check access permissions
        auth_service = AuthorizationService(db)
        access_result = auth_service.check_permissions(
            user_id=user_id,
            document_id=doc_id
        )
        
        if not access_result['allowed']:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied to this document"
            )
        
        # Return document details
        document_metadata = DocumentMetadata(
            document_id=str(document.document_id),
            file_name=document.file_name,
            file_type=document.file_type.value,
            upload_date=document.upload_date.isoformat(),
            size=document.size,
            status=document.status.value,
            chunks_count=len(document.chunks) if document.chunks else 0,
            images_count=len(document.images) if document.images else 0,
            owner_id=str(document.owner_id),
            error_message=document.error_message
        )
        
        return DocumentDetailResponse(
            success=True,
            document=document_metadata
        )
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document ID format: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve document: {str(e)}"
        )


class DocumentDeletionResponse(BaseModel):
    """Document deletion response model."""
    success: bool
    message: str
    document_id: str
    chunks_deleted: int
    images_deleted: int
    share_codes_deleted: int


@router.delete("/{document_id}", response_model=DocumentDeletionResponse, status_code=status.HTTP_200_OK)
async def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Delete a document and all associated data.

    Verifies user owns the document (or is superuser) before deletion.
    Deletes document record, all chunks, images, and share codes.

    Args:
        document_id: UUID of the document to delete
        db: Database session
        current_user: Current authenticated user

    Returns:
        DocumentDeletionResponse with deletion details

    Raises:
        HTTPException: 404 if document not found, 403 if access denied

    Validates: Requirements 12.1, 12.7
    """
    try:
        from app.services.document_deletion_service import (
            DocumentDeletionService,
            DocumentDeletionError
        )

        user_id = uuid.UUID(current_user['user_id'])
        doc_id = uuid.UUID(document_id)

        # Initialize deletion service
        deletion_service = DocumentDeletionService()

        # Delete document
        result = deletion_service.deleteDocument(
            db=db,
            user_id=user_id,
            document_id=doc_id
        )

        return DocumentDeletionResponse(
            success=True,
            message="Document deleted successfully",
            document_id=result['document_id'],
            chunks_deleted=result['chunks_deleted'],
            images_deleted=result['images_deleted'],
            share_codes_deleted=result['share_codes_deleted']
        )

    except DocumentDeletionError as e:
        error_msg = str(e)
        if "not found" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        elif "permission denied" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=error_msg
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=error_msg
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document ID format: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {str(e)}"
        )



class DocumentDeletionResponse(BaseModel):
    """Document deletion response model."""
    success: bool
    message: str
    document_id: str
    chunks_deleted: int
    images_deleted: int
    share_codes_deleted: int


@router.delete("/{document_id}", response_model=DocumentDeletionResponse, status_code=status.HTTP_200_OK)
async def delete_document(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Delete a document and all associated data.
    
    Verifies user owns the document (or is superuser) before deletion.
    Deletes document record, all chunks, images, and share codes.
    
    Args:
        document_id: UUID of the document to delete
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        DocumentDeletionResponse with deletion details
        
    Raises:
        HTTPException: 404 if document not found, 403 if access denied
        
    Validates: Requirements 12.1, 12.7
    """
    try:
        from app.services.document_deletion_service import (
            DocumentDeletionService,
            DocumentDeletionError
        )
        
        user_id = uuid.UUID(current_user['user_id'])
        doc_id = uuid.UUID(document_id)
        
        # Initialize deletion service
        deletion_service = DocumentDeletionService()
        
        # Delete document
        result = deletion_service.deleteDocument(
            db=db,
            user_id=user_id,
            document_id=doc_id
        )
        
        return DocumentDeletionResponse(
            success=True,
            message="Document deleted successfully",
            document_id=result['document_id'],
            chunks_deleted=result['chunks_deleted'],
            images_deleted=result['images_deleted'],
            share_codes_deleted=result['share_codes_deleted']
        )
        
    except DocumentDeletionError as e:
        error_msg = str(e)
        if "not found" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=error_msg
            )
        elif "permission denied" in error_msg.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=error_msg
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=error_msg
            )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid document ID format: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete document: {str(e)}"
        )
