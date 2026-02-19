"""Unit tests for RAG query service."""
import pytest
from unittest.mock import Mock, MagicMock, patch
import uuid
from datetime import datetime

from app.models.user import User, UserRole
from app.models.document import Document, FileType, ProcessingStatus
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.services.rag_query_service import RAGQueryService
from app.services.ollama_client import OllamaServiceUnavailableError


@pytest.fixture
def mock_db_session():
    """Create a mock database session."""
    return Mock()


@pytest.fixture
def mock_ollama_client():
    """Create a mock Ollama client."""
    client = Mock()
    client.generate_embedding.return_value = [0.1] * 768  # Mock 768-dim embedding
    client.generate_response.return_value = "This is a test answer."
    return client


@pytest.fixture
def rag_service(mock_db_session, mock_ollama_client):
    """Create a RAGQueryService instance with mocks."""
    return RAGQueryService(mock_db_session, mock_ollama_client)


@pytest.fixture
def regular_user():
    """Create a mock regular user."""
    user = Mock(spec=User)
    user.user_id = uuid.uuid4()
    user.username = "test_user"
    user.role = UserRole.REGULAR_USER
    return user


@pytest.fixture
def test_document(regular_user):
    """Create a mock document."""
    doc = Mock(spec=Document)
    doc.document_id = uuid.uuid4()
    doc.owner_id = regular_user.user_id
    doc.file_name = "test_document.pdf"
    doc.file_type = FileType.PDF
    doc.status = ProcessingStatus.COMPLETED
    return doc


@pytest.fixture
def test_chunk(test_document, regular_user):
    """Create a mock vector chunk."""
    chunk = Mock(spec=VectorChunk)
    chunk.chunk_id = uuid.uuid4()
    chunk.document_id = test_document.document_id
    chunk.owner_id = regular_user.user_id
    chunk.content = "This is test content about machine learning."
    chunk.embedding = [0.1] * 768
    chunk.position = 0
    chunk.page_number = 1
    chunk.image_references = []
    return chunk


class TestGenerateQueryEmbedding:
    """Tests for generate_query_embedding functionality."""
    
    def test_generate_embedding_success(self, rag_service, mock_ollama_client):
        """Test successful embedding generation.
        
        Validates: Requirement 7.1
        """
        question = "What is machine learning?"
        
        embedding = rag_service.generate_query_embedding(question)
        
        assert embedding is not None
        assert len(embedding) == 768
        mock_ollama_client.generate_embedding.assert_called_once_with(question)
    
    def test_generate_embedding_empty_text(self, rag_service):
        """Test that empty text raises ValueError.
        
        Validates: Requirement 7.1
        """
        with pytest.raises(ValueError, match="Text cannot be empty"):
            rag_service.generate_query_embedding("")
    
    def test_generate_embedding_ollama_unavailable(self, rag_service, mock_ollama_client):
        """Test handling of Ollama service unavailability.
        
        Validates: Requirement 13.2
        """
        mock_ollama_client.generate_embedding.side_effect = OllamaServiceUnavailableError(
            "Service unavailable"
        )
        
        with pytest.raises(OllamaServiceUnavailableError):
            rag_service.generate_query_embedding("test question")


class TestRetrieveRelevantChunks:
    """Tests for retrieve_relevant_chunks functionality."""
    
    def test_retrieve_chunks_with_access(
        self, rag_service, mock_db_session, regular_user, test_document, test_chunk
    ):
        """Test retrieving chunks with proper access control.
        
        Validates: Requirements 7.2, 7.3
        """
        embedding = [0.1] * 768
        accessible_doc_ids = [test_document.document_id]
        
        # Mock database query chain
        mock_query = Mock()
        mock_query.filter.return_value = mock_query
        mock_query.order_by.return_value = mock_query
        mock_query.limit.return_value = mock_query
        mock_query.all.return_value = [test_chunk]
        
        mock_db_session.query.return_value = mock_query
        
        chunks = rag_service.retrieve_relevant_chunks(
            user_id=regular_user.user_id,
            embedding=embedding,
            accessible_doc_ids=accessible_doc_ids,
            limit=50
        )
        
        assert len(chunks) == 1
        assert chunks[0].chunk_id == test_chunk.chunk_id
    
    def test_retrieve_chunks_no_accessible_docs(self, rag_service, regular_user):
        """Test retrieving chunks when user has no accessible documents.
        
        Validates: Requirements 2.2, 7.3
        """
        embedding = [0.1] * 768
        accessible_doc_ids = []
        
        chunks = rag_service.retrieve_relevant_chunks(
            user_id=regular_user.user_id,
            embedding=embedding,
            accessible_doc_ids=accessible_doc_ids,
            limit=50
        )
        
        assert len(chunks) == 0


class TestBuildContext:
    """Tests for build_context functionality."""
    
    def test_build_context_with_chunks(
        self, rag_service, mock_db_session, test_document, test_chunk
    ):
        """Test building context from chunks.
        
        Validates: Requirement 7.4
        """
        # Mock document query
        mock_db_session.query.return_value.filter.return_value.first.return_value = test_document
        
        context, sources = rag_service.build_context([test_chunk])
        
        assert context is not None
        assert len(context) > 0
        assert test_document.file_name in context
        assert test_chunk.content in context
        assert len(sources) == 1
        assert sources[0]['document_name'] == test_document.file_name
    
    def test_build_context_with_images(
        self, rag_service, mock_db_session, test_document, test_chunk
    ):
        """Test building context with image descriptions.
        
        Validates: Requirements 7.4, 7.6
        """
        # Create mock image
        image_id = uuid.uuid4()
        test_chunk.image_references = [str(image_id)]
        
        mock_image = Mock(spec=Image)
        mock_image.image_id = image_id
        mock_image.description = "A chart showing data trends"
        mock_image.ocr_text = "Sales: $1000"
        
        # Mock database queries
        def mock_query_side_effect(*args):
            if args[0] == Document:
                mock_q = Mock()
                mock_q.filter.return_value.first.return_value = test_document
                return mock_q
            elif args[0] == Image:
                mock_q = Mock()
                mock_q.filter.return_value.first.return_value = mock_image
                return mock_q
        
        mock_db_session.query.side_effect = mock_query_side_effect
        
        context, sources = rag_service.build_context([test_chunk])
        
        assert mock_image.description in context
        assert mock_image.ocr_text in context
        assert len(sources) == 1


class TestGenerateResponse:
    """Tests for generate_response functionality."""
    
    def test_generate_response_success(self, rag_service, mock_ollama_client):
        """Test successful response generation.
        
        Validates: Requirement 7.5
        """
        question = "What is machine learning?"
        context = "Machine learning is a subset of AI."
        
        answer = rag_service.generate_response(question, context)
        
        assert answer is not None
        assert len(answer) > 0
        mock_ollama_client.generate_response.assert_called_once()


class TestCalculateConfidence:
    """Tests for calculate_confidence functionality."""
    
    def test_confidence_with_many_chunks(self, rag_service, test_chunk):
        """Test confidence calculation with many chunks.
        
        Validates: Requirement 7.7
        """
        chunks = [test_chunk] * 5
        
        confidence = rag_service.calculate_confidence(chunks)
        
        assert confidence == 0.9
    
    def test_confidence_with_few_chunks(self, rag_service, test_chunk):
        """Test confidence calculation with few chunks.
        
        Validates: Requirement 7.7
        """
        chunks = [test_chunk] * 3
        
        confidence = rag_service.calculate_confidence(chunks)
        
        assert confidence == 0.7
    
    def test_confidence_with_one_chunk(self, rag_service, test_chunk):
        """Test confidence calculation with one chunk.
        
        Validates: Requirement 7.7
        """
        chunks = [test_chunk]
        
        confidence = rag_service.calculate_confidence(chunks)
        
        assert confidence == 0.5
    
    def test_confidence_with_no_chunks(self, rag_service):
        """Test confidence calculation with no chunks.
        
        Validates: Requirement 7.7
        """
        chunks = []
        
        confidence = rag_service.calculate_confidence(chunks)
        
        assert confidence == 0.0


class TestQuery:
    """Tests for the main query functionality."""
    
    def test_query_empty_question(self, rag_service, regular_user):
        """Test that empty question raises ValueError.
        
        Validates: Requirement 7.1
        """
        with pytest.raises(ValueError, match="Question cannot be empty"):
            rag_service.query(regular_user.user_id, "")
    
    def test_query_no_accessible_documents(
        self, rag_service, mock_db_session, regular_user
    ):
        """Test query when user has no accessible documents.
        
        Validates: Requirements 2.2, 7.3
        """
        # Mock authorization service to return no accessible docs
        with patch.object(rag_service.data_access_service, 'get_accessible_document_ids') as mock_get_docs:
            mock_get_docs.return_value = []
            
            # Mock audit log
            mock_db_session.add = Mock()
            mock_db_session.commit = Mock()
            
            result = rag_service.query(regular_user.user_id, "What is machine learning?")
            
            assert result['answer'] == "I don't have access to any documents to answer your question."
            assert result['sources'] == []
            assert result['confidence'] == 0.0
            assert 'processing_time' in result
    
    def test_query_success_with_results(
        self, rag_service, mock_db_session, regular_user, test_document, test_chunk
    ):
        """Test successful query with results.
        
        Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7
        """
        # Mock data access service
        with patch.object(rag_service.data_access_service, 'get_accessible_document_ids') as mock_get_docs:
            mock_get_docs.return_value = [test_document.document_id]
            
            # Mock database query for chunks
            mock_query = Mock()
            mock_query.filter.return_value = mock_query
            mock_query.order_by.return_value = mock_query
            mock_query.limit.return_value = mock_query
            mock_query.all.return_value = [test_chunk]
            
            # Mock document query for context building
            def mock_query_side_effect(*args):
                if args[0] == VectorChunk:
                    return mock_query
                elif args[0] == Document:
                    mock_doc_query = Mock()
                    mock_doc_query.filter.return_value.first.return_value = test_document
                    return mock_doc_query
            
            mock_db_session.query.side_effect = mock_query_side_effect
            
            # Mock audit log
            mock_db_session.add = Mock()
            mock_db_session.commit = Mock()
            
            result = rag_service.query(regular_user.user_id, "What is machine learning?")
            
            assert result['answer'] is not None
            assert len(result['answer']) > 0
            assert len(result['sources']) > 0
            assert result['confidence'] > 0.0
            assert 'processing_time' in result
