"""Network monitoring service for privacy enforcement."""
import socket
import logging
from typing import Set, Optional
from urllib.parse import urlparse
from app.config import settings

logger = logging.getLogger(__name__)


class NetworkMonitor:
    """Monitors and controls network connections to enforce privacy."""
    
    def __init__(self):
        """Initialize network monitor with allowed hosts."""
        self.allowed_hosts: Set[str] = self._get_allowed_hosts()
        self.blocked_attempts: int = 0
        
    def _get_allowed_hosts(self) -> Set[str]:
        """Get set of allowed hosts for local-only operation."""
        allowed = {
            "localhost",
            "127.0.0.1",
            "::1",
            "0.0.0.0"
        }
        
        # Add Ollama host from config
        ollama_url = urlparse(settings.ollama_base_url)
        if ollama_url.hostname:
            allowed.add(ollama_url.hostname)
            
        # Add database host from config
        db_url = urlparse(settings.database_url.replace("postgresql://", "http://"))
        if db_url.hostname:
            allowed.add(db_url.hostname)
            
        return allowed
    
    def is_local_address(self, host: str) -> bool:
        """Check if a host is a local address."""
        if host in self.allowed_hosts:
            return True
            
        # Check if it's a private IP range
        try:
            ip = socket.gethostbyname(host)
            
            # Check for private IP ranges
            octets = ip.split('.')
            if len(octets) == 4:
                first = int(octets[0])
                second = int(octets[1])
                
                # 10.0.0.0/8
                if first == 10:
                    return True
                    
                # 172.16.0.0/12
                if first == 172 and 16 <= second <= 31:
                    return True
                    
                # 192.168.0.0/16
                if first == 192 and second == 168:
                    return True
                    
                # 127.0.0.0/8 (loopback)
                if first == 127:
                    return True
                    
        except (socket.gaierror, ValueError, IndexError):
            pass
            
        return False
    
    def validate_connection(self, url: str) -> bool:
        """
        Validate if a connection to the given URL is allowed.
        
        Args:
            url: The URL to validate
            
        Returns:
            True if connection is allowed, False otherwise
        """
        try:
            parsed = urlparse(url)
            host = parsed.hostname or parsed.netloc
            
            if not host:
                logger.warning(f"Could not parse host from URL: {url}")
                return False
                
            is_allowed = self.is_local_address(host)
            
            if not is_allowed:
                self.blocked_attempts += 1
                logger.error(
                    f"SECURITY ALERT: Blocked external connection attempt to {host}",
                    extra={
                        "url": url,
                        "host": host,
                        "blocked_attempts": self.blocked_attempts
                    }
                )
                
            return is_allowed
            
        except Exception as e:
            logger.error(f"Error validating connection to {url}: {e}")
            return False
    
    def log_connection_attempt(
        self,
        url: str,
        allowed: bool,
        user_id: Optional[str] = None,
        context: Optional[str] = None
    ):
        """
        Log a connection attempt for audit purposes.
        
        Args:
            url: The URL being accessed
            allowed: Whether the connection was allowed
            user_id: Optional user ID making the request
            context: Optional context about the connection
        """
        log_data = {
            "url": url,
            "allowed": allowed,
            "user_id": user_id,
            "context": context,
            "total_blocked": self.blocked_attempts
        }
        
        if allowed:
            logger.info(f"Network connection allowed: {url}", extra=log_data)
        else:
            logger.warning(f"Network connection blocked: {url}", extra=log_data)
    
    def get_blocked_count(self) -> int:
        """Get the total number of blocked connection attempts."""
        return self.blocked_attempts


# Global network monitor instance
network_monitor = NetworkMonitor()
