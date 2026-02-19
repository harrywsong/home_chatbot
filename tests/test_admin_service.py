"""Unit tests for admin service."""
import pytest
from datetime import datetime, timedelta
from uuid import uuid4

from app.database import Base, engine, SessionLocal
from app.services.admin_service import AdminService, PermissionDeniedError, AdminServiceError
from app.services.auth_service import create_user_with_hashed_password
from app.models.user import User, UserRole
from app.models.document import Document, FileType, ProcessingStatus
from app.models.audit_log import AuditLog, AuditAction
from app.models.share_code import ShareCode
from app.models.chunk import VectorChunk
from app.models.image import Image


@pytest.fixture(scope="function")
def db_session():
    """Create a database session for testing."""
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    yield db
    # Cleanup
    db.close()


@pytest.fixture(scope="function")
def superuser(db_session):
    """Create a superuser for testing."""
    user = create_user_with_hashed_password(
        db=db_session,
        username=f"superuser_{uuid4().hex[:8]}",
        password="superpass123",
        role=UserRole.SUPERUSER
    )
    yield user
    # Cleanup
    db_session.query(User).filter(User.user_id == user.user_id).delete()
    db_session.commit()


@pytest.fixture(scope="function")
def regular_user(db_session):
    """Create a regular user for testing."""
    user = create_user_with_hashed_password(
        db=db_session,
        username=f"regularuser_{uuid4().hex[:8]}",
        password="userpass123",
        role=UserRole.REGULAR_USER
    )
    yield user
    # Cleanup
    db_session.query(User).filter(User.user_id == user.user_id).delete()
    db_session.commit()


class TestUserManagement:
    """Tests for user management functions (Task 22.1)."""
    
    def test_get_all_users_as_superuser(self, db_session, superuser, regular_user):
        """Test that superuser can retrieve all users with metadata."""
        admin_service = AdminService(db_session)
        
        # Create a document for regular_user
        doc = Document(
            document_id=uuid4(),
            owner_id=regular_user.user_id,
            file_name="test.pdf",
            file_type=FileType.PDF,
            size=1000,
            status=ProcessingStatus.COMPLETED
        )
        db_session.add(doc)
        db_session.commit()
        
        # Get all users
        users = admin_service.get_all_users(str(superuser.user_id))
        
        # Should have at least our two test users
        assert len(users) >= 2
        assert any(u['username'] == superuser.username for u in users)
        assert any(u['username'] == regular_user.username for u in users)
        
        # Check that document count is included
        regular_user_data = next(u for u in users if u['username'] == regular_user.username)
        assert regular_user_data['document_count'] == 1
    
    def test_get_all_users_as_regular_user_denied(self, db_session, regular_user):
        """Test that regular user cannot retrieve all users."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(PermissionDeniedError, match="superuser privileges"):
            admin_service.get_all_users(str(regular_user.user_id))
    
    def test_create_user_as_superuser(self, db_session, superuser):
        """Test that superuser can create new users with validation."""
        admin_service = AdminService(db_session)
        
        # Use unique username
        unique_username = f"newuser_{uuid4().hex[:8]}"
        
        result = admin_service.create_user(
            requesting_user_id=str(superuser.user_id),
            username=unique_username,
            password="securepassword",
            role=UserRole.REGULAR_USER
        )
        
        assert result['username'] == unique_username
        assert result['role'] == UserRole.REGULAR_USER.value
        assert 'user_id' in result
        assert 'created_at' in result
        
        # Verify user exists in database
        new_user = db_session.query(User).filter(User.username == unique_username).first()
        assert new_user is not None
        assert new_user.role == UserRole.REGULAR_USER
        
        # Verify audit log exists for this user creation
        audit_logs = db_session.query(AuditLog).filter(
            AuditLog.action == AuditAction.USER_CREATED,
            AuditLog.resource_id == str(new_user.user_id)
        ).all()
        assert len(audit_logs) > 0
        assert any(log.details.get('username') == unique_username for log in audit_logs)
        
        # Cleanup
        db_session.query(User).filter(User.user_id == new_user.user_id).delete()
        db_session.commit()
    
    def test_create_user_username_validation(self, db_session, superuser):
        """Test username validation (3-50 chars, alphanumeric + underscore)."""
        admin_service = AdminService(db_session)
        
        # Too short
        with pytest.raises(AdminServiceError, match="3-50 characters"):
            admin_service.create_user(
                requesting_user_id=str(superuser.user_id),
                username="ab",
                password="password"
            )
        
        # Too long
        with pytest.raises(AdminServiceError, match="3-50 characters"):
            admin_service.create_user(
                requesting_user_id=str(superuser.user_id),
                username="a" * 51,
                password="password"
            )
        
        # Invalid characters
        with pytest.raises(AdminServiceError, match="alphanumeric"):
            admin_service.create_user(
                requesting_user_id=str(superuser.user_id),
                username="user@name",
                password="password"
            )
    
    def test_create_user_duplicate_username(self, db_session, superuser, regular_user):
        """Test that duplicate usernames are rejected."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(AdminServiceError, match="already exists"):
            admin_service.create_user(
                requesting_user_id=str(superuser.user_id),
                username=regular_user.username,
                password="password"
            )
    
    def test_create_user_as_regular_user_denied(self, db_session, regular_user):
        """Test that regular user cannot create users."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(PermissionDeniedError, match="superuser privileges"):
            admin_service.create_user(
                requesting_user_id=str(regular_user.user_id),
                username="newuser",
                password="password"
            )
    
    def test_delete_user_with_cascade(self, db_session, superuser, regular_user):
        """Test user deletion with cascade deletion of all associated data."""
        admin_service = AdminService(db_session)
        
        # Create document, chunk, image, and share code for regular_user
        doc = Document(
            document_id=uuid4(),
            owner_id=regular_user.user_id,
            file_name="test.pdf",
            file_type=FileType.PDF,
            size=1000,
            status=ProcessingStatus.COMPLETED
        )
        db_session.add(doc)
        db_session.flush()
        
        chunk = VectorChunk(
            chunk_id=uuid4(),
            document_id=doc.document_id,
            owner_id=regular_user.user_id,
            content="Test content",
            embedding=[0.1] * 768,
            position=0
        )
        db_session.add(chunk)
        
        image = Image(
            image_id=uuid4(),
            document_id=doc.document_id,
            owner_id=regular_user.user_id,
            image_data=b"fake_image_data",
            format="png"
        )
        db_session.add(image)
        
        share_code = ShareCode(
            code="ABC123DEF456",
            document_id=doc.document_id,
            owner_id=regular_user.user_id,
            expires_at=datetime.utcnow() + timedelta(days=1)
        )
        db_session.add(share_code)
        db_session.commit()
        
        # Store username before deletion
        username = regular_user.username
        
        # Delete user
        result = admin_service.delete_user(
            requesting_user_id=str(superuser.user_id),
            user_id_to_delete=str(regular_user.user_id)
        )
        
        assert result['username'] == username
        assert result['documents_deleted'] == 1
        assert result['chunks_deleted'] == 1
        assert result['images_deleted'] == 1
        assert result['share_codes_deleted'] == 1
        
        # Verify user is deleted
        deleted_user = db_session.query(User).filter(
            User.user_id == regular_user.user_id
        ).first()
        assert deleted_user is None
        
        # Verify audit log (get most recent USER_DELETED action)
        audit_log = db_session.query(AuditLog).filter(
            AuditLog.action == AuditAction.USER_DELETED,
            AuditLog.resource_id == str(regular_user.user_id)
        ).order_by(AuditLog.timestamp.desc()).first()
        assert audit_log is not None
        assert audit_log.details['username'] == username
    
    def test_delete_user_prevent_self_deletion(self, db_session, superuser):
        """Test that superuser cannot delete their own account."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(AdminServiceError, match="Cannot delete your own"):
            admin_service.delete_user(
                requesting_user_id=str(superuser.user_id),
                user_id_to_delete=str(superuser.user_id)
            )
    
    def test_delete_user_as_regular_user_denied(self, db_session, regular_user):
        """Test that regular user cannot delete users."""
        admin_service = AdminService(db_session)
        other_user_id = str(uuid4())
        
        with pytest.raises(PermissionDeniedError, match="superuser privileges"):
            admin_service.delete_user(
                requesting_user_id=str(regular_user.user_id),
                user_id_to_delete=other_user_id
            )


class TestSystemStatistics:
    """Tests for system statistics functions (Task 22.2)."""
    
    def test_get_system_stats(self, db_session, superuser, regular_user):
        """Test real-time system statistics calculation."""
        admin_service = AdminService(db_session)
        
        # Get initial counts
        initial_stats = admin_service.get_system_stats(str(superuser.user_id))
        initial_users = initial_stats['total_users']
        initial_docs = initial_stats['total_documents']
        initial_queries = initial_stats['total_queries']
        initial_storage = initial_stats['storage_used_bytes']
        initial_codes = initial_stats['active_share_codes']
        
        # Create test data
        doc1 = Document(
            document_id=uuid4(),
            owner_id=regular_user.user_id,
            file_name="test1.pdf",
            file_type=FileType.PDF,
            size=1000,
            status=ProcessingStatus.COMPLETED
        )
        doc2 = Document(
            document_id=uuid4(),
            owner_id=superuser.user_id,
            file_name="test2.pdf",
            file_type=FileType.PDF,
            size=2000,
            status=ProcessingStatus.COMPLETED
        )
        db_session.add_all([doc1, doc2])
        db_session.flush()
        
        # Create query audit logs
        query_log1 = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.QUERY,
            success=True
        )
        query_log2 = AuditLog(
            user_id=superuser.user_id,
            action=AuditAction.QUERY,
            success=True
        )
        db_session.add_all([query_log1, query_log2])
        
        # Create active share code
        share_code = ShareCode(
            code="ABC123DEF456",
            document_id=doc1.document_id,
            owner_id=regular_user.user_id,
            expires_at=datetime.utcnow() + timedelta(days=1)
        )
        db_session.add(share_code)
        db_session.commit()
        
        # Get updated stats
        stats = admin_service.get_system_stats(str(superuser.user_id))
        
        # Verify increments
        assert stats['total_users'] == initial_users  # superuser and regular_user already exist
        assert stats['total_documents'] == initial_docs + 2
        assert stats['total_queries'] == initial_queries + 2
        assert stats['storage_used_bytes'] == initial_storage + 3000
        assert stats['active_share_codes'] == initial_codes + 1
        assert 'timestamp' in stats
    
    def test_get_system_stats_excludes_expired_share_codes(self, db_session, superuser, regular_user):
        """Test that expired share codes are not counted."""
        admin_service = AdminService(db_session)
        
        doc = Document(
            document_id=uuid4(),
            owner_id=regular_user.user_id,
            file_name="test.pdf",
            file_type=FileType.PDF,
            size=1000,
            status=ProcessingStatus.COMPLETED
        )
        db_session.add(doc)
        db_session.flush()
        
        # Create expired share code
        expired_code = ShareCode(
            code="EXPIRED12345",
            document_id=doc.document_id,
            owner_id=regular_user.user_id,
            expires_at=datetime.utcnow() - timedelta(days=1)
        )
        db_session.add(expired_code)
        db_session.commit()
        
        stats = admin_service.get_system_stats(str(superuser.user_id))
        
        assert stats['active_share_codes'] == 0
    
    def test_get_system_stats_as_regular_user_denied(self, db_session, regular_user):
        """Test that regular user cannot access system stats."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(PermissionDeniedError, match="superuser privileges"):
            admin_service.get_system_stats(str(regular_user.user_id))


class TestUserActivityMonitoring:
    """Tests for user activity monitoring (Task 22.3)."""
    
    def test_view_user_activity(self, db_session, superuser, regular_user):
        """Test viewing user activity including queries, uploads, and share codes."""
        admin_service = AdminService(db_session)
        
        # Create query logs
        query_log = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.QUERY,
            success=True,
            details={
                'query': 'What is the total?',
                'response': 'The total is $100',
                'document_ids': [str(uuid4())]
            }
        )
        db_session.add(query_log)
        
        # Create document
        doc = Document(
            document_id=uuid4(),
            owner_id=regular_user.user_id,
            file_name="receipt.pdf",
            file_type=FileType.PDF,
            size=5000,
            status=ProcessingStatus.COMPLETED
        )
        db_session.add(doc)
        db_session.flush()
        
        # Create share code
        share_code = ShareCode(
            code="SHARE1234567",
            document_id=doc.document_id,
            owner_id=regular_user.user_id,
            expires_at=datetime.utcnow() + timedelta(days=1),
            usage_count=3
        )
        db_session.add(share_code)
        db_session.commit()
        
        # View activity
        activity = admin_service.view_user_activity(
            requesting_user_id=str(superuser.user_id),
            target_user_id=str(regular_user.user_id)
        )
        
        assert activity['user_id'] == str(regular_user.user_id)
        assert activity['username'] == regular_user.username
        
        # Check queries
        assert len(activity['recent_queries']) == 1
        assert activity['recent_queries'][0]['question'] == 'What is the total?'
        assert activity['recent_queries'][0]['answer'] == 'The total is $100'
        
        # Check uploads
        assert len(activity['recent_uploads']) == 1
        assert activity['recent_uploads'][0]['file_name'] == 'receipt.pdf'
        
        # Check share codes
        assert len(activity['active_share_codes']) == 1
        assert activity['active_share_codes'][0]['code'] == 'SHARE1234567'
        assert activity['active_share_codes'][0]['usage_count'] == 3
    
    def test_view_user_activity_limit(self, db_session, superuser, regular_user):
        """Test that activity results respect the limit parameter."""
        admin_service = AdminService(db_session)
        
        # Create multiple query logs
        for i in range(10):
            query_log = AuditLog(
                user_id=regular_user.user_id,
                action=AuditAction.QUERY,
                success=True,
                details={'query': f'Query {i}', 'response': f'Answer {i}'}
            )
            db_session.add(query_log)
        db_session.commit()
        
        # View activity with limit
        activity = admin_service.view_user_activity(
            requesting_user_id=str(superuser.user_id),
            target_user_id=str(regular_user.user_id),
            limit=5
        )
        
        assert len(activity['recent_queries']) == 5
    
    def test_view_user_activity_nonexistent_user(self, db_session, superuser):
        """Test viewing activity for non-existent user."""
        admin_service = AdminService(db_session)
        fake_user_id = str(uuid4())
        
        with pytest.raises(AdminServiceError, match="not found"):
            admin_service.view_user_activity(
                requesting_user_id=str(superuser.user_id),
                target_user_id=fake_user_id
            )
    
    def test_view_user_activity_as_regular_user_denied(self, db_session, regular_user):
        """Test that regular user cannot view other users' activity."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(PermissionDeniedError, match="superuser privileges"):
            admin_service.view_user_activity(
                requesting_user_id=str(regular_user.user_id),
                target_user_id=str(uuid4())
            )


class TestAuditLogAccess:
    """Tests for audit log access (Task 22.4)."""
    
    def test_get_audit_logs_no_filters(self, db_session, superuser, regular_user):
        """Test retrieving audit logs without filters."""
        admin_service = AdminService(db_session)
        
        # Create various audit logs
        log1 = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.LOGIN,
            success=True
        )
        log2 = AuditLog(
            user_id=superuser.user_id,
            action=AuditAction.QUERY,
            success=True
        )
        db_session.add_all([log1, log2])
        db_session.commit()
        
        logs = admin_service.get_audit_logs(str(superuser.user_id))
        
        assert len(logs) >= 2
        assert all('entry_id' in log for log in logs)
        assert all('timestamp' in log for log in logs)
        assert all('action' in log for log in logs)
    
    def test_get_audit_logs_filter_by_user(self, db_session, superuser, regular_user):
        """Test filtering audit logs by user ID."""
        admin_service = AdminService(db_session)
        
        log1 = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.LOGIN,
            success=True
        )
        log2 = AuditLog(
            user_id=superuser.user_id,
            action=AuditAction.LOGIN,
            success=True
        )
        db_session.add_all([log1, log2])
        db_session.commit()
        
        logs = admin_service.get_audit_logs(
            requesting_user_id=str(superuser.user_id),
            user_id=str(regular_user.user_id)
        )
        
        assert all(log['user_id'] == str(regular_user.user_id) for log in logs)
    
    def test_get_audit_logs_filter_by_action(self, db_session, superuser, regular_user):
        """Test filtering audit logs by action type."""
        admin_service = AdminService(db_session)
        
        log1 = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.LOGIN,
            success=True
        )
        log2 = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.QUERY,
            success=True
        )
        db_session.add_all([log1, log2])
        db_session.commit()
        
        logs = admin_service.get_audit_logs(
            requesting_user_id=str(superuser.user_id),
            action=AuditAction.QUERY
        )
        
        assert all(log['action'] == AuditAction.QUERY.value for log in logs)
    
    def test_get_audit_logs_filter_by_date_range(self, db_session, superuser, regular_user):
        """Test filtering audit logs by date range."""
        admin_service = AdminService(db_session)
        
        # Create logs with different timestamps
        old_log = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.LOGIN,
            success=True,
            timestamp=datetime.utcnow() - timedelta(days=10)
        )
        recent_log = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.QUERY,
            success=True,
            timestamp=datetime.utcnow()
        )
        db_session.add_all([old_log, recent_log])
        db_session.commit()
        
        # Filter to last 5 days
        start_date = datetime.utcnow() - timedelta(days=5)
        logs = admin_service.get_audit_logs(
            requesting_user_id=str(superuser.user_id),
            start_date=start_date
        )
        
        # Should only get recent log
        assert all(
            datetime.fromisoformat(log['timestamp']) >= start_date
            for log in logs
        )
    
    def test_get_audit_logs_includes_username(self, db_session, superuser, regular_user):
        """Test that audit logs include username for user_id."""
        admin_service = AdminService(db_session)
        
        log = AuditLog(
            user_id=regular_user.user_id,
            action=AuditAction.LOGIN,
            success=True
        )
        db_session.add(log)
        db_session.commit()
        
        logs = admin_service.get_audit_logs(
            requesting_user_id=str(superuser.user_id),
            user_id=str(regular_user.user_id)
        )
        
        assert len(logs) > 0
        assert logs[0]['username'] == regular_user.username
    
    def test_get_audit_logs_as_regular_user_denied(self, db_session, regular_user):
        """Test that regular user cannot access audit logs."""
        admin_service = AdminService(db_session)
        
        with pytest.raises(PermissionDeniedError, match="superuser privileges"):
            admin_service.get_audit_logs(str(regular_user.user_id))
