"""Unit tests for authentication service."""
import pytest
import jwt
import bcrypt
from datetime import datetime, timedelta
from unittest.mock import Mock, MagicMock
import uuid

from app.models.user import User, UserRole
from app.services.auth_service import AuthService, AuthenticationError
from app.config import settings


@pytest.fixture
def mock_db_session():
    """Create a mock database session."""
    return Mock()


@pytest.fixture
def auth_service(mock_db_session):
    """Create an AuthService instance with mock database."""
    return AuthService(mock_db_session)


class TestPasswordHashing:
    """Tests for password hashing functionality."""
    
    def test_hash_password_returns_valid_bcrypt_hash(self, auth_service):
        """Test that hash_password returns a valid bcrypt hash."""
        password = "my_secure_password"
        password_hash = auth_service.hash_password(password)
        
        # Check that it's a valid bcrypt hash
        assert password_hash.startswith('$2b$')
        assert len(password_hash) == 60  # Standard bcrypt hash length
    
    def test_hash_password_uses_cost_factor_12_or_higher(self, auth_service):
        """Test that password hashing uses bcrypt cost factor of at least 12.
        
        Validates: Requirements 1.5, 19.3
        """
        password = "test_password"
        password_hash = auth_service.hash_password(password)
        
        # Extract cost factor from bcrypt hash
        # Format: $2b$<cost>$<salt+hash>
        parts = password_hash.split('$')
        cost_factor = int(parts[2])
        
        assert cost_factor >= 12, "Cost factor must be at least 12"
    
    def test_hash_password_produces_different_hashes_for_same_password(self, auth_service):
        """Test that hashing the same password twice produces different hashes (due to salt)."""
        password = "same_password"
        hash1 = auth_service.hash_password(password)
        hash2 = auth_service.hash_password(password)
        
        assert hash1 != hash2, "Different salts should produce different hashes"
    
    def test_verify_password_with_correct_password(self, auth_service):
        """Test password verification with correct password."""
        password = "correct_password"
        password_hash = auth_service.hash_password(password)
        
        assert auth_service.verify_password(password, password_hash) is True
    
    def test_verify_password_with_incorrect_password(self, auth_service):
        """Test password verification with incorrect password."""
        password = "correct_password"
        password_hash = auth_service.hash_password(password)
        
        assert auth_service.verify_password("wrong_password", password_hash) is False


class TestSessionTokenGeneration:
    """Tests for session token generation."""
    
    def test_generate_session_token_returns_valid_jwt(self, auth_service):
        """Test that session token generation returns a valid JWT."""
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        username = "testuser"
        role = UserRole.REGULAR_USER
        
        token = auth_service.generate_session_token(user_id, username, role)
        
        # Verify it's a valid JWT by decoding it
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
        
        assert payload['user_id'] == user_id
        assert payload['username'] == username
        assert payload['role'] == role.value
    
    def test_generate_session_token_includes_256_bit_jti(self, auth_service):
        """Test that session token includes 256-bit secure random JTI.
        
        Validates: Requirement 15.5
        """
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        username = "testuser"
        role = UserRole.REGULAR_USER
        
        token = auth_service.generate_session_token(user_id, username, role)
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
        
        # JTI should be 64 hex characters (32 bytes = 256 bits)
        assert 'jti' in payload
        assert len(payload['jti']) == 64
        assert all(c in '0123456789abcdef' for c in payload['jti'])
    
    def test_generate_session_token_sets_24_hour_expiration(self, auth_service):
        """Test that session token expires after 24 hours.
        
        Validates: Requirement 15.1
        """
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        username = "testuser"
        role = UserRole.REGULAR_USER
        
        before_generation = datetime.utcnow()
        token = auth_service.generate_session_token(user_id, username, role)
        after_generation = datetime.utcnow()
        
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
        exp_datetime = datetime.utcfromtimestamp(payload['exp'])
        
        # Check expiration is approximately 24 hours from now (allow 1 minute tolerance)
        expected_exp_min = before_generation + timedelta(hours=24) - timedelta(minutes=1)
        expected_exp_max = after_generation + timedelta(hours=24) + timedelta(minutes=1)
        
        assert expected_exp_min <= exp_datetime <= expected_exp_max
    
    def test_generate_session_token_produces_unique_tokens(self, auth_service):
        """Test that generating multiple tokens produces unique JTIs."""
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        username = "testuser"
        role = UserRole.REGULAR_USER
        
        token1 = auth_service.generate_session_token(user_id, username, role)
        token2 = auth_service.generate_session_token(user_id, username, role)
        
        payload1 = jwt.decode(token1, settings.secret_key, algorithms=[settings.jwt_algorithm])
        payload2 = jwt.decode(token2, settings.secret_key, algorithms=[settings.jwt_algorithm])
        
        assert payload1['jti'] != payload2['jti']


class TestSessionTokenValidation:
    """Tests for session token validation."""
    
    def test_validate_session_token_with_valid_token(self, auth_service):
        """Test validation of a valid session token."""
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        username = "testuser"
        role = UserRole.REGULAR_USER
        
        token = auth_service.generate_session_token(user_id, username, role)
        result = auth_service.validate_session_token(token)
        
        assert result['user_id'] == user_id
        assert result['username'] == username
        assert result['role'] == role.value
        assert result['expires_at'] is not None
    
    def test_validate_session_token_checks_expiration(self, auth_service):
        """Test that validation checks token expiration.
        
        Validates: Requirement 15.2
        """
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        username = "testuser"
        role = UserRole.REGULAR_USER
        
        # Create an expired token
        payload = {
            'user_id': user_id,
            'username': username,
            'role': role.value,
            'exp': datetime.utcnow() - timedelta(hours=1),  # Expired 1 hour ago
            'iat': datetime.utcnow() - timedelta(hours=25),
            'jti': 'test_jti'
        }
        
        expired_token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
        
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.validate_session_token(expired_token)
        
        assert "expired" in str(exc_info.value).lower()
    
    def test_validate_session_token_with_invalid_signature(self, auth_service):
        """Test validation rejects token with invalid signature."""
        user_id = "123e4567-e89b-12d3-a456-426614174000"
        username = "testuser"
        role = UserRole.REGULAR_USER
        
        # Create token with wrong secret
        payload = {
            'user_id': user_id,
            'username': username,
            'role': role.value,
            'exp': datetime.utcnow() + timedelta(hours=24),
            'iat': datetime.utcnow(),
            'jti': 'test_jti'
        }
        
        invalid_token = jwt.encode(payload, "wrong_secret", algorithm=settings.jwt_algorithm)
        
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.validate_session_token(invalid_token)
        
        assert "invalid" in str(exc_info.value).lower()
    
    def test_validate_session_token_with_malformed_token(self, auth_service):
        """Test validation rejects malformed token."""
        with pytest.raises(AuthenticationError):
            auth_service.validate_session_token("not.a.valid.jwt.token")


class TestAuthenticate:
    """Tests for user authentication."""
    
    def test_authenticate_with_valid_credentials(self, auth_service, mock_db_session):
        """Test successful authentication with valid credentials.
        
        Validates: Requirement 1.1
        """
        # Create a mock user
        test_user_id = uuid.uuid4()
        mock_user = Mock(spec=User)
        mock_user.user_id = test_user_id
        mock_user.username = "testuser"
        mock_user.role = UserRole.REGULAR_USER
        mock_user.password_hash = auth_service.hash_password("test_password123")
        mock_user.last_login = None
        
        # Mock database query
        mock_query = mock_db_session.query.return_value
        mock_query.filter.return_value.first.return_value = mock_user
        
        result = auth_service.authenticate("testuser", "test_password123")
        
        assert result['success'] is True
        assert result['session_token'] is not None
        assert result['user_id'] == str(test_user_id)
        assert result['username'] == "testuser"
        assert result['role'] == UserRole.REGULAR_USER.value
    
    def test_authenticate_updates_last_login(self, auth_service, mock_db_session):
        """Test that authentication updates last_login timestamp."""
        # Create a mock user
        mock_user = Mock(spec=User)
        mock_user.user_id = uuid.uuid4()
        mock_user.username = "testuser"
        mock_user.role = UserRole.REGULAR_USER
        mock_user.password_hash = auth_service.hash_password("test_password123")
        mock_user.last_login = None
        
        # Mock database query
        mock_query = mock_db_session.query.return_value
        mock_query.filter.return_value.first.return_value = mock_user
        
        before_login = datetime.utcnow()
        auth_service.authenticate("testuser", "test_password123")
        
        # Verify last_login was updated
        assert mock_user.last_login is not None
        assert mock_user.last_login >= before_login
        mock_db_session.commit.assert_called_once()
    
    def test_authenticate_with_invalid_username(self, auth_service, mock_db_session):
        """Test authentication rejection with invalid username.
        
        Validates: Requirement 1.2
        """
        # Mock database query returning no user
        mock_query = mock_db_session.query.return_value
        mock_query.filter.return_value.first.return_value = None
        
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.authenticate("nonexistent_user", "test_password123")
        
        assert "invalid" in str(exc_info.value).lower()
    
    def test_authenticate_with_invalid_password(self, auth_service, mock_db_session):
        """Test authentication rejection with invalid password.
        
        Validates: Requirement 1.2
        """
        # Create a mock user
        mock_user = Mock(spec=User)
        mock_user.user_id = uuid.uuid4()
        mock_user.username = "testuser"
        mock_user.role = UserRole.REGULAR_USER
        mock_user.password_hash = auth_service.hash_password("correct_password")
        
        # Mock database query
        mock_query = mock_db_session.query.return_value
        mock_query.filter.return_value.first.return_value = mock_user
        
        with pytest.raises(AuthenticationError) as exc_info:
            auth_service.authenticate("testuser", "wrong_password")
        
        assert "invalid" in str(exc_info.value).lower()
    
    def test_authenticate_returns_valid_session_token(self, auth_service, mock_db_session):
        """Test that authentication returns a valid session token."""
        # Create a mock user
        test_user_id = uuid.uuid4()
        mock_user = Mock(spec=User)
        mock_user.user_id = test_user_id
        mock_user.username = "testuser"
        mock_user.role = UserRole.REGULAR_USER
        mock_user.password_hash = auth_service.hash_password("test_password123")
        mock_user.last_login = None
        
        # Mock database query
        mock_query = mock_db_session.query.return_value
        mock_query.filter.return_value.first.return_value = mock_user
        
        result = auth_service.authenticate("testuser", "test_password123")
        
        # Validate the returned token
        session_info = auth_service.validate_session_token(result['session_token'])
        
        assert session_info['user_id'] == str(test_user_id)
        assert session_info['username'] == "testuser"


class TestCreateUserWithHashedPassword:
    """Tests for user creation with hashed password."""
    
    def test_password_hashing_in_user_creation(self, auth_service):
        """Test that password is properly hashed during user creation.
        
        Validates: Requirement 19.3
        """
        password = "my_plain_password"
        password_hash = auth_service.hash_password(password)
        
        # Password hash should not equal plain password
        assert password_hash != password
        
        # Should be able to verify with bcrypt
        assert bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
