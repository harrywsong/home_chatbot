"""Tests for network monitoring service."""
import pytest
from app.services.network_monitor import NetworkMonitor


class TestNetworkMonitor:
    """Test suite for network monitoring."""
    
    def test_local_addresses_allowed(self):
        """Test that local addresses are allowed."""
        monitor = NetworkMonitor()
        
        # Test localhost variations
        assert monitor.is_local_address("localhost")
        assert monitor.is_local_address("127.0.0.1")
        assert monitor.is_local_address("::1")
        
    def test_private_ip_ranges_allowed(self):
        """Test that private IP ranges are allowed."""
        monitor = NetworkMonitor()
        
        # Test private IP ranges
        assert monitor.is_local_address("10.0.0.1")
        assert monitor.is_local_address("192.168.1.1")
        assert monitor.is_local_address("172.16.0.1")
        
    def test_external_addresses_blocked(self):
        """Test that external addresses are blocked."""
        monitor = NetworkMonitor()
        
        # Test public IP addresses
        assert not monitor.is_local_address("8.8.8.8")
        assert not monitor.is_local_address("1.1.1.1")
        assert not monitor.is_local_address("example.com")
        
    def test_validate_local_connection(self):
        """Test validation of local connections."""
        monitor = NetworkMonitor()
        
        # Local URLs should be allowed
        assert monitor.validate_connection("http://localhost:11434/api/embeddings")
        assert monitor.validate_connection("http://127.0.0.1:5432/database")
        
    def test_validate_external_connection_blocked(self):
        """Test that external connections are blocked."""
        monitor = NetworkMonitor()
        
        # External URLs should be blocked
        assert not monitor.validate_connection("https://api.openai.com/v1/embeddings")
        assert not monitor.validate_connection("http://example.com/api")
        
    def test_blocked_attempts_counter(self):
        """Test that blocked attempts are counted."""
        monitor = NetworkMonitor()
        
        initial_count = monitor.get_blocked_count()
        
        # Block some connections
        monitor.validate_connection("https://api.openai.com/v1/embeddings")
        monitor.validate_connection("http://example.com/api")
        
        # Count should increase
        assert monitor.get_blocked_count() == initial_count + 2
        
    def test_connection_logging(self):
        """Test connection attempt logging."""
        monitor = NetworkMonitor()
        
        # Should not raise exceptions
        monitor.log_connection_attempt(
            url="http://localhost:11434",
            allowed=True,
            user_id="test-user",
            context="test"
        )
        
        monitor.log_connection_attempt(
            url="https://api.openai.com",
            allowed=False,
            user_id="test-user",
            context="test"
        )
