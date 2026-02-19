"""Rate limiting service for authentication and API endpoints."""
from datetime import datetime, timedelta
from typing import Dict, Optional
import logging
from collections import defaultdict
from threading import Lock

logger = logging.getLogger(__name__)


class RateLimitExceeded(Exception):
    """Exception raised when rate limit is exceeded."""
    
    def __init__(self, retry_after: int):
        """
        Initialize rate limit exception.
        
        Args:
            retry_after: Seconds until rate limit resets
        """
        self.retry_after = retry_after
        super().__init__(f"Rate limit exceeded. Retry after {retry_after} seconds.")


class RateLimiter:
    """Rate limiter for preventing brute force attacks."""
    
    def __init__(
        self,
        max_attempts: int = 5,
        window_seconds: int = 300,
        lockout_seconds: int = 900
    ):
        """
        Initialize rate limiter.
        
        Args:
            max_attempts: Maximum attempts allowed in window
            window_seconds: Time window in seconds (default 5 minutes)
            lockout_seconds: Lockout duration after exceeding limit (default 15 minutes)
        """
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.lockout_seconds = lockout_seconds
        
        # Track attempts by identifier (username, IP, etc.)
        self.attempts: Dict[str, list] = defaultdict(list)
        self.lockouts: Dict[str, datetime] = {}
        
        # Thread safety
        self.lock = Lock()
    
    def _clean_old_attempts(self, identifier: str):
        """Remove attempts outside the current window."""
        cutoff = datetime.utcnow() - timedelta(seconds=self.window_seconds)
        self.attempts[identifier] = [
            attempt for attempt in self.attempts[identifier]
            if attempt > cutoff
        ]
    
    def check_rate_limit(self, identifier: str) -> bool:
        """
        Check if identifier is within rate limit.
        
        Args:
            identifier: Unique identifier (username, IP, etc.)
            
        Returns:
            True if within limit, False if exceeded
            
        Raises:
            RateLimitExceeded: If rate limit is exceeded
        """
        with self.lock:
            # Check if currently locked out
            if identifier in self.lockouts:
                lockout_until = self.lockouts[identifier]
                
                if datetime.utcnow() < lockout_until:
                    retry_after = int((lockout_until - datetime.utcnow()).total_seconds())
                    logger.warning(
                        f"Rate limit lockout active for {identifier}",
                        extra={
                            "identifier": identifier,
                            "retry_after": retry_after,
                            "lockout_until": lockout_until.isoformat()
                        }
                    )
                    raise RateLimitExceeded(retry_after)
                else:
                    # Lockout expired, remove it
                    del self.lockouts[identifier]
                    self.attempts[identifier] = []
            
            # Clean old attempts
            self._clean_old_attempts(identifier)
            
            # Check if within limit
            current_attempts = len(self.attempts[identifier])
            
            if current_attempts >= self.max_attempts:
                # Exceeded limit, apply lockout
                lockout_until = datetime.utcnow() + timedelta(seconds=self.lockout_seconds)
                self.lockouts[identifier] = lockout_until
                
                logger.error(
                    f"Rate limit exceeded for {identifier}",
                    extra={
                        "identifier": identifier,
                        "attempts": current_attempts,
                        "max_attempts": self.max_attempts,
                        "lockout_until": lockout_until.isoformat(),
                        "security_event": "rate_limit_exceeded"
                    }
                )
                
                raise RateLimitExceeded(self.lockout_seconds)
            
            return True
    
    def record_attempt(self, identifier: str, success: bool = False):
        """
        Record an authentication attempt.
        
        Args:
            identifier: Unique identifier (username, IP, etc.)
            success: Whether the attempt was successful
        """
        with self.lock:
            if success:
                # Clear attempts on successful authentication
                if identifier in self.attempts:
                    del self.attempts[identifier]
                if identifier in self.lockouts:
                    del self.lockouts[identifier]
                
                logger.info(
                    f"Successful authentication for {identifier}, rate limit reset",
                    extra={"identifier": identifier}
                )
            else:
                # Record failed attempt
                self.attempts[identifier].append(datetime.utcnow())
                
                logger.warning(
                    f"Failed authentication attempt for {identifier}",
                    extra={
                        "identifier": identifier,
                        "total_attempts": len(self.attempts[identifier]),
                        "max_attempts": self.max_attempts
                    }
                )
    
    def get_remaining_attempts(self, identifier: str) -> int:
        """
        Get remaining attempts before rate limit.
        
        Args:
            identifier: Unique identifier
            
        Returns:
            Number of remaining attempts
        """
        with self.lock:
            # Check if locked out
            if identifier in self.lockouts:
                lockout_until = self.lockouts[identifier]
                if datetime.utcnow() < lockout_until:
                    return 0
            
            # Clean old attempts
            self._clean_old_attempts(identifier)
            
            current_attempts = len(self.attempts[identifier])
            return max(0, self.max_attempts - current_attempts)
    
    def is_locked_out(self, identifier: str) -> bool:
        """
        Check if identifier is currently locked out.
        
        Args:
            identifier: Unique identifier
            
        Returns:
            True if locked out, False otherwise
        """
        with self.lock:
            if identifier in self.lockouts:
                lockout_until = self.lockouts[identifier]
                return datetime.utcnow() < lockout_until
            return False
    
    def clear_identifier(self, identifier: str):
        """
        Clear all attempts and lockouts for an identifier.
        
        Args:
            identifier: Unique identifier to clear
        """
        with self.lock:
            if identifier in self.attempts:
                del self.attempts[identifier]
            if identifier in self.lockouts:
                del self.lockouts[identifier]
            
            logger.info(f"Cleared rate limit data for {identifier}")


# Global rate limiter instances
auth_rate_limiter = RateLimiter(
    max_attempts=5,        # 5 attempts
    window_seconds=300,    # in 5 minutes
    lockout_seconds=900    # 15 minute lockout
)

# Separate rate limiter for API endpoints (more lenient)
api_rate_limiter = RateLimiter(
    max_attempts=100,      # 100 requests
    window_seconds=60,     # per minute
    lockout_seconds=60     # 1 minute lockout
)
