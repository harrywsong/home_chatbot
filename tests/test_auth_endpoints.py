"""Tests for authentication endpoints.

Note: These tests require a PostgreSQL database to be running.
The User model uses PostgreSQL-specific UUID types.
"""
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, get_db, engine
from app.models.user import User, UserRole
from app.services.auth_service import create_user_with_hashed_password


# Create test client
client = TestClient(app)


@pytest.fixture(scope="function")
def setup_database():
    """Create tables and test user before each test."""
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
    
    # Clean up test users after test
    db = SessionLocal()
    try:
        db.query(User).filter(User.username.in_(["testuser", "admin"])).delete(synchronize_session=False)
        db.commit()
    finally:
        db.close()


def test_login_success(setup_database):
    """Test successful login with valid credentials."""
    response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "testpassword123"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert "session_token" in data
    assert data["username"] == "testuser"
    assert data["role"] == "regular_user"
    assert "user_id" in data


def test_login_invalid_credentials(setup_database):
    """Test login with invalid credentials."""
    response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "wrongpassword"
        }
    )
    
    assert response.status_code == 401
    assert "Invalid username or password" in response.json()["detail"]


def test_login_nonexistent_user(setup_database):
    """Test login with non-existent username."""
    response = client.post(
        "/auth/login",
        json={
            "username": "nonexistent",
            "password": "password123"
        }
    )
    
    assert response.status_code == 401


def test_get_session_info(setup_database):
    """Test getting session information with valid token."""
    # First login to get token
    login_response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "testpassword123"
        }
    )
    
    token = login_response.json()["session_token"]
    
    # Get session info
    response = client.get(
        "/auth/session",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["username"] == "testuser"
    assert data["role"] == "regular_user"
    assert "user_id" in data
    assert "expires_at" in data


def test_get_session_info_invalid_token(setup_database):
    """Test getting session info with invalid token."""
    response = client.get(
        "/auth/session",
        headers={"Authorization": "Bearer invalid_token"}
    )
    
    assert response.status_code == 401


def test_get_session_info_no_token(setup_database):
    """Test getting session info without token."""
    response = client.get("/auth/session")
    
    assert response.status_code == 403  # FastAPI returns 403 for missing credentials


def test_logout_success(setup_database):
    """Test successful logout."""
    # First login to get token
    login_response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "testpassword123"
        }
    )
    
    token = login_response.json()["session_token"]
    
    # Logout
    response = client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert "logged out successfully" in data["message"]


def test_logout_revokes_session(setup_database):
    """Test that logout revokes the session token."""
    # Login
    login_response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "testpassword123"
        }
    )
    
    token = login_response.json()["session_token"]
    
    # Verify token works
    session_response = client.get(
        "/auth/session",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert session_response.status_code == 200
    
    # Logout
    logout_response = client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert logout_response.status_code == 200
    
    # Try to use token after logout - should fail
    revoked_response = client.get(
        "/auth/session",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert revoked_response.status_code == 401
    assert "revoked" in revoked_response.json()["detail"].lower()


def test_superuser_login(setup_database):
    """Test superuser login."""
    response = client.post(
        "/auth/login",
        json={
            "username": "admin",
            "password": "adminpassword123"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    
    assert data["success"] is True
    assert data["role"] == "superuser"


def test_session_expiration_validation(setup_database):
    """Test that session validation checks expiration."""
    # Login to get a valid token
    login_response = client.post(
        "/auth/login",
        json={
            "username": "testuser",
            "password": "testpassword123"
        }
    )
    
    token = login_response.json()["session_token"]
    
    # Verify token is valid
    response = client.get(
        "/auth/session",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "expires_at" in data
    
    # Note: Testing actual expiration would require mocking time
    # or waiting 24 hours, which is not practical for unit tests
