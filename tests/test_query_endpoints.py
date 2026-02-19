"""Tests for query endpoints."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, patch
import uuid

from app.main import app
from app.database import Base, engine, SessionLocal
from app.models.user import User, UserRole
from app.models.document import Document, ProcessingStatus, FileType
from app.models.chunk import VectorChunk
from app.services.auth_service import create_user_with_hashed_password


client = TestClient(app)


@pytest.fixture(scope="function")
def setup_database():
    """Create tables and test data before each test."""
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    # Create test user and data
    db = SessionLocal()
    try:
        # Check if test user already exists
        existing_user = db.query(User).filter(User.username == "queryuser").first()
        if not existing_user:
            test_user = create_user_with_hashed_password(
                db=db,
                username="queryuser",
                password="querypass123",
                role=UserRole.REGULAR_USER
            )
        else:
            test_user = existing_user
        
        # Create test document
        test_doc = Document(
            owner_id=test_user.user_id,
            file_name="test.pdf",
            file_type=FileType.PDF,
            size=1024,
            status=ProcessingStatus.COMPLETED
        )
        db.add(test_doc)
        db.commit()
        db.refresh(test_doc)
        
        # Create test chunks
        for i in range(3):
            chunk = VectorChunk(
                document_id=test_doc.document_id,
                owner_id=test_user.user_id,
                content=f"Test content chunk {i}",
                embedding=[0.1] * 768,
                page_number=1,
                position=i
            )
            db.add(chunk)
        db.commit()
        
    finally:
        db.close()
    
    yield
    
    # Clean up after test
    db = SessionLocal()
    try:
        # Delete test data
        db.query(VectorChunk).filter(
            VectorChunk.owner_id.in_(
                db.query(User.user_id).filter(User.username == "queryuser")
            )
        ).delete(synchronize_session=False)
        
        db.query(Document).filter(
            Document.owner_id.in_(
                db.query(User.user_id).filter(User.username == "queryuser")
            )
        ).delete(synchronize_session=False)
        
        db.query(User).filter(User.username == "queryuser").delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def get_auth_token():
    """Get authentication token for test user."""
    response = client.post(
        "/auth/login",
        json={
            "username": "queryuser",
            "password": "querypass123"
        }
    )
    return response.json()["session_token"]


def test_query_endpoint_success(setup_database):
    """Test successful query execution.
    
    Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7
    """
    auth_token = get_auth_token()
    
    with patch('app.services.rag_query_service.OllamaClient') as mock_ollama:
        # Mock Ollama responses
        mock_client = Mock()
        mock_client.generate_embedding.return_value = [0.1] * 768
        mock_client.generate_response.return_value = "This is a test answer."
        mock_ollama.return_value = mock_client
        
        # Make query request
        response = client.post(
            "/query",
            json={
                "question": "What is in the document?",
                "share_code": None,
                "max_results": 50
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data['success'] is True
        assert 'answer' in data
        assert isinstance(data['answer'], str)
        assert len(data['answer']) > 0
        assert 'sources' in data
        assert isinstance(data['sources'], list)
        assert 'confidence' in data
        assert 0.0 <= data['confidence'] <= 1.0
        assert 'processing_time' in data
        assert data['processing_time'] > 0


def test_query_endpoint_empty_question(setup_database):
    """Test query with empty question returns error.
    
    Validates: Input validation
    """
    auth_token = get_auth_token()
    
    response = client.post(
        "/query",
        json={
            "question": "",
            "share_code": None
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    
    # FastAPI returns 422 for validation errors
    assert response.status_code == 422
    assert 'detail' in response.json()


def test_query_endpoint_no_authentication():
    """Test query without authentication returns 403.
    
    Validates: Requirement 1.3
    """
    response = client.post(
        "/query",
        json={
            "question": "What is in the document?"
        }
    )
    
    assert response.status_code == 403


def test_query_endpoint_with_share_code(setup_database):
    """Test query with valid share code.
    
    Validates: Requirements 8.4, 7.3
    """
    from app.models.share_code import ShareCode
    from datetime import datetime, timedelta
    
    auth_token = get_auth_token()
    
    # Get user and document IDs
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "queryuser").first()
        document = db.query(Document).filter(Document.owner_id == user.user_id).first()
        
        # Create a share code
        share_code = ShareCode(
            code="ABC123DEF456",
            document_id=document.document_id,
            owner_id=user.user_id,
            expires_at=datetime.utcnow() + timedelta(days=1)
        )
        db.add(share_code)
        db.commit()
    finally:
        db.close()
    
    with patch('app.services.rag_query_service.OllamaClient') as mock_ollama:
        # Mock Ollama responses
        mock_client = Mock()
        mock_client.generate_embedding.return_value = [0.1] * 768
        mock_client.generate_response.return_value = "Answer with share code."
        mock_ollama.return_value = mock_client
        
        # Make query request with share code
        response = client.post(
            "/query",
            json={
                "question": "What is in the shared document?",
                "share_code": "ABC123DEF456"
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True


def test_query_endpoint_no_documents():
    """Test query when user has no documents.
    
    Validates: Graceful handling of empty document set
    """
    # Create a user with no documents
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == "emptyuser").first()
        if not existing:
            empty_user = create_user_with_hashed_password(
                db=db,
                username="emptyuser",
                password="emptypass123",
                role=UserRole.REGULAR_USER
            )
    finally:
        db.close()
    
    # Login as empty user
    login_response = client.post(
        "/auth/login",
        json={
            "username": "emptyuser",
            "password": "emptypass123"
        }
    )
    auth_token = login_response.json()["session_token"]
    
    with patch('app.services.rag_query_service.OllamaClient') as mock_ollama:
        mock_client = Mock()
        mock_ollama.return_value = mock_client
        
        response = client.post(
            "/query",
            json={
                "question": "What is in my documents?"
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert data['success'] is True
        assert "don't have access to any documents" in data['answer'].lower()
        assert len(data['sources']) == 0
        assert data['confidence'] == 0.0
    
    # Cleanup
    db = SessionLocal()
    try:
        db.query(User).filter(User.username == "emptyuser").delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_query_endpoint_ollama_unavailable(setup_database):
    """Test query when Ollama service is unavailable.
    
    Validates: Requirement 13.2
    """
    from app.services.ollama_client import OllamaServiceUnavailableError
    
    auth_token = get_auth_token()
    
    with patch('app.services.rag_query_service.OllamaClient') as mock_ollama:
        # Mock Ollama service unavailable
        mock_client = Mock()
        mock_client.generate_embedding.side_effect = OllamaServiceUnavailableError("Service down")
        mock_ollama.return_value = mock_client
        
        response = client.post(
            "/query",
            json={
                "question": "What is in the document?"
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 503
        assert 'AI service unavailable' in response.json()['detail']


def test_query_endpoint_max_results_parameter(setup_database):
    """Test query with custom max_results parameter.
    
    Validates: Requirement 16.1
    """
    auth_token = get_auth_token()
    
    with patch('app.services.rag_query_service.OllamaClient') as mock_ollama:
        mock_client = Mock()
        mock_client.generate_embedding.return_value = [0.1] * 768
        mock_client.generate_response.return_value = "Answer"
        mock_ollama.return_value = mock_client
        
        response = client.post(
            "/query",
            json={
                "question": "Test question",
                "max_results": 10
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data['success'] is True


def test_query_endpoint_returns_sources(setup_database):
    """Test that query returns source citations.
    
    Validates: Requirement 7.6
    """
    auth_token = get_auth_token()
    
    with patch('app.services.rag_query_service.OllamaClient') as mock_ollama:
        mock_client = Mock()
        mock_client.generate_embedding.return_value = [0.1] * 768
        mock_client.generate_response.return_value = "Answer with sources"
        mock_ollama.return_value = mock_client
        
        response = client.post(
            "/query",
            json={
                "question": "What is in the document?"
            },
            headers={"Authorization": f"Bearer {auth_token}"}
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert 'sources' in data
        if len(data['sources']) > 0:
            source = data['sources'][0]
            assert 'document_id' in source
            assert 'document_name' in source
            assert 'excerpt' in source


def test_query_endpoint_invalid_share_code_format(setup_database):
    """Test query with invalid share code format.
    
    Validates: Share code format validation
    """
    auth_token = get_auth_token()
    
    response = client.post(
        "/query",
        json={
            "question": "Test question",
            "share_code": "INVALID"  # Too short
        },
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    
    # Should return 422 for validation error
    assert response.status_code == 422
