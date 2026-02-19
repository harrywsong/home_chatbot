"""Authentication service for password hashing and session management."""
import bcrypt
import jwt
import secrets
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.user import User, UserRole
from app.config import settings
from app.services.rate_limiter import auth_rate_limiter, RateLimitExceeded

logger = logging.getLogger(__name__)


class AuthenticationError(Exception):
    """Exception raised for authentication failures."""
    pass


class AuthService:
    """Service for handling authentication and session management."""
    
    def __init__(self, db: Session):
        """Initialize the authentication service.
        
        Args:
            db: Database session for user queries
        """
        self.db = db
    
    def hash_password(self, password: str) -> str:
        """Hash a password using bcrypt with cost factor 12+.
        
        Args:
            password: Plain text password to hash
            
        Returns:
            Bcrypt hashed password string
            
        Validates: Requirements 1.5, 19.3
        """
        # Use configured cost factor (minimum 12)
        cost_factor = max(settings.bcrypt_cost_factor, 12)
        
        # Generate salt and hash password
        salt = bcrypt.gensalt(rounds=cost_factor)
        password_hash = bcrypt.hashpw(password.encode('utf-8'), salt)
        
        return password_hash.decode('utf-8')
    
    def verify_password(self, password: str, password_hash: str) -> bool:
        """Verify a password against its hash.
        
        Args:
            password: Plain text password to verify
            password_hash: Bcrypt hash to check against
            
        Returns:
            True if password matches, False otherwise
        """
        return bcrypt.checkpw(
            password.encode('utf-8'),
            password_hash.encode('utf-8')
        )
    
    def generate_session_token(self, user_id: str, username: str, role: UserRole) -> str:
        """Generate a session token using PyJWT with 256-bit secure random.
        
        Args:
            user_id: User's UUID
            username: User's username
            role: User's role (regular_user or superuser)
            
        Returns:
            JWT session token string
            
        Validates: Requirements 15.5, 15.1
        """
        # Generate 256-bit (32 bytes) secure random for JWT ID
        jti = secrets.token_hex(32)
        
        # Calculate expiration time (24 hours from now)
        expiration = datetime.utcnow() + timedelta(hours=settings.session_expiration_hours)
        
        # Create JWT payload
        payload = {
            'user_id': str(user_id),
            'username': username,
            'role': role.value if isinstance(role, UserRole) else role,
            'exp': expiration,
            'iat': datetime.utcnow(),
            'jti': jti  # 256-bit secure random component
        }
        
        # Generate JWT token
        token = jwt.encode(
            payload,
            settings.secret_key,
            algorithm=settings.jwt_algorithm
        )
        
        return token
    
    def validate_session_token(self, token: str) -> Dict[str, Any]:
        """Validate a session token and check expiration.
        
        Args:
            token: JWT session token to validate
            
        Returns:
            Dictionary containing user_id, username, role, and expiration
            
        Raises:
            AuthenticationError: If token is invalid or expired
            
        Validates: Requirements 15.2, 1.3
        """
        try:
            # Decode and validate JWT token
            payload = jwt.decode(
                token,
                settings.secret_key,
                algorithms=[settings.jwt_algorithm]
            )
            
            # Check if token has expired (jwt.decode already checks this)
            # But we'll explicitly verify for clarity
            exp_timestamp = payload.get('exp')
            if exp_timestamp:
                exp_datetime = datetime.fromtimestamp(exp_timestamp)
                if datetime.utcnow() > exp_datetime:
                    raise AuthenticationError("Session has expired")
            
            return {
                'user_id': payload['user_id'],
                'username': payload['username'],
                'role': payload['role'],
                'expires_at': datetime.fromtimestamp(exp_timestamp) if exp_timestamp else None
            }
            
        except jwt.ExpiredSignatureError:
            raise AuthenticationError("Session has expired")
        except jwt.InvalidTokenError as e:
            raise AuthenticationError(f"Invalid session token: {str(e)}")
    
    def authenticate(self, username: str, password: str) -> Dict[str, Any]:
        """Authenticate a user with username and password.
        
        Implements rate limiting to prevent brute force attacks.
        
        Args:
            username: User's username
            password: User's plain text password
            
        Returns:
            Dictionary containing session_token, user_id, username, and role
            
        Raises:
            AuthenticationError: If credentials are invalid
            RateLimitExceeded: If too many failed attempts
            
        Validates: Requirements 1.1, 1.2
        """
        # Check rate limit before attempting authentication
        try:
            auth_rate_limiter.check_rate_limit(username)
        except RateLimitExceeded as e:
            logger.error(
                f"Rate limit exceeded for username: {username}",
                extra={
                    "username": username,
                    "retry_after": e.retry_after,
                    "security_event": "auth_rate_limit_exceeded"
                }
            )
            raise AuthenticationError(
                f"Too many failed login attempts. Please try again in {e.retry_after} seconds."
            )
        
        # Query user from database
        user = self.db.query(User).filter(User.username == username).first()
        
        # Check if user exists and password is correct
        if not user or not self.verify_password(password, user.password_hash):
            # Record failed attempt
            auth_rate_limiter.record_attempt(username, success=False)
            
            remaining = auth_rate_limiter.get_remaining_attempts(username)
            logger.warning(
                f"Failed authentication attempt for username: {username}",
                extra={
                    "username": username,
                    "remaining_attempts": remaining,
                    "security_event": "auth_failure"
                }
            )
            
            raise AuthenticationError("Invalid username or password")
        
        # Record successful attempt (clears rate limit)
        auth_rate_limiter.record_attempt(username, success=True)
        
        # Update last login time
        user.last_login = datetime.utcnow()
        self.db.commit()
        
        # Generate session token
        session_token = self.generate_session_token(
            user.user_id,
            user.username,
            user.role
        )
        
        logger.info(
            f"Successful authentication for username: {username}",
            extra={
                "username": username,
                "user_id": str(user.user_id),
                "role": user.role.value
            }
        )
        
        return {
            'success': True,
            'session_token': session_token,
            'user_id': str(user.user_id),
            'username': user.username,
            'role': user.role.value
        }


def create_user_with_hashed_password(
    db: Session,
    username: str,
    password: str,
    role: UserRole = UserRole.REGULAR_USER
) -> User:
    """Create a new user with hashed password.
    
    Args:
        db: Database session
        username: User's username
        password: Plain text password
        role: User's role (default: REGULAR_USER)
        
    Returns:
        Created User object
        
    Validates: Requirements 19.3
    """
    auth_service = AuthService(db)
    password_hash = auth_service.hash_password(password)
    
    user = User(
        username=username,
        password_hash=password_hash,
        role=role
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return user
