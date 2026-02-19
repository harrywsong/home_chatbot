"""Share code routes for document sharing."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import List, Dict, Any
from sqlalchemy.orm import Session
from datetime import datetime
import uuid

from app.database import get_db
from app.routes.auth import get_current_user
from app.services.share_code_service import ShareCodeService, ShareCodeError
from app.models.share_code import ShareCode
from app.models.document import Document


# Create router
router = APIRouter()


# Request/Response models
class CreateShareCodeRequest(BaseModel):
    """Request model for creating a share code."""
    document_id: str = Field(..., description="UUID of the document to share")


class ShareCodeResponse(BaseModel):
    """Response model for share code creation."""
    success: bool
    code: str
    document_id: str
    expires_at: str
    message: str = "Share code created successfully"


class ShareCodeInfo(BaseModel):
    """Information about a share code."""
    code: str
    document_id: str
    document_name: str
    created_at: str
    expires_at: str
    usage_count: int


class ShareCodeListResponse(BaseModel):
    """Response model for listing share codes."""
    success: bool
    share_codes: List[ShareCodeInfo]
    total_count: int


class DeleteShareCodeResponse(BaseModel):
    """Response model for share code deletion."""
    success: bool
    message: str = "Share code revoked successfully"


@router.post("", response_model=ShareCodeResponse, status_code=status.HTTP_201_CREATED)
async def create_share_code(
    request: CreateShareCodeRequest,
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Create a share code for a document.
    
    This endpoint generates a time-limited share code that allows
    temporary access to a specific document.
    
    Args:
        request: Request containing document_id
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        ShareCodeResponse with the generated code and expiration time
        
    Raises:
        HTTPException: 400 for validation errors, 403 if user doesn't own document,
                      404 if document not found
        
    Validates: Requirements 8.1, 8.2, 8.3
    """
    try:
        user_id = current_user['user_id']
        
        # Validate document_id format
        try:
            doc_id = uuid.UUID(request.document_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid document ID format"
            )
        
        # Create share code service
        share_service = ShareCodeService(db)
        
        # Generate share code
        result = share_service.generate_share_code(
            user_id=user_id,
            document_id=str(doc_id)
        )
        
        return ShareCodeResponse(
            success=True,
            code=result['code'],
            document_id=result['document_id'],
            expires_at=result['expires_at'].isoformat()
        )
    
    except HTTPException:
        # Re-raise HTTPExceptions without modification
        raise
    except ShareCodeError as e:
        error_msg = str(e)
        
        # Determine appropriate status code based on error message
        if "not found" in error_msg.lower():
            status_code = status.HTTP_404_NOT_FOUND
        elif "permission denied" in error_msg.lower():
            status_code = status.HTTP_403_FORBIDDEN
        else:
            status_code = status.HTTP_400_BAD_REQUEST
        
        raise HTTPException(
            status_code=status_code,
            detail=error_msg
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create share code: {str(e)}"
        )


@router.get("", response_model=ShareCodeListResponse, status_code=status.HTTP_200_OK)
async def get_share_codes(
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Get list of user's active share codes.
    
    Returns all active (non-expired) share codes created by the current user,
    including document names and expiration times.
    
    Args:
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        ShareCodeListResponse with list of active share codes
        
    Validates: Requirement 8.1
    """
    try:
        user_id = uuid.UUID(current_user['user_id'])
        current_time = datetime.utcnow()
        
        # Query active share codes for the user
        share_codes = db.query(ShareCode).filter(
            ShareCode.owner_id == user_id,
            ShareCode.expires_at > current_time
        ).all()
        
        # Build response with document names
        share_code_list = []
        for share_code in share_codes:
            # Get document name
            document = db.query(Document).filter(
                Document.document_id == share_code.document_id
            ).first()
            
            document_name = document.file_name if document else "Unknown"
            
            share_code_list.append(ShareCodeInfo(
                code=share_code.code,
                document_id=str(share_code.document_id),
                document_name=document_name,
                created_at=share_code.created_at.isoformat(),
                expires_at=share_code.expires_at.isoformat(),
                usage_count=share_code.usage_count
            ))
        
        return ShareCodeListResponse(
            success=True,
            share_codes=share_code_list,
            total_count=len(share_code_list)
        )
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve share codes: {str(e)}"
        )


@router.delete("/{code}", response_model=DeleteShareCodeResponse, status_code=status.HTTP_200_OK)
async def delete_share_code(
    code: str,
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Revoke a share code.
    
    Deletes the specified share code, preventing further access to the document.
    Only the owner of the document can revoke its share codes.
    
    Args:
        code: The share code to revoke
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        DeleteShareCodeResponse confirming revocation
        
    Raises:
        HTTPException: 403 if user doesn't own the document,
                      404 if share code not found
        
    Validates: Requirement 8.6
    """
    try:
        user_id = current_user['user_id']
        
        # Create share code service
        share_service = ShareCodeService(db)
        
        # Revoke share code
        success = share_service.revoke_share_code(
            user_id=user_id,
            code=code
        )
        
        if success:
            return DeleteShareCodeResponse(
                success=True,
                message=f"Share code {code} revoked successfully"
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to revoke share code"
            )
    
    except HTTPException:
        # Re-raise HTTPExceptions without modification
        raise
    except ShareCodeError as e:
        error_msg = str(e)
        
        # Determine appropriate status code based on error message
        if "not found" in error_msg.lower():
            status_code = status.HTTP_404_NOT_FOUND
        elif "permission denied" in error_msg.lower():
            status_code = status.HTTP_403_FORBIDDEN
        else:
            status_code = status.HTTP_400_BAD_REQUEST
        
        raise HTTPException(
            status_code=status_code,
            detail=error_msg
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to revoke share code: {str(e)}"
        )
