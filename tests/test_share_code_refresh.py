"""Tests for share code refresh functionality.

Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch
import pytz

from app.services.share_code_service import ShareCodeService, ShareCodeError
from app.models.share_code import ShareCode
from app.models.user import User, UserRole
from app.models.document import Document, FileType, ProcessingStatus


class TestShareCodeRefresh:
    """Test suite for share code refresh functionality."""
    
    @pytest.fixture
    def mock_db_session(self):
        """Create a mock database session."""
        return Mock()
    
    @pytest.fixture
    def share_code_service(self, mock_db_session):
        """Create a ShareCodeService instance with mock database."""
        return ShareCodeService(mock_db_session)
    
    def test_refresh_all_share_codes_regenerates_active_codes(
        self, share_code_service, mock_db_session
    ):
        """Test that refresh regenerates all active share codes.
        
        Validates: Requirements 9.2, 9.3
        """
        # Create mock active share codes
        current_time = datetime.utcnow()
        future_time = current_time + timedelta(hours=12)
        
        mock_code1 = Mock(spec=ShareCode)
        mock_code1.code = "OLD_CODE_001"
        mock_code1.document_id = "doc-id-1"
        mock_code1.owner_id = "user-id-1"
        mock_code1.expires_at = future_time
        mock_code1.usage_count = 5
        mock_code1.last_used_by = "user-id-2"
        mock_code1.last_used_at = current_time - timedelta(hours=1)
        
        mock_code2 = Mock(spec=ShareCode)
        mock_code2.code = "OLD_CODE_002"
        mock_code2.document_id = "doc-id-2"
        mock_code2.owner_id = "user-id-1"
        mock_code2.expires_at = future_time
        mock_code2.usage_count = 3
        mock_code2.last_used_by = "user-id-3"
        mock_code2.last_used_at = current_time - timedelta(hours=2)
        
        # Track query calls
        query_results = [
            [mock_code1, mock_code2],  # First query: active codes
            None,  # Uniqueness check for code 1
            None,  # Uniqueness check for code 2
            []     # Last query: expired codes
        ]
        query_index = [0]
        
        def query_side_effect(model):
            mock_query = Mock()
            mock_filter = Mock()
            
            result = query_results[query_index[0]]
            query_index[0] += 1
            
            if isinstance(result, list):
                mock_filter.all.return_value = result
            else:
                mock_filter.first.return_value = result
            
            mock_query.filter.return_value = mock_filter
            return mock_query
        
        mock_db_session.query.side_effect = query_side_effect
        
        # Execute refresh
        with patch.object(share_code_service, '_generate_secure_code', side_effect=['NEW_CODE_001', 'NEW_CODE_002']):
            result = share_code_service.refresh_all_share_codes()
        
        # Verify result
        assert result['refreshed_count'] == 2
        assert isinstance(result['timestamp'], datetime)
        
        # Verify codes were updated
        assert mock_code1.code == 'NEW_CODE_001'
        assert mock_code2.code == 'NEW_CODE_002'
        
        # Verify usage counters were reset (Requirement 9.4)
        assert mock_code1.usage_count == 0
        assert mock_code2.usage_count == 0
        assert mock_code1.last_used_by is None
        assert mock_code2.last_used_by is None
        assert mock_code1.last_used_at is None
        assert mock_code2.last_used_at is None
        
        # Verify expiration was updated (Requirement 9.3)
        assert mock_code1.expires_at > current_time
        assert mock_code2.expires_at > current_time
        
        # Verify commit was called (once for refresh, once for audit log)
        assert mock_db_session.commit.call_count == 2
    
    def test_refresh_all_share_codes_deletes_expired_codes(
        self, share_code_service, mock_db_session
    ):
        """Test that refresh deletes expired share codes.
        
        Validates: Requirement 9.5
        """
        current_time = datetime.utcnow()
        past_time = current_time - timedelta(hours=1)
        
        # Create mock expired share codes
        mock_expired1 = Mock(spec=ShareCode)
        mock_expired1.code = "EXPIRED_001"
        mock_expired1.expires_at = past_time
        
        mock_expired2 = Mock(spec=ShareCode)
        mock_expired2.code = "EXPIRED_002"
        mock_expired2.expires_at = past_time
        
        # Mock queries
        active_codes = []
        expired_codes = [mock_expired1, mock_expired2]
        
        def query_side_effect(model):
            mock_query = Mock()
            mock_filter = Mock()
            
            # First call is for active codes
            if not hasattr(query_side_effect, 'call_count'):
                query_side_effect.call_count = 0
            
            if query_side_effect.call_count == 0:
                mock_filter.all.return_value = active_codes
            else:
                mock_filter.all.return_value = expired_codes
            
            query_side_effect.call_count += 1
            mock_query.filter.return_value = mock_filter
            return mock_query
        
        mock_db_session.query.side_effect = query_side_effect
        
        # Execute refresh
        result = share_code_service.refresh_all_share_codes()
        
        # Verify expired codes were deleted
        assert mock_db_session.delete.call_count == 2
        mock_db_session.delete.assert_any_call(mock_expired1)
        mock_db_session.delete.assert_any_call(mock_expired2)
        
        # Verify commit was called (once for deletion, once for audit log)
        assert mock_db_session.commit.call_count == 2
    
    def test_refresh_all_share_codes_handles_no_active_codes(
        self, share_code_service, mock_db_session
    ):
        """Test refresh when there are no active codes."""
        # Mock empty results
        mock_query = Mock()
        mock_filter = Mock()
        mock_filter.all.return_value = []
        mock_query.filter.return_value = mock_filter
        mock_db_session.query.return_value = mock_query
        
        # Execute refresh
        result = share_code_service.refresh_all_share_codes()
        
        # Verify result
        assert result['refreshed_count'] == 0
        assert isinstance(result['timestamp'], datetime)
        
        # Verify commit was still called (once for refresh, once for audit log)
        assert mock_db_session.commit.call_count == 2
    
    def test_refresh_all_share_codes_ensures_uniqueness(
        self, share_code_service, mock_db_session
    ):
        """Test that refresh ensures new codes are unique.
        
        Validates: Requirement 8.2
        """
        current_time = datetime.utcnow()
        future_time = current_time + timedelta(hours=12)
        
        mock_code = Mock(spec=ShareCode)
        mock_code.code = "OLD_CODE"
        mock_code.document_id = "doc-id"
        mock_code.owner_id = "user-id"
        mock_code.expires_at = future_time
        mock_code.usage_count = 0
        
        # Mock active codes query
        mock_active_query = Mock()
        mock_active_query.filter.return_value.all.return_value = [mock_code]
        
        # Mock expired codes query
        mock_expired_query = Mock()
        mock_expired_query.filter.return_value.all.return_value = []
        
        # Mock uniqueness check - first attempt finds duplicate, second is unique
        mock_unique_query1 = Mock()
        mock_unique_query1.filter.return_value.first.return_value = Mock()  # Duplicate
        
        mock_unique_query2 = Mock()
        mock_unique_query2.filter.return_value.first.return_value = None  # Unique
        
        query_call_count = [0]
        
        def query_side_effect(model):
            query_call_count[0] += 1
            if query_call_count[0] == 1:
                return mock_active_query
            elif query_call_count[0] == 2:
                return mock_unique_query1
            elif query_call_count[0] == 3:
                return mock_unique_query2
            else:
                return mock_expired_query
        
        mock_db_session.query.side_effect = query_side_effect
        
        # Execute refresh with controlled code generation
        with patch.object(share_code_service, '_generate_secure_code', side_effect=['DUPLICATE', 'UNIQUE_CODE']):
            result = share_code_service.refresh_all_share_codes()
        
        # Verify the unique code was used
        assert mock_code.code == 'UNIQUE_CODE'
        assert result['refreshed_count'] == 1
    
    def test_refresh_all_share_codes_rollback_on_error(
        self, share_code_service, mock_db_session
    ):
        """Test that refresh rolls back on database error."""
        # Mock active codes
        mock_code = Mock(spec=ShareCode)
        mock_code.code = "OLD_CODE"
        mock_code.expires_at = datetime.utcnow() + timedelta(hours=12)
        
        mock_query = Mock()
        mock_filter = Mock()
        mock_filter.all.return_value = [mock_code]
        mock_query.filter.return_value = mock_filter
        mock_db_session.query.return_value = mock_query
        
        # Mock commit to raise exception
        mock_db_session.commit.side_effect = Exception("Database error")
        
        # Execute refresh and expect error
        with pytest.raises(ShareCodeError) as exc_info:
            with patch.object(share_code_service, '_generate_secure_code', return_value='NEW_CODE'):
                share_code_service.refresh_all_share_codes()
        
        assert "Failed to refresh share codes" in str(exc_info.value)
        
        # Verify rollback was called
        mock_db_session.rollback.assert_called_once()


class TestSchedulerIntegration:
    """Test suite for scheduler integration."""
    
    def test_scheduler_job_creates_audit_log(self):
        """Test that scheduler job creates audit log entry.
        
        Validates: Requirement 9.6
        """
        from app.scheduler import refresh_share_codes_job
        from app.models.audit_log import AuditAction
        
        with patch('app.scheduler.SessionLocal') as mock_session_local:
            mock_db = Mock()
            mock_session_local.return_value = mock_db
            
            # Mock share code service
            with patch('app.scheduler.ShareCodeService') as mock_service_class:
                mock_service = Mock()
                mock_service.refresh_all_share_codes.return_value = {
                    'refreshed_count': 5,
                    'timestamp': datetime.utcnow()
                }
                mock_service_class.return_value = mock_service
                
                # Execute job
                refresh_share_codes_job()
                
                # Verify audit log was created
                mock_db.add.assert_called_once()
                audit_entry = mock_db.add.call_args[0][0]
                
                assert audit_entry.action == AuditAction.SHARE_CODE_REFRESH
                assert audit_entry.success is True
                assert audit_entry.details['refreshed_count'] == 5
                
                # Verify commit was called (once for audit log)
                mock_db.commit.assert_called_once()
    
    def test_scheduler_job_logs_failure(self):
        """Test that scheduler job logs failures properly."""
        from app.scheduler import refresh_share_codes_job
        from app.models.audit_log import AuditAction
        
        with patch('app.scheduler.SessionLocal') as mock_session_local:
            mock_db = Mock()
            mock_session_local.return_value = mock_db
            
            # Mock share code service to raise error
            with patch('app.scheduler.ShareCodeService') as mock_service_class:
                mock_service = Mock()
                mock_service.refresh_all_share_codes.side_effect = Exception("Test error")
                mock_service_class.return_value = mock_service
                
                # Execute job (should not raise exception)
                refresh_share_codes_job()
                
                # Verify rollback was called
                mock_db.rollback.assert_called()
                
                # Verify failure audit log was created
                mock_db.add.assert_called()
                audit_entry = mock_db.add.call_args[0][0]
                
                assert audit_entry.action == AuditAction.SHARE_CODE_REFRESH
                assert audit_entry.success is False
                assert 'error' in audit_entry.details
