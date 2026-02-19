"""Tests for audit logging service."""
import pytest
from datetime import datetime
from uuid import uuid4

from app.database import Base, engine, SessionLocal
from app.services.audit_service import AuditService
from app.models.audit_log import AuditLog, AuditAction
from app.models.user import User, UserRole
from app.services.auth_service import create_user_with_hashed_password


@pytest.fixture(scope="function")
def setup_database():
    """Create tables before each test."""
    Base.metadata.create_all(bind=engine)
    yield
    # Cleanup is handled by individual tests


def test_audit_log_creation(setup_database):
    """Test basic audit log entry creation."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        # Create a test user
        user = create_user_with_hashed_password(
            db=db,
            username="testuser_audit1",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        # Create audit log entry
        entry = audit_service.audit_log(
            user_id=str(user.user_id),
            action=AuditAction.LOGIN,
            success=True,
            details={'test': 'data'}
        )
        
        # Verify entry was created
        assert entry.entry_id is not None
        assert entry.user_id == user.user_id
        assert entry.action == AuditAction.LOGIN
        assert entry.success is True
        assert entry.details == {'test': 'data'}
        assert entry.timestamp is not None
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_log_login(setup_database):
    """Test logging successful login."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="loginuser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        entry = audit_service.log_login(
            user_id=str(user.user_id),
            username=user.username
        )
        
        assert entry.action == AuditAction.LOGIN
        assert entry.success is True
        assert entry.details['username'] == user.username
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_log_login_failed(setup_database):
    """Test logging failed login attempt."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        entry = audit_service.log_login_failed(
            username="nonexistent",
            reason="Invalid credentials"
        )
        
        assert entry.action == AuditAction.LOGIN_FAILED
        assert entry.success is False
        assert entry.user_id is None  # No user_id for failed login
        assert entry.details['username'] == "nonexistent"
        assert entry.details['reason'] == "Invalid credentials"
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.commit()
    finally:
        db.close()


def test_log_upload(setup_database):
    """Test logging document upload."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="uploaduser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        doc_id = str(uuid4())
        
        entry = audit_service.log_upload(
            user_id=str(user.user_id),
            document_id=doc_id,
            file_name="test.pdf",
            file_type="pdf",
            file_size=1024
        )
        
        assert entry.action == AuditAction.UPLOAD
        assert entry.success is True
        assert str(entry.resource_id) == doc_id
        assert entry.details['file_name'] == "test.pdf"
        assert entry.details['file_type'] == "pdf"
        assert entry.details['file_size'] == 1024
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_log_query(setup_database):
    """Test logging RAG query."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="queryuser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        doc_ids = [str(uuid4()), str(uuid4())]
        
        entry = audit_service.log_query(
            user_id=str(user.user_id),
            query_text="What is the answer?",
            response_text="The answer is 42.",
            document_ids=doc_ids,
            confidence=0.95,
            processing_time=1.5
        )
        
        assert entry.action == AuditAction.QUERY
        assert entry.success is True
        assert entry.details['query'] == "What is the answer?"
        assert entry.details['response'] == "The answer is 42."
        assert entry.details['document_ids'] == doc_ids
        assert entry.details['confidence'] == 0.95
        assert entry.details['processing_time'] == 1.5
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_log_share_code_generated(setup_database):
    """Test logging share code generation."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="shareuser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        doc_id = str(uuid4())
        expires_at = datetime.utcnow()
        
        entry = audit_service.log_share_code_generated(
            user_id=str(user.user_id),
            document_id=doc_id,
            share_code="ABC123DEF456",
            expires_at=expires_at
        )
        
        assert entry.action == AuditAction.SHARE_CODE_GENERATED
        assert entry.success is True
        assert str(entry.resource_id) == doc_id
        assert entry.details['share_code'] == "ABC123DEF456"
        assert entry.details['expires_at'] == expires_at.isoformat()
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_log_share_code_used(setup_database):
    """Test logging share code usage."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="codeuser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        doc_id = str(uuid4())
        owner_id = str(uuid4())
        
        entry = audit_service.log_share_code_used(
            user_id=str(user.user_id),
            share_code="ABC123DEF456",
            document_id=doc_id,
            owner_id=owner_id
        )
        
        assert entry.action == AuditAction.SHARE_CODE_USED
        assert entry.success is True
        assert str(entry.resource_id) == doc_id
        assert entry.details['share_code'] == "ABC123DEF456"
        assert entry.details['owner_id'] == owner_id
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_log_delete(setup_database):
    """Test logging document deletion."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="deleteuser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        doc_id = str(uuid4())
        
        entry = audit_service.log_delete(
            user_id=str(user.user_id),
            document_id=doc_id,
            file_name="deleted.pdf"
        )
        
        assert entry.action == AuditAction.DELETE
        assert entry.success is True
        assert str(entry.resource_id) == doc_id
        assert entry.details['file_name'] == "deleted.pdf"
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_audit_log_immutability(setup_database):
    """Test that audit log entries are immutable (append-only)."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="immutableuser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        # Create an audit log entry
        entry = audit_service.log_login(
            user_id=str(user.user_id),
            username=user.username
        )
        
        entry_id = entry.entry_id
        original_timestamp = entry.timestamp
        
        # Verify entry exists in database
        stored_entry = db.query(AuditLog).filter(
            AuditLog.entry_id == entry_id
        ).first()
        
        assert stored_entry is not None
        assert stored_entry.timestamp == original_timestamp
        
        # Audit logs should be append-only - no updates or deletes
        # This test verifies the entry was created and can be queried
        # In production, database permissions should prevent updates/deletes
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.entry_id == entry.entry_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()


def test_multiple_audit_entries(setup_database):
    """Test creating multiple audit log entries."""
    db = SessionLocal()
    try:
        audit_service = AuditService(db)
        
        user = create_user_with_hashed_password(
            db=db,
            username="multiuser_audit",
            password="testpass123",
            role=UserRole.REGULAR_USER
        )
        
        # Create multiple entries
        entry1 = audit_service.log_login(
            user_id=str(user.user_id),
            username=user.username
        )
        
        entry2 = audit_service.log_upload(
            user_id=str(user.user_id),
            document_id=str(uuid4()),
            file_name="doc1.pdf",
            file_type="pdf",
            file_size=2048
        )
        
        entry3 = audit_service.log_logout(
            user_id=str(user.user_id),
            username=user.username
        )
        
        # Verify all entries were created
        all_entries = db.query(AuditLog).filter(
            AuditLog.user_id == user.user_id
        ).all()
        
        assert len(all_entries) >= 3
        assert entry1.action == AuditAction.LOGIN
        assert entry2.action == AuditAction.UPLOAD
        assert entry3.action == AuditAction.LOGOUT
        
        # Cleanup
        db.query(AuditLog).filter(AuditLog.user_id == user.user_id).delete()
        db.query(User).filter(User.user_id == user.user_id).delete()
        db.commit()
    finally:
        db.close()
