"""Security-focused exception handlers."""
from fastapi import HTTPException, status
import logging

logger = logging.getLogger(__name__)


class UnauthorizedAccessError(HTTPException):
    """
    Exception for unauthorized access attempts.
    
    Returns 403 Forbidden without revealing resource existence.
    """
    
    def __init__(
        self,
        user_id: str,
        resource_type: str,
        resource_id: str,
        detail: str = "Access denied"
    ):
        """
        Initialize unauthorized access error.
        
        Args:
            user_id: ID of user attempting access
            resource_type: Type of resource (document, user, etc.)
            resource_id: ID of resource being accessed
            detail: Generic error message (should not reveal resource existence)
        """
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail
        )
        
        # Log the attempt for security monitoring
        logger.warning(
            f"Unauthorized access attempt by user {user_id}",
            extra={
                "user_id": user_id,
                "resource_type": resource_type,
                "resource_id": resource_id,
                "status": "denied"
            }
        )


def handle_unauthorized_document_access(
    user_id: str,
    document_id: str,
    action: str = "access"
) -> UnauthorizedAccessError:
    """
    Handle unauthorized document access without revealing document existence.
    
    Args:
        user_id: ID of user attempting access
        document_id: ID of document being accessed
        action: Action being attempted (access, delete, etc.)
        
    Returns:
        UnauthorizedAccessError with generic message
    """
    logger.warning(
        f"User {user_id} attempted to {action} document {document_id} without permission",
        extra={
            "user_id": user_id,
            "document_id": document_id,
            "action": action,
            "security_event": "unauthorized_document_access"
        }
    )
    
    # Generic message that doesn't reveal if document exists
    return UnauthorizedAccessError(
        user_id=user_id,
        resource_type="document",
        resource_id=document_id,
        detail="Access denied"
    )


def handle_unauthorized_user_access(
    user_id: str,
    target_user_id: str,
    action: str = "access"
) -> UnauthorizedAccessError:
    """
    Handle unauthorized user data access.
    
    Args:
        user_id: ID of user attempting access
        target_user_id: ID of user being accessed
        action: Action being attempted
        
    Returns:
        UnauthorizedAccessError with generic message
    """
    logger.warning(
        f"User {user_id} attempted to {action} user {target_user_id} without permission",
        extra={
            "user_id": user_id,
            "target_user_id": target_user_id,
            "action": action,
            "security_event": "unauthorized_user_access"
        }
    )
    
    return UnauthorizedAccessError(
        user_id=user_id,
        resource_type="user",
        resource_id=target_user_id,
        detail="Access denied"
    )


def handle_unauthorized_admin_access(
    user_id: str,
    endpoint: str
) -> UnauthorizedAccessError:
    """
    Handle unauthorized admin endpoint access.
    
    Args:
        user_id: ID of user attempting access
        endpoint: Admin endpoint being accessed
        
    Returns:
        UnauthorizedAccessError with generic message
    """
    logger.warning(
        f"Non-superuser {user_id} attempted to access admin endpoint {endpoint}",
        extra={
            "user_id": user_id,
            "endpoint": endpoint,
            "security_event": "unauthorized_admin_access"
        }
    )
    
    return UnauthorizedAccessError(
        user_id=user_id,
        resource_type="admin_endpoint",
        resource_id=endpoint,
        detail="Access denied"
    )
