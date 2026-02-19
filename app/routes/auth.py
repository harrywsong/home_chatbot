"""Authentication routes for login, logout, and session management."""
from fastapi import APIRouter, Depends, HTTPException, status, Header
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.auth_service import AuthService, AuthenticationError
from app.services.audit_service import AuditService
from app.models.user import UserRole


# Create router
router = APIRouter()

# Security scheme for bearer token
security = HTTPBearer()


# Request/Response models
class LoginRequest(BaseModel):
    """Login request model."""
    username: str = Field(..., min_length=3, max_length=50, description="Username")
    password: str = Field(..., min_length=1, description="Password")


class LoginResponse(BaseModel):
    """Login response model."""
    success: bool
    session_token: str
    user_id: str
    username: str
    role: str
    message: str = "Login successful"


class LogoutResponse(BaseModel):
    """Logout response model."""
    success: bool
    message: str = "Logout successful"


class SessionInfo(BaseModel):
    """Session information model."""
    user_id: str
    username: str
    role: str
    expires_at: Optional[str] = None


# In-memory session revocation list (in production, use Redis or database)
revoked_sessions = set()


@router.post("/login", response_model=LoginResponse, status_code=status.HTTP_200_OK)
async def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):
    """Authenticate user and create session token.
    
    Args:
        request: Login credentials (username and password)
        db: Database session
        
    Returns:
        LoginResponse with session token and user information
        
    Raises:
        HTTPException: 401 if credentials are invalid
        
    Validates: Requirements 1.1, 1.2, 1.3, 15.1, 15.2
    """
    try:
        # Create auth service
        auth_service = AuthService(db)
        audit_service = AuditService(db)
        
        # Authenticate user
        auth_result = auth_service.authenticate(request.username, request.password)
        
        # Log successful login
        audit_service.log_login(
            user_id=auth_result['user_id'],
            username=auth_result['username']
        )
        
        return LoginResponse(
            success=auth_result['success'],
            session_token=auth_result['session_token'],
            user_id=auth_result['user_id'],
            username=auth_result['username'],
            role=auth_result['role']
        )
        
    except AuthenticationError as e:
        # Log failed login attempt
        audit_service = AuditService(db)
        audit_service.log_login_failed(
            username=request.username,
            reason=str(e)
        )
        
        # Return 401 Unauthorized for invalid credentials
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        # Return 500 for unexpected errors
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Authentication failed: {str(e)}"
        )


@router.post("/logout", response_model=LogoutResponse, status_code=status.HTTP_200_OK)
async def logout(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Logout user and revoke session token.
    
    Args:
        credentials: Bearer token from Authorization header
        db: Database session
        
    Returns:
        LogoutResponse confirming logout
        
    Raises:
        HTTPException: 401 if token is invalid
        
    Validates: Requirements 1.4, 1.6, 15.4
    """
    try:
        token = credentials.credentials
        
        # Validate token before revoking
        auth_service = AuthService(db)
        session_info = auth_service.validate_session_token(token)
        
        # Add token to revocation list
        revoked_sessions.add(token)
        
        # Log logout
        audit_service = AuditService(db)
        audit_service.log_logout(
            user_id=session_info['user_id'],
            username=session_info['username']
        )
        
        return LogoutResponse(
            success=True,
            message=f"User {session_info['username']} logged out successfully"
        )
        
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Logout failed: {str(e)}"
        )


@router.get("/session", response_model=SessionInfo, status_code=status.HTTP_200_OK)
async def get_session_info(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    """Get current session information.
    
    Args:
        credentials: Bearer token from Authorization header
        db: Database session
        
    Returns:
        SessionInfo with user details and expiration
        
    Raises:
        HTTPException: 401 if token is invalid or expired
        
    Validates: Requirements 1.3, 15.2, 15.3
    """
    try:
        token = credentials.credentials
        
        # Check if token is revoked
        if token in revoked_sessions:
            raise AuthenticationError("Session has been revoked")
        
        # Validate session token
        auth_service = AuthService(db)
        session_info = auth_service.validate_session_token(token)
        
        return SessionInfo(
            user_id=session_info['user_id'],
            username=session_info['username'],
            role=session_info['role'],
            expires_at=session_info['expires_at'].isoformat() if session_info.get('expires_at') else None
        )
        
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Session validation failed: {str(e)}"
        )


# Dependency for protected routes
async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> Dict[str, Any]:
    """Dependency to validate session and get current user information.
    
    This middleware validates the session token on protected routes.
    
    Args:
        credentials: Bearer token from Authorization header
        db: Database session
        
    Returns:
        Dictionary with user_id, username, role, and expires_at
        
    Raises:
        HTTPException: 401 if token is invalid, expired, or revoked
        
    Validates: Requirements 1.3, 1.4, 15.3, 15.4
    """
    try:
        token = credentials.credentials
        
        # Check if token is revoked
        if token in revoked_sessions:
            raise AuthenticationError("Session has been revoked")
        
        # Validate session token
        auth_service = AuthService(db)
        session_info = auth_service.validate_session_token(token)
        
        return session_info
        
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"}
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Session validation failed: {str(e)}"
        )


# Dependency for superuser-only routes
async def require_superuser(
    current_user: Dict[str, Any] = Depends(get_current_user)
) -> Dict[str, Any]:
    """Dependency to require superuser role.
    
    Args:
        current_user: Current user information from get_current_user
        
    Returns:
        User information if user is superuser
        
    Raises:
        HTTPException: 403 if user is not a superuser
    """
    if current_user['role'] != UserRole.SUPERUSER.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser access required"
        )
    
    return current_user
