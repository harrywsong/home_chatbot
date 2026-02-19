"""Tests for share code endpoints.

Note: These tests require a PostgreSQL database to be running.
"""
import pytest
from fastapi.testclient import TestClient
from datetime import datetime
import uuid

from app.main import app
from app.database import Base, get_db, engine, SessionLocal
from app.models.user import User, UserRole
from app.models.document import Document, FileType, ProcessingStatus
from app.models.share_code import ShareCode
from app.services.auth_service import create_user_with_hashed_password


# Create test client
client = TestClient(app)


@pytest.fixture(scope="function")
def setup_test_data():
    """Create test users and documents before each test."""
    # Create all tables
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # Create test users
        user1 = db.query(User).filter(User.username == "shareuser1").first()
        if not user1:
            user1 = create_user_with_hashed_password(
                db=db,
                username="shareuser1",
                password="password123",
                role=UserRole.REGULAR_USER
            )
        
        user2 = db.query(User).filter(User.username == "shareuser2").first()
        if not user2:
            user2 = create_user_with_hashed_password(
                db=db,
                username="shareuser2",
                password="password123",
                role=UserRole.REGULAR_USER
            )
        
        # Create test document for user1
        test_doc = Document(
            document_id=uuid.uuid4(),
            owner_id=user1.user_id,
            file_name="test_document.pdf",
            file_type=FileType.PDF,
            upload_date=datetime.utcnow(),
            size=1024,
            status=ProcessingStatus.COMPLETED
        )
        db.add(test_doc)
        db.commit()
        db.refresh(test_doc)
        
        # Store IDs for tests
        test_data = {
            'user1_id': str(user1.user_id),
            'user2_id': str(user2.user_id),
            'document_id': str(test_doc.document_id)
        }
        
    finally:
        db.close()
    
    yield test_data
    
    # Clean up after test
    db = SessionLocal()
    try:
        # Delete share codes
        db.query(ShareCode).delete(synchronize_session=False)
        # Delete documents
        db.query(Document).filter(Document.file_name == "test_document.pdf").delete(synchronize_session=False)
        # Delete test users
        db.query(User).filter(User.username.in_(["shareuser1", "shareuser2"])).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def get_auth_token(username: str, password: str) -> str:
    """Helper function to get authentication token."""
    response = client.post(
        "/auth/login",
        json={"username": username, "password": password}
    )
    assert response.status_code == 200
    return response.json()["session_token"]


def test_create_share_code_success(setup_test_data):
    """Test successful share code creation."""
    token = get_auth_token("shareuser1", "password123")
    document_id = setup_test_data['document_id']
    
    response = client.post(
        "/share-codes",
        json={"document_id": document_id},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 201
    data = response.json()
    
    assert data["success"] is True
    assert "code" in data
    assert len(data["code"]) == 12  # Share code should be 12 characters
    assert data["document_id"] == document_id
    assert "expires_at" in data


def test_create_share_code_unauthorized(setup_test_data):
    """Test share code creation without authentication."""
    document_id = setup_test_data['document_id']
    
    response = client.post(
        "/share-codes",
        json={"document_id": document_id}
    )
    
    assert response.status_code == 403  # Forbidden without auth


def test_create_share_code_not_owner(setup_test_data):
    """Test share code creation by non-owner."""
    token = get_auth_token("shareuser2", "password123")
    document_id = setup_test_data['document_id']
    
    response = client.post(
        "/share-codes",
        json={"document_id": document_id},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403
    assert "permission denied" in response.json()["detail"].lower()


def test_get_share_codes_empty(setup_test_data):
    """Test getting share codes when none exist."""
    token = get_auth_token("shareuser1", "password123")
    
    response = client.get(
        "/share-codes",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert data["total_count"] == 0
    assert len(data["share_codes"]) == 0


def test_get_share_codes_with_codes(setup_test_data):
    """Test getting share codes after creating one."""
    token = get_auth_token("shareuser1", "password123")
    document_id = setup_test_data['document_id']
    
    # Create a share code first
    create_response = client.post(
        "/share-codes",
        json={"document_id": document_id},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert create_response.status_code == 201
    created_code = create_response.json()["code"]
    
    # Get share codes
    response = client.get(
        "/share-codes",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert data["total_count"] == 1
    assert len(data["share_codes"]) == 1
    
    share_code_info = data["share_codes"][0]
    assert share_code_info["code"] == created_code
    assert share_code_info["document_id"] == document_id
    assert share_code_info["document_name"] == "test_document.pdf"
    assert "expires_at" in share_code_info
    assert share_code_info["usage_count"] == 0


def test_delete_share_code_success(setup_test_data):
    """Test successful share code deletion."""
    token = get_auth_token("shareuser1", "password123")
    document_id = setup_test_data['document_id']
    
    # Create a share code first
    create_response = client.post(
        "/share-codes",
        json={"document_id": document_id},
        headers={"Authorization": f"Bearer {token}"}
    )
    assert create_response.status_code == 201
    code = create_response.json()["code"]
    
    # Delete the share code
    response = client.delete(
        f"/share-codes/{code}",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert "revoked" in data["message"].lower()


def test_delete_share_code_not_found(setup_test_data):
    """Test deleting non-existent share code."""
    token = get_auth_token("shareuser1", "password123")
    
    response = client.delete(
        "/share-codes/NONEXISTENT123",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 404


def test_delete_share_code_not_owner(setup_test_data):
    """Test deleting share code by non-owner."""
    token1 = get_auth_token("shareuser1", "password123")
    token2 = get_auth_token("shareuser2", "password123")
    document_id = setup_test_data['document_id']
    
    # User1 creates a share code
    create_response = client.post(
        "/share-codes",
        json={"document_id": document_id},
        headers={"Authorization": f"Bearer {token1}"}
    )
    assert create_response.status_code == 201
    code = create_response.json()["code"]
    
    # User2 tries to delete it
    response = client.delete(
        f"/share-codes/{code}",
        headers={"Authorization": f"Bearer {token2}"}
    )
    
    assert response.status_code == 403
    assert "permission denied" in response.json()["detail"].lower()


def test_create_share_code_invalid_document_id(setup_test_data):
    """Test share code creation with invalid document ID format."""
    token = get_auth_token("shareuser1", "password123")
    
    response = client.post(
        "/share-codes",
        json={"document_id": "invalid-uuid"},
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 400
    assert "invalid" in response.json()["detail"].lower()
