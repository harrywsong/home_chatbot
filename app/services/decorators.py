"""Decorators for protecting API endpoints with role-based access control."""
from functools import wraps
from typing import Callable, List, Optional
from fastapi import HTTPException, status, Depends, Header
from sqlalchemy.orm import Session

from app.models.user import UserRole
from app.services.auth_service import AuthService, AuthenticationError
from app.database import get_db


def get_current_user(
    authorization: Optional[str] = Header(None),
    db: Session = Depends(get_db)
) -> dict:
    """Extract and validate the current user from the authorization header.
    
    Args:
        authorization: Authorization header containing Bearer token
        db: Database session
        
    Returns:
        Dictionary containing user information (user_id, username, role)
        
    Raises:
        HTTPException: If token is missing, invalid, or expired
    """
    if not authorization:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # Extract token from "Bearer <token>" format
    parts = authorization.split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authorization header format. Expected 'Bearer <token>'",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    token = parts[1]
    
    # Validate token
    auth_service = AuthService(db)
    try:
        user_info = auth_service.validate_session_token(token)
        return user_info
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        )


def require_role(allowed_roles: List[UserRole]):
    """Decorator to require specific roles for endpoint access.
    
    This decorator checks if the authenticated user has one of the allowed roles.
    If not, it raises a 403 Forbidden error.
    
    Args:
        allowed_roles: List of UserRole enums that are allowed to access the endpoint
        
    Returns:
        Decorator function
        
    Example:
        @router.get("/admin/users")
        @require_role([UserRole.SUPERUSER])
        async def get_all_users():
            ...
            
    Validates: Requirements 3.1, 3.2
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract current_user from kwargs (injected by FastAPI dependency)
            current_user = kwargs.get('current_user')
            
            if not current_user:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Authentication required"
                )
            
            # Check if user's role is in allowed roles
            user_role_str = current_user.get('role')
            
            # Convert string to UserRole enum if needed
            try:
                if isinstance(user_role_str, str):
                    user_role = UserRole(user_role_str)
                else:
                    user_role = user_role_str
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Invalid user role"
                )
            
            if user_role not in allowed_roles:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Access denied. Required roles: {[role.value for role in allowed_roles]}"
                )
            
            # User has required role, proceed with endpoint
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


def require_superuser(func: Callable) -> Callable:
    """Decorator to require superuser role for endpoint access.
    
    This is a convenience decorator that wraps require_role([UserRole.SUPERUSER]).
    
    Example:
        @router.get("/admin/stats")
        @require_superuser
        async def get_system_stats():
            ...
            
    Validates: Requirements 3.1, 3.2
    """
    return require_role([UserRole.SUPERUSER])(func)


def require_authenticated(func: Callable) -> Callable:
    """Decorator to require any authenticated user (any role).
    
    This decorator ensures the user is authenticated but doesn't restrict by role.
    
    Example:
        @router.get("/documents")
        @require_authenticated
        async def get_my_documents():
            ...
    """
    return require_role([UserRole.REGULAR_USER, UserRole.SUPERUSER])(func)
