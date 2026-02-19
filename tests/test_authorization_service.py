"""Unit tests for authorization service."""
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock
import uuid

from app.models.user import User, UserRole
from app.models.document import Document
from app.models.share_code import ShareCode
from app.services.authorization_service import AuthorizationService, AccessDeniedError


@pytest.fixture
def mock_db_session():
    """Create a mock database session."""
    return Mock()


@pytest.fixture
def auth_service(mock_db_session):
    """Create an AuthorizationService instance with mock database."""
    return AuthorizationService(mock_db_session)


@pytest.fixture
def regular_user():
    """Create a mock regular user."""
    user = Mock(spec=User)
    user.user_id = uuid.uuid4()
    user.username = "regular_user"
    user.role = UserRole.REGULAR_USER
    return user


@pytest.fixture
def superuser():
    """Create a mock superuser."""
    user = Mock(spec=User)
    user.user_id = uuid.uuid4()
    user.username = "superuser"
    user.role = UserRole.SUPERUSER
    return user


@pytest.fixture
def test_document(regular_user):
    """Create a mock document owned by regular user."""
    doc = Mock(spec=Document)
    doc.document_id = uuid.uuid4()
    doc.owner_id = regular_user.user_id
    doc.file_name = "test_document.pdf"
    return doc


class TestCheckPermissions:
    """Tests for check_permissions functionality."""
    
    def test_regular_user_can_access_own_document(
        self, auth_service, mock_db_session, regular_user, test_document
    ):
        """Test that regular user can access their own document.
        
        Validates: Requirements 2.1, 2.2
        """
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [
            regular_user,  # User query
            test_document  # Document query
        ]
        
        result = auth_service.check_permissions(
            user_id=regular_user.user_id,
            document_id=test_document.document_id
        )
        
        assert result['allowed'] is True
        assert test_document.document_id in result['accessible_documents']
        assert result['reason'] is None
    
    def test_regular_user_cannot_access_other_user_document(
        self, auth_service, mock_db_session, regular_user
    ):
        """Test that regular user cannot access another user's document without share code.
        
        Validates: Requirement 2.3
        """
        other_user_id = uuid.uuid4()
        other_document_id = uuid.uuid4()
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [
            regular_user,  # User query
            None  # Document query returns None (not owned by user)
        ]
        
        result = auth_service.check_permissions(
            user_id=regular_user.user_id,
            document_id=other_document_id
        )
        
        assert result['allowed'] is False
        assert other_document_id not in result['accessible_documents']
        assert 'denied' in result['reason'].lower()
    
    def test_superuser_can_access_any_document(
        self, auth_service, mock_db_session, superuser
    ):
        """Test that superuser can access any document regardless of ownership.
        
        Validates: Requirements 3.1, 3.2
        """
        any_document_id = uuid.uuid4()
        
        # Create mock document
        mock_doc = Mock(spec=Document)
        mock_doc.document_id = any_document_id
        mock_doc.owner_id = uuid.uuid4()  # Different owner
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [
            superuser,  # User query
            mock_doc  # Document query
        ]
        
        result = auth_service.check_permissions(
            user_id=superuser.user_id,
            document_id=any_document_id
        )
        
        assert result['allowed'] is True
        assert any_document_id in result['accessible_documents']
        assert 'superuser' in result['reason'].lower()
    
    def test_regular_user_can_access_with_valid_share_code(
        self, auth_service, mock_db_session, regular_user
    ):
        """Test that regular user can access document with valid share code.
        
        Validates: Requirement 2.3
        """
        other_document_id = uuid.uuid4()
        share_code = "ABC123DEF456"
        
        # Create mock share code entry
        mock_share_code = Mock(spec=ShareCode)
        mock_share_code.code = share_code
        mock_share_code.document_id = other_document_id
        mock_share_code.expires_at = datetime.utcnow() + timedelta(hours=12)
        mock_share_code.usage_count = 0
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [
            regular_user,  # User query
            None,  # Document query (not owned)
            mock_share_code  # Share code query
        ]
        
        result = auth_service.check_permissions(
            user_id=regular_user.user_id,
            document_id=other_document_id,
            share_code=share_code
        )
        
        assert result['allowed'] is True
        assert other_document_id in result['accessible_documents']
        
        # Verify usage tracking was updated
        assert mock_share_code.usage_count == 1
        assert mock_share_code.last_used_by == regular_user.user_id
        assert mock_share_code.last_used_at is not None
        mock_db_session.commit.assert_called()
    
    def test_expired_share_code_denies_access(
        self, auth_service, mock_db_session, regular_user
    ):
        """Test that expired share code does not grant access.
        
        Validates: Requirement 8.5
        """
        other_document_id = uuid.uuid4()
        share_code = "EXPIRED12345"
        
        # Create mock expired share code
        mock_share_code = Mock(spec=ShareCode)
        mock_share_code.code = share_code
        mock_share_code.document_id = other_document_id
        mock_share_code.expires_at = datetime.utcnow() - timedelta(hours=1)  # Expired
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [
            regular_user,  # User query
            None,  # Document query (not owned)
            mock_share_code  # Share code query
        ]
        
        result = auth_service.check_permissions(
            user_id=regular_user.user_id,
            document_id=other_document_id,
            share_code=share_code
        )
        
        assert result['allowed'] is False
        assert other_document_id not in result['accessible_documents']
    
    def test_check_permissions_without_document_id_returns_all_accessible(
        self, auth_service, mock_db_session, regular_user
    ):
        """Test that check_permissions without document_id returns all accessible documents."""
        doc1_id = uuid.uuid4()
        doc2_id = uuid.uuid4()
        
        # Create mock documents
        mock_doc1 = Mock()
        mock_doc1.document_id = doc1_id
        mock_doc2 = Mock()
        mock_doc2.document_id = doc2_id
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.return_value = regular_user
        mock_db_session.query.return_value.filter.return_value.all.return_value = [
            mock_doc1, mock_doc2
        ]
        
        result = auth_service.check_permissions(user_id=regular_user.user_id)
        
        assert result['allowed'] is True
        assert len(result['accessible_documents']) == 2
        assert doc1_id in result['accessible_documents']
        assert doc2_id in result['accessible_documents']
    
    def test_check_permissions_with_nonexistent_user(
        self, auth_service, mock_db_session
    ):
        """Test that check_permissions handles nonexistent user gracefully."""
        fake_user_id = uuid.uuid4()
        
        # Mock database query returning None
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        result = auth_service.check_permissions(user_id=fake_user_id)
        
        assert result['allowed'] is False
        assert len(result['accessible_documents']) == 0
        assert 'not found' in result['reason'].lower()


class TestGetAccessibleDocuments:
    """Tests for get_accessible_documents functionality."""
    
    def test_regular_user_gets_own_documents(
        self, auth_service, mock_db_session, regular_user
    ):
        """Test that regular user gets list of their own documents.
        
        Validates: Requirements 2.1, 2.2
        """
        doc1_id = uuid.uuid4()
        doc2_id = uuid.uuid4()
        
        # Create mock documents
        mock_doc1 = Mock()
        mock_doc1.document_id = doc1_id
        mock_doc2 = Mock()
        mock_doc2.document_id = doc2_id
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.return_value = regular_user
        mock_db_session.query.return_value.filter.return_value.all.return_value = [
            mock_doc1, mock_doc2
        ]
        
        accessible_docs = auth_service.get_accessible_documents(
            user_id=regular_user.user_id
        )
        
        assert len(accessible_docs) == 2
        assert doc1_id in accessible_docs
        assert doc2_id in accessible_docs
    
    def test_superuser_gets_all_documents(
        self, auth_service, mock_db_session, superuser
    ):
        """Test that superuser gets all documents in the system.
        
        Validates: Requirement 3.1
        """
        doc1_id = uuid.uuid4()
        doc2_id = uuid.uuid4()
        doc3_id = uuid.uuid4()
        
        # Create mock documents from different users
        mock_doc1 = Mock()
        mock_doc1.document_id = doc1_id
        mock_doc2 = Mock()
        mock_doc2.document_id = doc2_id
        mock_doc3 = Mock()
        mock_doc3.document_id = doc3_id
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.return_value = superuser
        mock_db_session.query.return_value.all.return_value = [
            mock_doc1, mock_doc2, mock_doc3
        ]
        
        accessible_docs = auth_service.get_accessible_documents(
            user_id=superuser.user_id
        )
        
        assert len(accessible_docs) == 3
        assert doc1_id in accessible_docs
        assert doc2_id in accessible_docs
        assert doc3_id in accessible_docs
    
    def test_regular_user_with_share_codes_gets_additional_documents(
        self, auth_service, mock_db_session, regular_user
    ):
        """Test that regular user with share codes gets additional documents.
        
        Validates: Requirements 2.4, 8.4
        """
        own_doc_id = uuid.uuid4()
        shared_doc_id = uuid.uuid4()
        share_code = "SHARE1234567"
        
        # Create mock documents
        mock_own_doc = Mock()
        mock_own_doc.document_id = own_doc_id
        
        # Create mock share code
        mock_share_code = Mock(spec=ShareCode)
        mock_share_code.code = share_code
        mock_share_code.document_id = shared_doc_id
        mock_share_code.expires_at = datetime.utcnow() + timedelta(hours=12)
        mock_share_code.usage_count = 0
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.side_effect = [
            regular_user,  # User query
            mock_share_code  # Share code query
        ]
        mock_db_session.query.return_value.filter.return_value.all.return_value = [
            mock_own_doc
        ]
        
        accessible_docs = auth_service.get_accessible_documents(
            user_id=regular_user.user_id,
            share_codes=[share_code]
        )
        
        assert len(accessible_docs) == 2
        assert own_doc_id in accessible_docs
        assert shared_doc_id in accessible_docs
        
        # Verify usage tracking
        assert mock_share_code.usage_count == 1
        mock_db_session.commit.assert_called()
    
    def test_get_accessible_documents_with_nonexistent_user(
        self, auth_service, mock_db_session
    ):
        """Test that get_accessible_documents handles nonexistent user."""
        fake_user_id = uuid.uuid4()
        
        # Mock database query returning None
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        accessible_docs = auth_service.get_accessible_documents(user_id=fake_user_id)
        
        assert len(accessible_docs) == 0


class TestVerifyDocumentOwnership:
    """Tests for verify_document_ownership functionality."""
    
    def test_verify_ownership_returns_true_for_owner(
        self, auth_service, mock_db_session, regular_user, test_document
    ):
        """Test that verify_document_ownership returns True for document owner.
        
        Validates: Requirement 12.1
        """
        # Mock database query
        mock_db_session.query.return_value.filter.return_value.first.return_value = test_document
        
        is_owner = auth_service.verify_document_ownership(
            user_id=regular_user.user_id,
            document_id=test_document.document_id
        )
        
        assert is_owner is True
    
    def test_verify_ownership_returns_false_for_non_owner(
        self, auth_service, mock_db_session
    ):
        """Test that verify_document_ownership returns False for non-owner."""
        user_id = uuid.uuid4()
        document_id = uuid.uuid4()
        
        # Mock database query returning None (not owned)
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        is_owner = auth_service.verify_document_ownership(
            user_id=user_id,
            document_id=document_id
        )
        
        assert is_owner is False


class TestIsSuperuser:
    """Tests for is_superuser functionality."""
    
    def test_is_superuser_returns_true_for_superuser(
        self, auth_service, mock_db_session, superuser
    ):
        """Test that is_superuser returns True for superuser role.
        
        Validates: Requirements 3.1, 3.2
        """
        # Mock database query
        mock_db_session.query.return_value.filter.return_value.first.return_value = superuser
        
        result = auth_service.is_superuser(user_id=superuser.user_id)
        
        assert result is True
    
    def test_is_superuser_returns_false_for_regular_user(
        self, auth_service, mock_db_session, regular_user
    ):
        """Test that is_superuser returns False for regular user."""
        # Mock database query
        mock_db_session.query.return_value.filter.return_value.first.return_value = regular_user
        
        result = auth_service.is_superuser(user_id=regular_user.user_id)
        
        assert result is False
    
    def test_is_superuser_returns_false_for_nonexistent_user(
        self, auth_service, mock_db_session
    ):
        """Test that is_superuser returns False for nonexistent user."""
        fake_user_id = uuid.uuid4()
        
        # Mock database query returning None
        mock_db_session.query.return_value.filter.return_value.first.return_value = None
        
        result = auth_service.is_superuser(user_id=fake_user_id)
        
        assert result is False
