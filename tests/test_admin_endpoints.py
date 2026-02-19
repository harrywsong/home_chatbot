"""Tests for admin endpoints.

Note: These tests require a PostgreSQL database to be running.
The User model uses PostgreSQL-specific UUID types.
"""
import pytest
from fastapi.testclient import TestClient
from datetime import datetime

from app.main import app
from app.database import Base, get_db, engine
from app.models.user import User, UserRole
from app.models.document import Document, FileType, ProcessingStatus
from app.models.audit_log import AuditLog, AuditAction
from app.models.share_code import ShareCode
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
        # Clean up any existing test data
        db.query(User).filter(User.username.in_(["testuser", "admin", "newuser"])).delete(synchronize_session=False)
        db.commit()
        
        # Create test regular user
        test_user = create_user_with_hashed_password(
            db=db,
            username="testuser",
            password="testpassword123",
            role=UserRole.REGULAR_USER
        )
        
        # Create test superuser
        test_superuser = create_user_with_hashed_password(
            db=db,
            username="admin",
            password="adminpassword123",
            role=UserRole.SUPERUSER
        )
        
        # Store IDs before closing session
        regular_user_id = str(test_user.user_id)
        superuser_id = str(test_superuser.user_id)
        
        db.commit()
        
    finally:
        db.close()
    
    yield {
        'regular_user_id': regular_user_id,
        'superuser_id': superuser_id
    }
    
    # Clean up test data after test
    db = SessionLocal()
    try:
        db.query(User).filter(User.username.in_(["testuser", "admin", "newuser", "usertodelete"])).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def get_superuser_token(setup_database):
    """Helper function to get superuser authentication token."""
    response = client.post(
        "/auth/login",
        json={
            "username": "admin",
            "password": "adminpassword123"
        }
    )
    assert response.status_code == 200
    return response.json()["session_token"]


def get_regular_user_token(setup_database):
    """Helper function to get regular user authentication token."""
    response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "testpassword123"
        }
    )
    assert response.status_code == 200
    return response.json()["session_token"]


# Test GET /admin/users

def test_get_all_users_success(setup_database):
    """Test getting all users as superuser."""
    token = get_superuser_token(setup_database)
    
    response = client.get(
        "/admin/users",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert isinstance(data, list)
    assert len(data) >= 2  # At least testuser and admin
    
    # Check user structure
    user = data[0]
    assert "user_id" in user
    assert "username" in user
    assert "role" in user
    assert "document_count" in user


def test_get_all_users_forbidden_regular_user(setup_database):
    """Test that regular users cannot access GET /admin/users."""
    token = get_regular_user_token(setup_database)
    
    response = client.get(
        "/admin/users",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403
    assert "Superuser access required" in response.json()["detail"]


def test_get_all_users_unauthorized(setup_database):
    """Test that unauthenticated requests are rejected."""
    response = client.get("/admin/users")
    
    assert response.status_code == 403


# Test POST /admin/users

def test_create_user_success(setup_database):
    """Test creating a new user as superuser."""
    token = get_superuser_token(setup_database)
    
    response = client.post(
        "/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "newuser",
            "password": "newpassword123",
            "role": "regular_user"
        }
    )
    
    assert response.status_code == 201
    data = response.json()
    
    assert data["username"] == "newuser"
    assert data["role"] == "regular_user"
    assert "user_id" in data
    assert "created_at" in data


def test_create_user_invalid_username(setup_database):
    """Test creating user with invalid username."""
    token = get_superuser_token(setup_database)
    
    # Username too short - FastAPI validation returns 422
    response = client.post(
        "/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "ab",
            "password": "password123",
            "role": "regular_user"
        }
    )
    
    # FastAPI validation returns 422 for request validation errors
    assert response.status_code == 422


def test_create_user_duplicate_username(setup_database):
    """Test creating user with existing username."""
    token = get_superuser_token(setup_database)
    
    response = client.post(
        "/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "testuser",  # Already exists
            "password": "password123",
            "role": "regular_user"
        }
    )
    
    assert response.status_code == 400
    assert "already exists" in response.json()["detail"]


def test_create_user_forbidden_regular_user(setup_database):
    """Test that regular users cannot create users."""
    token = get_regular_user_token(setup_database)
    
    response = client.post(
        "/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "newuser2",
            "password": "password123",
            "role": "regular_user"
        }
    )
    
    assert response.status_code == 403


# Test DELETE /admin/users/{userId}

def test_delete_user_success(setup_database):
    """Test deleting a user as superuser."""
    token = get_superuser_token(setup_database)
    
    # First create a user to delete
    create_response = client.post(
        "/admin/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "username": "usertodelete",
            "password": "password123",
            "role": "regular_user"
        }
    )
    assert create_response.status_code == 201
    user_id = create_response.json()["user_id"]
    
    # Now delete the user
    response = client.delete(
        f"/admin/users/{user_id}",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["user_id"] == user_id
    assert data["username"] == "usertodelete"
    assert "documents_deleted" in data
    assert "chunks_deleted" in data


def test_delete_user_not_found(setup_database):
    """Test deleting non-existent user."""
    token = get_superuser_token(setup_database)
    
    response = client.delete(
        "/admin/users/00000000-0000-0000-0000-000000000000",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 400
    assert "not found" in response.json()["detail"]


def test_delete_user_forbidden_regular_user(setup_database):
    """Test that regular users cannot delete users."""
    token = get_regular_user_token(setup_database)
    superuser_id = setup_database['superuser_id']
    
    response = client.delete(
        f"/admin/users/{superuser_id}",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403


# Test GET /admin/documents

def test_get_all_documents_success(setup_database):
    """Test getting all documents as superuser."""
    token = get_superuser_token(setup_database)
    
    response = client.get(
        "/admin/documents",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert isinstance(data, list)
    # Check structure if documents exist
    if len(data) > 0:
        doc = data[0]
        assert "document_id" in doc
        assert "owner_id" in doc
        assert "owner_username" in doc
        assert "file_name" in doc


def test_get_all_documents_forbidden_regular_user(setup_database):
    """Test that regular users cannot access all documents."""
    token = get_regular_user_token(setup_database)
    
    response = client.get(
        "/admin/documents",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403


# Test GET /admin/audit-logs

def test_get_audit_logs_success(setup_database):
    """Test getting audit logs as superuser."""
    token = get_superuser_token(setup_database)
    
    response = client.get(
        "/admin/audit-logs",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert isinstance(data, list)
    # Should have at least login logs from test setup
    assert len(data) > 0
    
    # Check log structure
    log = data[0]
    assert "entry_id" in log
    assert "timestamp" in log
    assert "action" in log
    assert "success" in log


def test_get_audit_logs_with_filters(setup_database):
    """Test getting audit logs with filters."""
    token = get_superuser_token(setup_database)
    
    response = client.get(
        "/admin/audit-logs?action=login&limit=10",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert isinstance(data, list)
    assert len(data) <= 10
    
    # All logs should be login actions
    for log in data:
        assert log["action"] == "login"


def test_get_audit_logs_forbidden_regular_user(setup_database):
    """Test that regular users cannot access audit logs."""
    token = get_regular_user_token(setup_database)
    
    response = client.get(
        "/admin/audit-logs",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403


# Test GET /admin/stats

def test_get_system_stats_success(setup_database):
    """Test getting system statistics as superuser."""
    token = get_superuser_token(setup_database)
    
    response = client.get(
        "/admin/stats",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert "total_users" in data
    assert "total_documents" in data
    assert "total_queries" in data
    assert "storage_used_bytes" in data
    assert "active_share_codes" in data
    assert "timestamp" in data
    
    # Should have at least 2 users (testuser and admin)
    assert data["total_users"] >= 2


def test_get_system_stats_forbidden_regular_user(setup_database):
    """Test that regular users cannot access system stats."""
    token = get_regular_user_token(setup_database)
    
    response = client.get(
        "/admin/stats",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403


# Test GET /admin/users/{userId}/activity

def test_get_user_activity_success(setup_database):
    """Test getting user activity as superuser."""
    token = get_superuser_token(setup_database)
    regular_user_id = setup_database['regular_user_id']
    
    response = client.get(
        f"/admin/users/{regular_user_id}/activity",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert "user_id" in data
    assert "username" in data
    assert "recent_queries" in data
    assert "recent_uploads" in data
    assert "active_share_codes" in data
    
    assert data["user_id"] == regular_user_id
    assert data["username"] == "testuser"


def test_get_user_activity_with_limit(setup_database):
    """Test getting user activity with custom limit."""
    token = get_superuser_token(setup_database)
    regular_user_id = setup_database['regular_user_id']
    
    response = client.get(
        f"/admin/users/{regular_user_id}/activity?limit=5",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    # Check that lists don't exceed limit
    assert len(data["recent_queries"]) <= 5
    assert len(data["recent_uploads"]) <= 5


def test_get_user_activity_not_found(setup_database):
    """Test getting activity for non-existent user."""
    token = get_superuser_token(setup_database)
    
    response = client.get(
        "/admin/users/00000000-0000-0000-0000-000000000000/activity",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 400
    assert "not found" in response.json()["detail"]


def test_get_user_activity_forbidden_regular_user(setup_database):
    """Test that regular users cannot access user activity."""
    token = get_regular_user_token(setup_database)
    superuser_id = setup_database['superuser_id']
    
    response = client.get(
        f"/admin/users/{superuser_id}/activity",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 403
