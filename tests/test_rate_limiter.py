"""Tests for rate limiting service."""
import pytest
import time
from app.services.rate_limiter import RateLimiter, RateLimitExceeded


class TestRateLimiter:
    """Test suite for rate limiting."""
    
    def test_within_rate_limit(self):
        """Test that requests within limit are allowed."""
        limiter = RateLimiter(max_attempts=5, window_seconds=60)
        
        # Should allow up to max_attempts
        for i in range(5):
            assert limiter.check_rate_limit("test_user")
            limiter.record_attempt("test_user", success=False)
    
    def test_rate_limit_exceeded(self):
        """Test that exceeding rate limit raises exception."""
        limiter = RateLimiter(max_attempts=3, window_seconds=60, lockout_seconds=10)
        
        # Record max attempts
        for i in range(3):
            limiter.record_attempt("test_user", success=False)
        
        # Next check should raise exception
        with pytest.raises(RateLimitExceeded) as exc_info:
            limiter.check_rate_limit("test_user")
        
        assert exc_info.value.retry_after > 0
    
    def test_successful_attempt_clears_limit(self):
        """Test that successful attempt clears rate limit."""
        limiter = RateLimiter(max_attempts=3, window_seconds=60)
        
        # Record some failed attempts
        limiter.record_attempt("test_user", success=False)
        limiter.record_attempt("test_user", success=False)
        
        # Record successful attempt
        limiter.record_attempt("test_user", success=True)
        
        # Should have full attempts available again
        assert limiter.get_remaining_attempts("test_user") == 3
    
    def test_remaining_attempts(self):
        """Test getting remaining attempts."""
        limiter = RateLimiter(max_attempts=5, window_seconds=60)
        
        # Initially should have max attempts
        assert limiter.get_remaining_attempts("test_user") == 5
        
        # After one failed attempt
        limiter.record_attempt("test_user", success=False)
        assert limiter.get_remaining_attempts("test_user") == 4
        
        # After two more failed attempts
        limiter.record_attempt("test_user", success=False)
        limiter.record_attempt("test_user", success=False)
        assert limiter.get_remaining_attempts("test_user") == 2
    
    def test_lockout_status(self):
        """Test checking lockout status."""
        limiter = RateLimiter(max_attempts=2, window_seconds=60, lockout_seconds=10)
        
        # Initially not locked out
        assert not limiter.is_locked_out("test_user")
        
        # Exceed limit
        limiter.record_attempt("test_user", success=False)
        limiter.record_attempt("test_user", success=False)
        
        try:
            limiter.check_rate_limit("test_user")
        except RateLimitExceeded:
            pass
        
        # Should be locked out now
        assert limiter.is_locked_out("test_user")
    
    def test_clear_identifier(self):
        """Test clearing rate limit data for identifier."""
        limiter = RateLimiter(max_attempts=3, window_seconds=60)
        
        # Record some attempts
        limiter.record_attempt("test_user", success=False)
        limiter.record_attempt("test_user", success=False)
        
        # Clear the identifier
        limiter.clear_identifier("test_user")
        
        # Should have full attempts again
        assert limiter.get_remaining_attempts("test_user") == 3
    
    def test_multiple_identifiers_independent(self):
        """Test that different identifiers are tracked independently."""
        limiter = RateLimiter(max_attempts=3, window_seconds=60)
        
        # Record attempts for user1
        limiter.record_attempt("user1", success=False)
        limiter.record_attempt("user1", success=False)
        
        # Record attempts for user2
        limiter.record_attempt("user2", success=False)
        
        # Each should have independent counts
        assert limiter.get_remaining_attempts("user1") == 1
        assert limiter.get_remaining_attempts("user2") == 2
    
    def test_old_attempts_cleaned(self):
        """Test that old attempts outside window are cleaned."""
        # Use very short window for testing
        limiter = RateLimiter(max_attempts=3, window_seconds=1)
        
        # Record attempts
        limiter.record_attempt("test_user", success=False)
        limiter.record_attempt("test_user", success=False)
        
        # Wait for window to expire
        time.sleep(1.1)
        
        # Old attempts should be cleaned, full attempts available
        assert limiter.get_remaining_attempts("test_user") == 3
