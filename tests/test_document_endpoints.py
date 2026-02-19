"""Tests for document endpoints.

Note: These tests require a PostgreSQL database to be running.
"""
import pytest
import io
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, get_db, engine
from app.models.user import User, UserRole
from app.models.document import Document
from app.services.auth_service import create_user_with_hashed_password


# Create test client
client = TestClient(app)


@pytest.fixture(scope="function")
def setup_database():
    """Create tables and test users before each test."""
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    # Create test users
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        # Check if test users already exist
        existing_user = db.query(User).filter(User.username == "testuser").first()
        if not existing_user:
            test_user = create_user_with_hashed_password(
                db=db,
                username="testuser",
                password="testpassword123",
                role=UserRole.REGULAR_USER
            )
        
        existing_admin = db.query(User).filter(User.username == "admin").first()
        if not existing_admin:
            test_superuser = create_user_with_hashed_password(
                db=db,
                username="admin",
                password="adminpassword123",
                role=UserRole.SUPERUSER
            )
    finally:
        db.close()
    
    yield
    
    # Clean up after test
    db = SessionLocal()
    try:
        # Delete test documents
        db.query(Document).delete(synchronize_session=False)
        # Delete test users
        db.query(User).filter(User.username.in_(["testuser", "admin"])).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def get_auth_token(username: str, password: str) -> str:
    """Helper function to get authentication token."""
    response = client.post(
        "/auth/login",
        json={"username": username, "password": password}
    )
    return response.json()["session_token"]


def test_upload_document_success(setup_database):
    """Test successful document upload."""
    token = get_auth_token("testuser", "testpassword123")
    
    # Create a simple text file
    file_content = b"This is a test document with some content."
    file = ("test.txt", io.BytesIO(file_content), "text/plain")
    
    # Mock Ollama client to avoid requiring actual service
    from unittest.mock import patch, Mock
    with patch('app.services.document_processing_service.OllamaClient') as mock_ollama:
        mock_client = Mock()
        mock_client.generate_embedding.return_value = [0.1] * 768
        mock_ollama.return_value = mock_client
        
        response = client.post(
            "/documents/upload",
            files={"file": file},
            headers={"Authorization": f"Bearer {token}"}
        )
    
    assert response.status_code == 201
    data = response.json()
    
    assert data["success"] is True
    assert "document_id" in data
    assert data["status"] in ["completed", "processing"]
    assert "message" in data


def test_upload_document_no_auth(setup_database):
    """Test document upload without authentication."""
    file_content = b"This is a test document."
    file = ("test.txt", io.BytesIO(file_content), "text/plain")
    
    response = client.post(
        "/documents/upload",
        files={"file": file}
    )
    
    assert response.status_code == 403  # No auth header


def test_upload_empty_file(setup_database):
    """Test uploading an empty file."""
    token = get_auth_token("testuser", "testpassword123")
    
    file = ("empty.txt", io.BytesIO(b""), "text/plain")
    
    response = client.post(
        "/documents/upload",
        files={"file": file},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    # Empty file should return 400 or 500 depending on where validation occurs
    assert response.status_code in [400, 500]
    assert "detail" in response.json()


def test_get_documents_list(setup_database):
    """Test getting list of user's documents."""
    token = get_auth_token("testuser", "testpassword123")
    
    # Upload a document first
    file_content = b"Test document content."
    file = ("test.txt", io.BytesIO(file_content), "text/plain")
    
    upload_response = client.post(
        "/documents/upload",
        files={"file": file},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert upload_response.status_code == 201
    
    # Get documents list
    response = client.get(
        "/documents",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert "documents" in data
    assert "total_count" in data
    assert data["total_count"] >= 1


def test_get_documents_no_auth(setup_database):
    """Test getting documents without authentication."""
    response = client.get("/documents")
    
    assert response.status_code == 403


def test_get_document_by_id(setup_database):
    """Test getting a specific document by ID."""
    token = get_auth_token("testuser", "testpassword123")
    
    # Upload a document first
    file_content = b"Test document content for retrieval."
    file = ("test.txt", io.BytesIO(file_content), "text/plain")
    
    upload_response = client.post(
        "/documents/upload",
        files={"file": file},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    document_id = upload_response.json()["document_id"]
    
    # Get document by ID
    response = client.get(
        f"/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert "document" in data
    assert data["document"]["document_id"] == document_id
    assert data["document"]["file_name"] == "test.txt"


def test_get_document_not_found(setup_database):
    """Test getting a non-existent document."""
    token = get_auth_token("testuser", "testpassword123")
    
    # Use a random UUID
    fake_id = "00000000-0000-0000-0000-000000000000"
    
    response = client.get(
        f"/documents/{fake_id}",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_document_invalid_id(setup_database):
    """Test getting a document with invalid ID format."""
    token = get_auth_token("testuser", "testpassword123")
    
    response = client.get(
        "/documents/invalid-id",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 400
    assert "Invalid document ID" in response.json()["detail"]


def test_user_isolation(setup_database):
    """Test that users can only see their own documents."""
    # Create two users and upload documents
    token1 = get_auth_token("testuser", "testpassword123")
    
    # User 1 uploads a document
    file1 = ("user1_doc.txt", io.BytesIO(b"User 1 document"), "text/plain")
    upload1 = client.post(
        "/documents/upload",
        files={"file": file1},
        headers={"Authorization": f"Bearer {token1}"}
    )
    doc1_id = upload1.json()["document_id"]
    
    # Create second user
    from app.database import SessionLocal
    db = SessionLocal()
    try:
        existing_user2 = db.query(User).filter(User.username == "testuser2").first()
        if not existing_user2:
            create_user_with_hashed_password(
                db=db,
                username="testuser2",
                password="testpassword456",
                role=UserRole.REGULAR_USER
            )
    finally:
        db.close()
    
    token2 = get_auth_token("testuser2", "testpassword456")
    
    # User 2 tries to access User 1's document
    response = client.get(
        f"/documents/{doc1_id}",
        headers={"Authorization": f"Bearer {token2}"}
    )
    
    assert response.status_code == 403
    assert "Access denied" in response.json()["detail"]
    
    # Clean up user 2
    db = SessionLocal()
    try:
        db.query(User).filter(User.username == "testuser2").delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_superuser_sees_all_documents(setup_database):
    """Test that superusers can see all documents."""
    # Regular user uploads a document
    user_token = get_auth_token("testuser", "testpassword123")
    file = ("user_doc.txt", io.BytesIO(b"User document"), "text/plain")
    client.post(
        "/documents/upload",
        files={"file": file},
        headers={"Authorization": f"Bearer {user_token}"}
    )
    
    # Superuser gets all documents
    admin_token = get_auth_token("admin", "adminpassword123")
    response = client.get(
        "/documents",
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Superuser should see at least the user's document
    assert data["total_count"] >= 1
