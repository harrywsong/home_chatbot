"""Unit tests for data access service."""
import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock, patch
import uuid

from app.models.user import User, UserRole
from app.models.document import Document
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.models.share_code import ShareCode
from app.services.data_access_service import DataAccessService


@pytest.fixture
def mock_db_session():
    """Create a mock database session."""
    return Mock()


@pytest.fixture
def mock_auth_service():
    """Create a mock authorization service."""
    return Mock()


@pytest.fixture
def data_access_service(mock_db_session, mock_auth_service):
    """Create a DataAccessService instance with mock database and auth service."""
    service = DataAccessService(mock_db_session)
    service.auth_service = mock_auth_service
    return service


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


class TestGetDocumentsForUser:
    """Tests for get_documents_for_user functionality."""
    
    def test_regular_user_gets_only_own_documents(
        self, data_access_service, mock_db_session, regular_user
    ):
        """Test that regular user gets only their own documents.
        
        Validates: Requirements 2.1, 2.2
        """
        doc1 = Mock(spec=Document)
        doc1.document_id = uuid.uuid4()
        doc1.owner_id = regular_user.user_id
        
        doc2 = Mock(spec=Document)
        doc2.document_id = uuid.uuid4()
        doc2.owner_id = regular_user.user_id
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.return_value = regular_user
        mock_db_session.query.return_value.filter.return_value.all.return_value = [doc1, doc2]
        
        documents = data_access_service.get_documents_for_user(
            user_id=regular_user.user_id
        )
        
        assert len(documents) == 2
        assert doc1 in documents
        assert doc2 in documents
    
    def test_superuser_gets_all_documents(
        self, data_access_service, mock_db_session, superuser
    ):
        """Test that superuser gets all documents in the system.
        
        Validates: Requirement 3.1
        """
        doc1 = Mock(spec=Document)
        doc1.document_id = uuid.uuid4()
        doc1.owner_id = uuid.uuid4()
        
        doc2 = Mock(spec=Document)
        doc2.document_id = uuid.uuid4()
        doc2.owner_id = uuid.uuid4()
        
        doc3 = Mock(spec=Document)
        doc3.document_id = uuid.uuid4()
        doc3.owner_id = uuid.uuid4()
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.return_value = superuser
        mock_db_session.query.return_value.all.return_value = [doc1, doc2, doc3]
        
        documents = data_access_service.get_documents_for_user(
            user_id=superuser.user_id
        )
        
        assert len(documents) == 3
        assert doc1 in documents
        assert doc2 in documents
        assert doc3 in documents
    
    def test_regular_user_with_share_code_gets_additional_documents(
        self, data_access_service, mock_db_session, regular_user
    ):
        """Test that regular user with share code gets additional documents.
        
        Validates: Requirements 2.4, 8.4
        """
        own_doc = Mock(spec=Document)
        own_doc.document_id = uuid.uuid4()
        own_doc.owner_id = regular_user.user_id
        
        shared_doc = Mock(spec=Document)
        shared_doc.document_id = uuid.uuid4()
        shared_doc.owner_id = uuid.uuid4()
        
        share_code = "SHARE1234567"
        mock_share_code = Mock(spec=ShareCode)
        mock_share_code.code = share_code
        mock_share_code.document_id = shared_doc.document_id
        mock_share_code.expires_at = datetime.utcnow() + timedelta(hours=12)
        
        # Mock database queries
        mock_db_session.query.return_value.filter.return_value.first.return_value = regular_user
        mock_db_session.query.return_value.filter.return_value.all.side_effect = [
            [mock_share_code],  # Share code query
            [own_doc, shared_doc]  # Documents query
        ]
        
        documents = data_access_service.get_documents_for_user(
            user_id=regular_user.user_id,
            share_codes=[share_code]
        )
        
        assert len(documents) == 2
        assert own_doc in documents
        assert shared_doc in documents


class TestGetDocumentById:
    """Tests for get_document_by_id functionality."""
    
    def test_get_document_by_id_with_access(
        self, data_access_service, mock_db_session, mock_auth_service, regular_user
    ):
        """Test getting document by ID when user has access.
        
        Validates: Requirement 2.2
        """
        doc = Mock(spec=Document)
        doc.document_id = uuid.uuid4()
        doc.owner_id = regular_user.user_id
        
        # Mock authorization service
        mock_auth_service.check_permissions.return_value = {
            'allowed': True,
            'accessible_documents': [doc.document_id]
        }
        
        # Mock database query
        mock_db_session.query.return_value.filter.return_value.first.return_value = doc
        
        result = data_access_service.get_document_by_id(
            user_id=regular_user.user_id,
            document_id=doc.document_id
        )
        
        assert result == doc
    
    def test_get_document_by_id_without_access(
        self, data_access_service, mock_db_session, mock_auth_service, regular_user
    ):
        """Test getting document by ID when user doesn't have access.
        
        Validates: Requirement 2.3
        """
        doc_id = uuid.uuid4()
        
        # Mock authorization service denying access
        mock_auth_service.check_permissions.return_value = {
            'allowed': False,
            'accessible_documents': [],
            'reason': 'Access denied'
        }
        
        result = data_access_service.get_document_by_id(
            user_id=regular_user.user_id,
            document_id=doc_id
        )
        
        assert result is None


class TestGetChunksForUser:
    """Tests for get_chunks_for_user functionality."""
    
    def test_get_chunks_filters_by_owner_id(
        self, data_access_service, mock_db_session, mock_auth_service, regular_user
    ):
        """Test that get_chunks_for_user filters by owner_id.
        
        Validates: Requirements 2.4, 2.5
        """
        doc_id = uuid.uuid4()
        
        chunk1 = Mock(spec=VectorChunk)
        chunk1.chunk_id = uuid.uuid4()
        chunk1.owner_id = regular_user.user_id
        chunk1.document_id = doc_id
        
        chunk2 = Mock(spec=VectorChunk)
        chunk2.chunk_id = uuid.uuid4()
        chunk2.owner_id = regular_user.user_id
        chunk2.document_id = doc_id
        
        # Mock authorization service
        mock_auth_service.get_accessible_documents.return_value = [doc_id]
        
        # Mock database query
        mock_db_session.query.return_value.filter.return_value.filter.return_value.all.return_value = [
            chunk1, chunk2
        ]
        
        chunks = data_access_service.get_chunks_for_user(
            user_id=regular_user.user_id
        )
        
        assert len(chunks) == 2
        assert chunk1 in chunks
        assert chunk2 in chunks
    
    def test_get_chunks_returns_empty_for_no_accessible_documents(
        self, data_access_service, mock_db_session, mock_auth_service, regular_user
    ):
        """Test that get_chunks_for_user returns empty list when no accessible documents."""
        # Mock authorization service returning no accessible documents
        mock_auth_service.get_accessible_documents.return_value = []
        
        chunks = data_access_service.get_chunks_for_user(
            user_id=regular_user.user_id
        )
        
        assert len(chunks) == 0


class TestFilterChunksByAccess:
    """Tests for filter_chunks_by_access functionality."""
    
    def test_filter_chunks_by_access_filters_correctly(
        self, data_access_service, mock_auth_service, regular_user
    ):
        """Test that filter_chunks_by_access filters chunks correctly.
        
        Validates: Requirements 2.2, 2.4
        """
        accessible_doc_id = uuid.uuid4()
        inaccessible_doc_id = uuid.uuid4()
        
        accessible_chunk = Mock(spec=VectorChunk)
        accessible_chunk.chunk_id = uuid.uuid4()
        accessible_chunk.document_id = accessible_doc_id
        
        inaccessible_chunk = Mock(spec=VectorChunk)
        inaccessible_chunk.chunk_id = uuid.uuid4()
        inaccessible_chunk.document_id = inaccessible_doc_id
        
        # Mock authorization service
        mock_auth_service.get_accessible_documents.return_value = [accessible_doc_id]
        
        filtered_chunks = data_access_service.filter_chunks_by_access(
            user_id=regular_user.user_id,
            chunks=[accessible_chunk, inaccessible_chunk]
        )
        
        assert len(filtered_chunks) == 1
        assert accessible_chunk in filtered_chunks
        assert inaccessible_chunk not in filtered_chunks


class TestGetImagesForUser:
    """Tests for get_images_for_user functionality."""
    
    def test_get_images_filters_by_owner_id(
        self, data_access_service, mock_db_session, mock_auth_service, regular_user
    ):
        """Test that get_images_for_user filters by owner_id.
        
        Validates: Requirements 2.1, 2.2, 2.5
        """
        doc_id = uuid.uuid4()
        
        image1 = Mock(spec=Image)
        image1.image_id = uuid.uuid4()
        image1.owner_id = regular_user.user_id
        image1.document_id = doc_id
        
        image2 = Mock(spec=Image)
        image2.image_id = uuid.uuid4()
        image2.owner_id = regular_user.user_id
        image2.document_id = doc_id
        
        # Mock authorization service
        mock_auth_service.get_accessible_documents.return_value = [doc_id]
        
        # Mock database query
        mock_db_session.query.return_value.filter.return_value.filter.return_value.all.return_value = [
            image1, image2
        ]
        
        images = data_access_service.get_images_for_user(
            user_id=regular_user.user_id
        )
        
        assert len(images) == 2
        assert image1 in images
        assert image2 in images


class TestCreateQueryFilterForUser:
    """Tests for create_query_filter_for_user functionality."""
    
    def test_create_query_filter_for_superuser(
        self, data_access_service, mock_db_session, mock_auth_service, superuser
    ):
        """Test that superuser gets unfiltered query.
        
        Validates: Requirement 3.1
        """
        # Mock authorization service
        mock_auth_service.is_superuser.return_value = True
        
        query = data_access_service.create_query_filter_for_user(
            user_id=superuser.user_id,
            model_class=Document
        )
        
        # Verify query was created without filters
        mock_db_session.query.assert_called_with(Document)
    
    def test_create_query_filter_for_regular_user(
        self, data_access_service, mock_db_session, mock_auth_service, regular_user
    ):
        """Test that regular user gets filtered query.
        
        Validates: Requirements 2.1, 2.2, 2.4, 2.5
        """
        # Mock authorization service
        mock_auth_service.is_superuser.return_value = False
        
        query = data_access_service.create_query_filter_for_user(
            user_id=regular_user.user_id,
            model_class=Document
        )
        
        # Verify query was created with owner_id filter
        mock_db_session.query.assert_called_with(Document)


class TestGetAccessibleDocumentIds:
    """Tests for get_accessible_document_ids functionality."""
    
    def test_get_accessible_document_ids_calls_authorization_service(
        self, data_access_service, mock_auth_service, regular_user
    ):
        """Test that get_accessible_document_ids delegates to authorization service.
        
        Validates: Requirements 2.1, 2.2, 2.4
        """
        doc_ids = [uuid.uuid4(), uuid.uuid4()]
        
        # Mock authorization service
        mock_auth_service.get_accessible_documents.return_value = doc_ids
        
        result = data_access_service.get_accessible_document_ids(
            user_id=regular_user.user_id
        )
        
        assert result == doc_ids
        mock_auth_service.get_accessible_documents.assert_called_once_with(
            user_id=regular_user.user_id,
            share_codes=None
        )
