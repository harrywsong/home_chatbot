"""Tests for security exception handlers."""
import pytest
from fastapi import status
from app.services.security_exceptions import (
    UnauthorizedAccessError,
    handle_unauthorized_document_access,
    handle_unauthorized_user_access,
    handle_unauthorized_admin_access
)


class TestSecurityExceptions:
    """Test suite for security exception handlers."""
    
    def test_unauthorized_access_error_status_code(self):
        """Test that UnauthorizedAccessError returns 403."""
        error = UnauthorizedAccessError(
            user_id="test-user",
            resource_type="document",
            resource_id="test-doc"
        )
        
        assert error.status_code == status.HTTP_403_FORBIDDEN
    
    def test_unauthorized_access_error_generic_message(self):
        """Test that error message is generic."""
        error = UnauthorizedAccessError(
            user_id="test-user",
            resource_type="document",
            resource_id="test-doc"
        )
        
        # Should not reveal resource details
        assert error.detail == "Access denied"
    
    def test_handle_unauthorized_document_access(self):
        """Test document access error handler."""
        error = handle_unauthorized_document_access(
            user_id="user-123",
            document_id="doc-456",
            action="delete"
        )
        
        assert isinstance(error, UnauthorizedAccessError)
        assert error.status_code == status.HTTP_403_FORBIDDEN
        assert error.detail == "Access denied"
    
    def test_handle_unauthorized_user_access(self):
        """Test user access error handler."""
        error = handle_unauthorized_user_access(
            user_id="user-123",
            target_user_id="user-456",
            action="view"
        )
        
        assert isinstance(error, UnauthorizedAccessError)
        assert error.status_code == status.HTTP_403_FORBIDDEN
    
    def test_handle_unauthorized_admin_access(self):
        """Test admin access error handler."""
        error = handle_unauthorized_admin_access(
            user_id="user-123",
            endpoint="/admin/users"
        )
        
        assert isinstance(error, UnauthorizedAccessError)
        assert error.status_code == status.HTTP_403_FORBIDDEN
    
    def test_error_does_not_reveal_resource_existence(self):
        """Test that errors don't reveal if resource exists."""
        # Error for non-existent document should be same as existing
        error1 = handle_unauthorized_document_access(
            user_id="user-123",
            document_id="non-existent",
            action="access"
        )
        
        error2 = handle_unauthorized_document_access(
            user_id="user-123",
            document_id="existing-doc",
            action="access"
        )
        
        # Both should have same generic message
        assert error1.detail == error2.detail
        assert error1.status_code == error2.status_code
