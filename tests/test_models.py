"""Tests for database models."""
import pytest
from datetime import datetime
import uuid

from app.models.user import User, UserRole
from app.models.document import Document, FileType, ProcessingStatus
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.models.share_code import ShareCode
from app.models.audit_log import AuditLog, AuditAction


def test_user_model_creation():
    """Test User model instantiation."""
    user = User(
        user_id=uuid.uuid4(),
        username="testuser",
        password_hash="hashed_password",
        role=UserRole.REGULAR_USER,
        created_at=datetime.utcnow()
    )
    
    assert user.username == "testuser"
    assert user.role == UserRole.REGULAR_USER
    assert user.password_hash == "hashed_password"


def test_document_model_creation():
    """Test Document model instantiation."""
    doc = Document(
        document_id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        file_name="test.pdf",
        file_type=FileType.PDF,
        upload_date=datetime.utcnow(),
        size=1024,
        status=ProcessingStatus.PENDING
    )
    
    assert doc.file_name == "test.pdf"
    assert doc.file_type == FileType.PDF
    assert doc.status == ProcessingStatus.PENDING
    assert doc.size == 1024


def test_vector_chunk_model_creation():
    """Test VectorChunk model instantiation."""
    chunk = VectorChunk(
        chunk_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        content="Test content",
        embedding=[0.1] * 768,  # 768-dimensional vector
        position=0
    )
    
    assert chunk.content == "Test content"
    assert chunk.position == 0
    assert len(chunk.embedding) == 768


def test_image_model_creation():
    """Test Image model instantiation."""
    image = Image(
        image_id=uuid.uuid4(),
        document_id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        image_data=b"fake_image_data",
        format="png"
    )
    
    assert image.format == "png"
    assert image.image_data == b"fake_image_data"


def test_share_code_model_creation():
    """Test ShareCode model instantiation."""
    share_code = ShareCode(
        code="ABC123DEF456",
        document_id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        created_at=datetime.utcnow(),
        expires_at=datetime.utcnow(),
        usage_count=0
    )
    
    assert share_code.code == "ABC123DEF456"
    assert share_code.usage_count == 0


def test_audit_log_model_creation():
    """Test AuditLog model instantiation."""
    audit = AuditLog(
        entry_id=uuid.uuid4(),
        timestamp=datetime.utcnow(),
        user_id=uuid.uuid4(),
        action=AuditAction.LOGIN,
        success=True
    )
    
    assert audit.action == AuditAction.LOGIN
    assert audit.success is True


def test_user_role_enum():
    """Test UserRole enum values."""
    assert UserRole.REGULAR_USER.value == "regular_user"
    assert UserRole.SUPERUSER.value == "superuser"


def test_file_type_enum():
    """Test FileType enum values."""
    assert FileType.PDF.value == "pdf"
    assert FileType.DOCX.value == "docx"
    assert FileType.XLSX.value == "xlsx"
    assert FileType.TXT.value == "txt"
    assert FileType.IMAGE.value == "image"


def test_processing_status_enum():
    """Test ProcessingStatus enum values."""
    assert ProcessingStatus.PENDING.value == "pending"
    assert ProcessingStatus.PROCESSING.value == "processing"
    assert ProcessingStatus.COMPLETED.value == "completed"
    assert ProcessingStatus.FAILED.value == "failed"


def test_audit_action_enum():
    """Test AuditAction enum values."""
    assert AuditAction.LOGIN.value == "login"
    assert AuditAction.LOGOUT.value == "logout"
    assert AuditAction.UPLOAD.value == "upload"
    assert AuditAction.QUERY.value == "query"
    assert AuditAction.DELETE.value == "delete"
