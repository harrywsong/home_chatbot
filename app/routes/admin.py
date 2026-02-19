"""Admin routes for superuser system management and monitoring."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.admin_service import AdminService, AdminServiceError, PermissionDeniedError
from app.routes.auth import require_superuser
from app.models.user import UserRole
from app.models.audit_log import AuditAction


# Create router
router = APIRouter()


# Request/Response models

class UserResponse(BaseModel):
    """User information response model."""
    user_id: str
    username: str
    role: str
    created_at: Optional[str] = None
    last_login: Optional[str] = None
    document_count: int


class CreateUserRequest(BaseModel):
    """Create user request model."""
    username: str = Field(..., min_length=3, max_length=50, description="Username (3-50 chars, alphanumeric + underscore)")
    password: str = Field(..., min_length=1, description="Password")
    role: str = Field(default="regular_user", description="User role: regular_user or superuser")


class CreateUserResponse(BaseModel):
    """Create user response model."""
    user_id: str
    username: str
    role: str
    created_at: str


class DeleteUserResponse(BaseModel):
    """Delete user response model."""
    user_id: str
    username: str
    documents_deleted: int
    chunks_deleted: int
    images_deleted: int
    share_codes_deleted: int


class DocumentResponse(BaseModel):
    """Document information response model."""
    document_id: str
    owner_id: str
    owner_username: str
    file_name: str
    file_type: str
    upload_date: str
    size: int
    status: str
    chunk_count: int


class AuditLogResponse(BaseModel):
    """Audit log entry response model."""
    entry_id: str
    timestamp: str
    user_id: Optional[str] = None
    username: Optional[str] = None
    action: str
    resource_id: Optional[str] = None
    ip_address: Optional[str] = None
    success: bool
    details: Optional[Dict[str, Any]] = None


class SystemStatsResponse(BaseModel):
    """System statistics response model."""
    total_users: int
    total_documents: int
    total_queries: int
    storage_used_bytes: int
    active_share_codes: int
    timestamp: str


class QueryLogResponse(BaseModel):
    """Query log response model."""
    timestamp: str
    question: str
    answer: str
    documents_accessed: List[str]


class DocumentUploadResponse(BaseModel):
    """Document upload response model."""
    document_id: str
    file_name: str
    file_type: str
    upload_date: str
    size: int
    status: str


class ShareCodeResponse(BaseModel):
    """Share code response model."""
    code: str
    document_id: str
    document_name: str
    created_at: str
    expires_at: str
    usage_count: int


class UserActivityResponse(BaseModel):
    """User activity response model."""
    user_id: str
    username: str
    recent_queries: List[QueryLogResponse]
    recent_uploads: List[DocumentUploadResponse]
    active_share_codes: List[ShareCodeResponse]


# Endpoints

@router.get("/users", response_model=List[UserResponse], status_code=status.HTTP_200_OK)
async def get_all_users(
    current_user: Dict[str, Any] = Depends(require_superuser),
    db: Session = Depends(get_db)
):
    """Get all users with metadata.
    
    Requires superuser role.
    
    Args:
        current_user: Current authenticated superuser
        db: Database session
        
    Returns:
        List of all users with document counts and last login times
        
    Raises:
        HTTPException: 403 if not superuser, 500 on error
        
    Validates: Requirements 3.2, 19.6
    """
    try:
        admin_service = AdminService(db)
        users = admin_service.get_all_users(current_user['user_id'])
        return users
        
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve users: {str(e)}"
        )


@router.post("/users", response_model=CreateUserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(
    request: CreateUserRequest,
    current_user: Dict[str, Any] = Depends(require_superuser),
    db: Session = Depends(get_db)
):
    """Create a new user with validation.
    
    Requires superuser role.
    
    Args:
        request: User creation request with username, password, and role
        current_user: Current authenticated superuser
        db: Database session
        
    Returns:
        Created user information
        
    Raises:
        HTTPException: 400 if validation fails, 403 if not superuser, 500 on error
        
    Validates: Requirements 19.1, 19.2, 19.3, 19.4, 19.5
    """
    try:
        # Convert role string to UserRole enum
        try:
            user_role = UserRole(request.role)
        except ValueError:
            raise AdminServiceError(f"Invalid role: {request.role}. Must be 'regular_user' or 'superuser'")
        
        admin_service = AdminService(db)
        user = admin_service.create_user(
            requesting_user_id=current_user['user_id'],
            username=request.username,
            password=request.password,
            role=user_role
        )
        return user
        
    except AdminServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create user: {str(e)}"
        )


@router.delete("/users/{user_id}", response_model=DeleteUserResponse, status_code=status.HTTP_200_OK)
async def delete_user(
    user_id: str,
    current_user: Dict[str, Any] = Depends(require_superuser),
    db: Session = Depends(get_db)
):
    """Delete user and all associated data.
    
    Requires superuser role.
    
    Deletes:
    - User record
    - All documents owned by the user
    - All chunks associated with those documents
    - All images associated with those documents
    - All share codes for those documents
    
    Args:
        user_id: UUID of the user to delete
        current_user: Current authenticated superuser
        db: Database session
        
    Returns:
        Deletion statistics
        
    Raises:
        HTTPException: 400 if user not found, 403 if not superuser, 500 on error
        
    Validates: Requirement 12.6
    """
    try:
        admin_service = AdminService(db)
        result = admin_service.delete_user(
            requesting_user_id=current_user['user_id'],
            user_id_to_delete=user_id
        )
        return result
        
    except AdminServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete user: {str(e)}"
        )


@router.get("/documents", response_model=List[DocumentResponse], status_code=status.HTTP_200_OK)
async def get_all_documents(
    current_user: Dict[str, Any] = Depends(require_superuser),
    db: Session = Depends(get_db)
):
    """Get all documents across all users.
    
    Requires superuser role.
    
    Args:
        current_user: Current authenticated superuser
        db: Database session
        
    Returns:
        List of all documents with owner information
        
    Raises:
        HTTPException: 403 if not superuser, 500 on error
        
    Validates: Requirement 3.1
    """
    try:
        admin_service = AdminService(db)
        documents = admin_service.get_all_documents(current_user['user_id'])
        return documents
        
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve documents: {str(e)}"
        )


@router.get("/audit-logs", response_model=List[AuditLogResponse], status_code=status.HTTP_200_OK)
async def get_audit_logs(
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    action: Optional[str] = Query(None, description="Filter by action type"),
    start_date: Optional[str] = Query(None, description="Filter by start date (ISO format)"),
    end_date: Optional[str] = Query(None, description="Filter by end date (ISO format)"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum number of logs to return"),
    current_user: Dict[str, Any] = Depends(require_superuser),
    db: Session = Depends(get_db)
):
    """Get audit logs with filtering.
    
    Requires superuser role.
    
    Args:
        user_id: Optional filter by user ID
        action: Optional filter by action type
        start_date: Optional filter by start date (ISO format)
        end_date: Optional filter by end date (ISO format)
        limit: Maximum number of logs to return (1-1000, default: 100)
        current_user: Current authenticated superuser
        db: Database session
        
    Returns:
        List of audit log entries
        
    Raises:
        HTTPException: 400 if invalid parameters, 403 if not superuser, 500 on error
        
    Validates: Requirement 3.3
    """
    try:
        # Parse action if provided
        action_enum = None
        if action:
            try:
                action_enum = AuditAction(action)
            except ValueError:
                raise AdminServiceError(f"Invalid action: {action}")
        
        # Parse dates if provided
        start_datetime = None
        if start_date:
            try:
                start_datetime = datetime.fromisoformat(start_date)
            except ValueError:
                raise AdminServiceError(f"Invalid start_date format: {start_date}. Use ISO format.")
        
        end_datetime = None
        if end_date:
            try:
                end_datetime = datetime.fromisoformat(end_date)
            except ValueError:
                raise AdminServiceError(f"Invalid end_date format: {end_date}. Use ISO format.")
        
        admin_service = AdminService(db)
        logs = admin_service.get_audit_logs(
            requesting_user_id=current_user['user_id'],
            user_id=user_id,
            action=action_enum,
            start_date=start_datetime,
            end_date=end_datetime,
            limit=limit
        )
        return logs
        
    except AdminServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve audit logs: {str(e)}"
        )


@router.get("/stats", response_model=SystemStatsResponse, status_code=status.HTTP_200_OK)
async def get_system_stats(
    current_user: Dict[str, Any] = Depends(require_superuser),
    db: Session = Depends(get_db)
):
    """Get system statistics.
    
    Requires superuser role.
    
    Returns:
    - Total users
    - Total documents
    - Total queries processed
    - Total storage used (bytes)
    - Active share codes
    
    Args:
        current_user: Current authenticated superuser
        db: Database session
        
    Returns:
        System statistics
        
    Raises:
        HTTPException: 403 if not superuser, 500 on error
        
    Validates: Requirements 3.4, 20.1, 20.2, 20.3, 20.4, 20.5, 20.6
    """
    try:
        admin_service = AdminService(db)
        stats = admin_service.get_system_stats(current_user['user_id'])
        return stats
        
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve system stats: {str(e)}"
        )


@router.get("/users/{user_id}/activity", response_model=UserActivityResponse, status_code=status.HTTP_200_OK)
async def get_user_activity(
    user_id: str,
    limit: int = Query(50, ge=1, le=500, description="Maximum number of recent items to return"),
    current_user: Dict[str, Any] = Depends(require_superuser),
    db: Session = Depends(get_db)
):
    """Get user activity details.
    
    Requires superuser role.
    
    Returns:
    - Recent queries
    - Recent uploads
    - Active share codes
    
    Args:
        user_id: UUID of the user to view activity for
        limit: Maximum number of recent items to return (1-500, default: 50)
        current_user: Current authenticated superuser
        db: Database session
        
    Returns:
        User activity details
        
    Raises:
        HTTPException: 400 if user not found, 403 if not superuser, 500 on error
        
    Validates: Requirement 3.5
    """
    try:
        admin_service = AdminService(db)
        activity = admin_service.view_user_activity(
            requesting_user_id=current_user['user_id'],
            target_user_id=user_id,
            limit=limit
        )
        return activity
        
    except AdminServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except PermissionDeniedError as e:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve user activity: {str(e)}"
        )
