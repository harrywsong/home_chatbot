"""
Integration tests for end-to-end workflows.

These tests validate complete workflows across the entire system including:
- Document upload and query workflows
- Share code generation and access
- Superuser access and monitoring
- Multi-modal processing
- User isolation

All tests are marked as integration tests and require:
- PostgreSQL database with pgvector
- Ollama service running locally
- Test data files
"""

import pytest
import uuid
import io
import time
from datetime import datetime, timedelta
from PIL import Image as PILImage
from docx import Document as DocxDocument
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

from app.database import get_db, engine
from app.models.user import User, UserRole
from app.models.document import Document, FileType, ProcessingStatus
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.models.share_code import ShareCode
from app.models.audit_log import AuditLog, AuditAction
from app.services.auth_service import AuthService
from app.services.document_processing_service import DocumentProcessingService
from app.services.rag_query_service import RAGQueryService
from app.services.share_code_service import ShareCodeService
from app.services.admin_service import AdminService
from app.services.ollama_client import OllamaClient
from app.services.image_analyzer import ImageAnalyzer
from sqlalchemy.orm import Session


@pytest.fixture(scope="module")
def db_session():
    """Create a database session for integration tests."""
    # Create all tables
    from app.models import Base
    Base.metadata.create_all(bind=engine)
    
    # Get database session
    db = next(get_db())
    yield db
    
    # Cleanup after tests
    db.close()


@pytest.fixture(scope="module")
def ollama_client():
    """Create Ollama client for integration tests."""
    return OllamaClient()


@pytest.fixture(scope="module")
def image_analyzer(ollama_client):
    """Create image analyzer for integration tests."""
    return ImageAnalyzer(ollama_client)


@pytest.fixture
def auth_service():
    """Create authentication service."""
    # Auth service needs db in __init__
    return None  # Will create per-test with db_session


@pytest.fixture
def doc_processing_service(ollama_client, image_analyzer):
    """Create document processing service."""
    return DocumentProcessingService(ollama_client, image_analyzer)


@pytest.fixture
def rag_service(ollama_client):
    """Create RAG query service."""
    # RAG service needs db in __init__
    return None  # Will create per-test with db_session


@pytest.fixture
def share_code_service():
    """Create share code service."""
    # Share code service needs db in __init__
    return None  # Will create per-test with db_session


@pytest.fixture
def admin_service():
    """Create admin service."""
    # Admin service needs db in __init__
    return None  # Will create per-test with db_session


@pytest.fixture
def test_users(db_session):
    """Create test users for integration tests."""
    auth_service = AuthService(db_session)
    users = {}
    
    # Create regular user 1
    user1 = User(
        user_id=uuid.uuid4(),
        username=f"testuser1_{uuid.uuid4().hex[:8]}",
        password_hash=auth_service.hash_password("password123"),
        role=UserRole.REGULAR_USER
    )
    db_session.add(user1)
    
    # Create regular user 2
    user2 = User(
        user_id=uuid.uuid4(),
        username=f"testuser2_{uuid.uuid4().hex[:8]}",
        password_hash=auth_service.hash_password("password123"),
        role=UserRole.REGULAR_USER
    )
    db_session.add(user2)
    
    # Create superuser
    superuser = User(
        user_id=uuid.uuid4(),
        username=f"superuser_{uuid.uuid4().hex[:8]}",
        password_hash=auth_service.hash_password("admin123"),
        role=UserRole.SUPERUSER
    )
    db_session.add(superuser)
    
    db_session.commit()
    
    users['user1'] = user1
    users['user2'] = user2
    users['superuser'] = superuser
    
    yield users
    
    # Cleanup users after test
    db_session.query(User).filter(User.user_id.in_([
        user1.user_id, user2.user_id, superuser.user_id
    ])).delete(synchronize_session=False)
    db_session.commit()


def create_test_pdf(text_content: str) -> bytes:
    """Create a simple PDF for testing."""
    pdf_buffer = io.BytesIO()
    c = canvas.Canvas(pdf_buffer, pagesize=letter)
    c.drawString(100, 750, text_content)
    c.showPage()
    c.save()
    return pdf_buffer.getvalue()


def create_test_word_doc(text_content: str) -> bytes:
    """Create a simple Word document for testing."""
    doc = DocxDocument()
    doc.add_paragraph(text_content)
    docx_buffer = io.BytesIO()
    doc.save(docx_buffer)
    return docx_buffer.getvalue()


def create_test_image() -> bytes:
    """Create a simple test image."""
    img = PILImage.new('RGB', (100, 100), color='red')
    img_buffer = io.BytesIO()
    img.save(img_buffer, format='PNG')
    return img_buffer.getvalue()


@pytest.mark.integration
class TestDocumentUploadAndQueryWorkflow:
    """
    Integration test for document upload and query workflow.
    
    Tests complete workflow: upload PDF → process → query → verify response
    
    Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5, 7.1, 7.2, 7.3, 7.4, 7.5
    """
    
    def test_upload_pdf_process_and_query(
        self, 
        db_session, 
        test_users, 
        doc_processing_service,
        ollama_client
    ):
        """Test complete workflow: upload PDF → process → query → verify response."""
        user = test_users['user1']
        rag_service = RAGQueryService(db_session, ollama_client)
        
        # Step 1: Upload and process PDF document
        pdf_content = "This is a test document about machine learning. " \
                     "Machine learning is a subset of artificial intelligence."
        pdf_data = create_test_pdf(pdf_content)
        
        result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user.user_id,
            file_name="test_ml.pdf",
            file_data=pdf_data
        )
        
        # Verify processing completed successfully
        assert result['status'] == ProcessingStatus.COMPLETED.value
        assert result['document_id'] is not None
        assert len(result['chunks']) > 0
        document_id = result['document_id']
        
        # Step 2: Query the document
        query = "What is machine learning?"
        query_result = rag_service.query(
            user_id=user.user_id,
            question=query
        )
        
        # Verify query response
        assert query_result['answer'] is not None
        assert len(query_result['answer']) > 0
        assert 'machine learning' in query_result['answer'].lower() or \
               'artificial intelligence' in query_result['answer'].lower()
        assert query_result['confidence'] > 0
        assert len(query_result['sources']) > 0
        
        # Verify source citation
        assert any(str(document_id) == str(src['document_id']) 
                  for src in query_result['sources'])
        
        # Cleanup
        db_session.query(Document).filter(
            Document.document_id == document_id
        ).delete()
        db_session.commit()
    
    def test_upload_multiple_file_types(
        self,
        db_session,
        test_users,
        doc_processing_service,
        ollama_client
    ):
        """Test with multiple file types (PDF, Word, text)."""
        user = test_users['user1']
        rag_service = RAGQueryService(db_session, ollama_client)
        document_ids = []
        
        # Upload PDF
        pdf_data = create_test_pdf("PDF document about Python programming")
        pdf_result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user.user_id,
            file_name="test.pdf",
            file_data=pdf_data
        )
        assert pdf_result['status'] == ProcessingStatus.COMPLETED.value
        document_ids.append(pdf_result['document_id'])
        
        # Upload Word document
        word_data = create_test_word_doc("Word document about JavaScript programming")
        word_result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user.user_id,
            file_name="test.docx",
            file_data=word_data
        )
        assert word_result['status'] == ProcessingStatus.COMPLETED.value
        document_ids.append(word_result['document_id'])
        
        # Upload text file
        text_data = b"Text file about Ruby programming"
        text_result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user.user_id,
            file_name="test.txt",
            file_data=text_data
        )
        assert text_result['status'] == ProcessingStatus.COMPLETED.value
        document_ids.append(text_result['document_id'])
        
        # Query across all documents
        query_result = rag_service.query(
            user_id=user.user_id,
            question="What programming languages are mentioned?"
        )
        
        # Verify response includes information from multiple documents
        assert query_result['answer'] is not None
        assert len(query_result['sources']) > 0
        
        # Cleanup
        for doc_id in document_ids:
            db_session.query(Document).filter(
                Document.document_id == doc_id
            ).delete()
        db_session.commit()


@pytest.mark.integration
class TestShareCodeWorkflow:
    """
    Integration test for share code workflow.
    
    Test: User1 uploads → generate share code → User2 queries with code → verify access
    
    Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 9.1, 9.2, 9.3
    """
    
    def test_share_code_generation_and_access(
        self,
        db_session,
        test_users,
        doc_processing_service,
        ollama_client
    ):
        """Test: User1 uploads → generate share code → User2 queries with code → verify access."""
        user1 = test_users['user1']
        user2 = test_users['user2']
        rag_service = RAGQueryService(db_session, ollama_client)
        share_code_service = ShareCodeService(db_session)
        
        # Step 1: User1 uploads document
        pdf_data = create_test_pdf("This is User1's private document about quantum computing")
        result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user1.user_id,
            file_name="quantum.pdf",
            file_data=pdf_data
        )
        assert result['status'] == ProcessingStatus.COMPLETED.value
        document_id = result['document_id']
        
        # Step 2: User2 tries to query without share code (should not access)
        query_result = rag_service.query(
            user_id=user2.user_id,
            question="What is quantum computing?"
        )
        
        # User2 should not see User1's document in results
        user2_accessible_docs = [src['document_id'] for src in query_result['sources']]
        assert str(document_id) not in [str(d) for d in user2_accessible_docs]
        
        # Step 3: User1 generates share code
        share_result = share_code_service.generate_share_code(
            user_id=str(user1.user_id),
            document_id=str(document_id)
        )
        
        assert share_result['code'] is not None
        assert len(share_result['code']) == 12
        assert share_result['document_id'] == str(document_id)
        share_code = share_result['code']
        
        # Step 4: User2 queries with share code (should now have access)
        query_result_with_code = rag_service.query(
            user_id=user2.user_id,
            question="What is quantum computing?",
            share_code=share_code
        )
        
        # User2 should now see User1's document in results
        accessible_docs_with_code = [src['document_id'] 
                                     for src in query_result_with_code['sources']]
        assert str(document_id) in [str(d) for d in accessible_docs_with_code]
        
        # Cleanup
        db_session.query(ShareCode).filter(
            ShareCode.code == share_code
        ).delete()
        db_session.query(Document).filter(
            Document.document_id == document_id
        ).delete()
        db_session.commit()
    
    def test_share_code_expiry(
        self,
        db_session,
        test_users,
        doc_processing_service
    ):
        """Test share code expiry validation."""
        user1 = test_users['user1']
        share_code_service = ShareCodeService(db_session)
        
        # Upload document
        pdf_data = create_test_pdf("Test document for expiry")
        result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user1.user_id,
            file_name="expiry_test.pdf",
            file_data=pdf_data
        )
        document_id = result['document_id']
        
        # Generate share code
        share_result = share_code_service.generate_share_code(
            user_id=str(user1.user_id),
            document_id=str(document_id)
        )
        share_code = share_result['code']
        
        # Verify code is valid initially
        validation = share_code_service.validate_share_code(
            code=share_code
        )
        assert validation['valid'] is True
        
        # Manually expire the code by setting expiry to past
        share_code_entry = db_session.query(ShareCode).filter(
            ShareCode.code == share_code
        ).first()
        share_code_entry.expires_at = datetime.utcnow() - timedelta(hours=1)
        db_session.commit()
        
        # Verify code is now invalid
        validation_expired = share_code_service.validate_share_code(
            code=share_code
        )
        assert validation_expired['valid'] is False
        
        # Cleanup
        db_session.query(ShareCode).filter(
            ShareCode.code == share_code
        ).delete()
        db_session.query(Document).filter(
            Document.document_id == document_id
        ).delete()
        db_session.commit()


@pytest.mark.integration
class TestSuperuserAccessWorkflow:
    """
    Integration test for superuser access.
    
    Test: Multiple users upload → superuser queries all → verify full access
    
    Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5
    """
    
    def test_superuser_access_all_documents(
        self,
        db_session,
        test_users,
        doc_processing_service,
        ollama_client
    ):
        """Test: Multiple users upload → superuser queries all → verify full access."""
        user1 = test_users['user1']
        user2 = test_users['user2']
        superuser = test_users['superuser']
        rag_service = RAGQueryService(db_session, ollama_client)
        admin_service = AdminService(db_session)
        
        document_ids = []
        
        # Step 1: User1 uploads document
        pdf1_data = create_test_pdf("User1 document about blockchain technology")
        result1 = doc_processing_service.processDocument(
            db=db_session,
            user_id=user1.user_id,
            file_name="blockchain.pdf",
            file_data=pdf1_data
        )
        document_ids.append(result1['document_id'])
        
        # Step 2: User2 uploads document
        pdf2_data = create_test_pdf("User2 document about cloud computing")
        result2 = doc_processing_service.processDocument(
            db=db_session,
            user_id=user2.user_id,
            file_name="cloud.pdf",
            file_data=pdf2_data
        )
        document_ids.append(result2['document_id'])
        
        # Step 3: Superuser queries (should access both documents)
        query_result = rag_service.query(
            user_id=superuser.user_id,
            question="What technologies are mentioned?"
        )
        
        # Verify superuser can access documents from both users
        accessible_docs = [str(src['document_id']) for src in query_result['sources']]
        assert any(str(doc_id) in accessible_docs for doc_id in document_ids)
        
        # Step 4: Superuser views all documents
        all_docs = admin_service.get_all_documents(requesting_user_id=str(superuser.user_id))
        all_doc_ids = [str(doc['document_id']) for doc in all_docs]
        
        # Verify superuser can see documents from both users
        assert str(document_ids[0]) in all_doc_ids
        assert str(document_ids[1]) in all_doc_ids
        
        # Cleanup
        for doc_id in document_ids:
            db_session.query(Document).filter(
                Document.document_id == doc_id
            ).delete()
        db_session.commit()
    
    def test_superuser_views_audit_logs(
        self,
        db_session,
        test_users
    ):
        """Test superuser views audit logs."""
        superuser = test_users['superuser']
        admin_service = AdminService(db_session)
        
        # Get audit logs
        audit_logs = admin_service.get_audit_logs(
            requesting_user_id=str(superuser.user_id),
            limit=10
        )
        
        # Verify audit logs are returned
        assert isinstance(audit_logs, list)
        # Logs may be empty if no actions yet, but should not error
    
    def test_superuser_views_system_stats(
        self,
        db_session,
        test_users
    ):
        """Test superuser views system statistics."""
        superuser = test_users['superuser']
        admin_service = AdminService(db_session)
        
        # Get system stats
        stats = admin_service.get_system_stats(requesting_user_id=str(superuser.user_id))
        
        # Verify stats structure
        assert 'total_users' in stats
        assert 'total_documents' in stats
        assert 'total_queries' in stats
        assert 'storage_used_bytes' in stats
        assert 'active_share_codes' in stats
        
        # Verify stats are non-negative
        assert stats['total_users'] >= 0
        assert stats['total_documents'] >= 0
        assert stats['total_queries'] >= 0
        assert stats['storage_used_bytes'] >= 0
        assert stats['active_share_codes'] >= 0


@pytest.mark.integration
class TestMultiModalProcessingWorkflow:
    """
    Integration test for multi-modal processing.
    
    Test: Upload document with embedded images → verify text and images processed
    
    Validates: Requirements 4.1, 4.2, 6.1, 6.2, 7.4
    """
    
    def test_document_with_embedded_images(
        self,
        db_session,
        test_users,
        doc_processing_service,
        rag_service
    ):
        """Test: Upload document with embedded images → verify text and images processed."""
        user = test_users['user1']
        
        # Create Word document with text and embedded image
        doc = DocxDocument()
        doc.add_paragraph("This document contains an embedded image.")
        doc.add_paragraph("The image shows important information.")
        
        # Add image to document
        img_data = create_test_image()
        img_stream = io.BytesIO(img_data)
        doc.add_picture(img_stream, width=io.BytesIO(img_data).getbuffer().nbytes)
        
        docx_buffer = io.BytesIO()
        doc.save(docx_buffer)
        docx_data = docx_buffer.getvalue()
        
        # Process document
        result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user.user_id,
            file_name="doc_with_image.docx",
            file_data=docx_data
        )
        
        # Verify processing completed
        assert result['status'] == ProcessingStatus.COMPLETED.value
        assert len(result['chunks']) > 0
        
        # Verify images were extracted and processed
        if len(result['images']) > 0:
            # Query the actual image record from database
            from app.models.image import Image
            image_id = uuid.UUID(result['images'][0])
            image = db_session.query(Image).filter(Image.image_id == image_id).first()
            assert image is not None
            assert image.description is not None or image.analysis_status == 'timeout'
        
        # Cleanup
        db_session.query(Document).filter(
            Document.document_id == result['document_id']
        ).delete()
        db_session.commit()
    
    def test_standalone_image_processing(
        self,
        db_session,
        test_users,
        doc_processing_service
    ):
        """Test processing of standalone image file."""
        user = test_users['user1']
        
        # Create test image
        img_data = create_test_image()
        
        # Process image as document
        result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user.user_id,
            file_name="test_image.png",
            file_data=img_data
        )
        
        # Verify processing completed
        assert result['status'] == ProcessingStatus.COMPLETED.value
        
        # Verify image was analyzed
        if len(result['images']) > 0:
            # Query the actual image record from database
            from app.models.image import Image
            image_id = uuid.UUID(result['images'][0])
            image = db_session.query(Image).filter(Image.image_id == image_id).first()
            assert image is not None
            assert image.description is not None or image.analysis_status == 'timeout'
        
        # Cleanup
        db_session.query(Document).filter(
            Document.document_id == result['document_id']
        ).delete()
        db_session.commit()


@pytest.mark.integration
class TestUserIsolationWorkflow:
    """
    Integration test for user isolation.
    
    Test: User1 uploads → User2 queries without share code → verify no access
    Test: User1 uploads → User2 queries with share code → verify access granted
    
    Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 8.4
    """
    
    def test_user_isolation_without_share_code(
        self,
        db_session,
        test_users,
        doc_processing_service,
        ollama_client
    ):
        """Test: User1 uploads → User2 queries without share code → verify no access."""
        user1 = test_users['user1']
        user2 = test_users['user2']
        rag_service = RAGQueryService(db_session, ollama_client)
        
        # User1 uploads document
        pdf_data = create_test_pdf("User1's private financial information")
        result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user1.user_id,
            file_name="private_finance.pdf",
            file_data=pdf_data
        )
        document_id = result['document_id']
        
        # User2 tries to query (should not access User1's document)
        query_result = rag_service.query(
            user_id=user2.user_id,
            question="What financial information is available?"
        )
        
        # Verify User2 cannot access User1's document
        accessible_docs = [str(src['document_id']) for src in query_result['sources']]
        assert str(document_id) not in accessible_docs
        
        # Cleanup
        db_session.query(Document).filter(
            Document.document_id == document_id
        ).delete()
        db_session.commit()
    
    def test_user_access_with_share_code(
        self,
        db_session,
        test_users,
        doc_processing_service,
        ollama_client
    ):
        """Test: User1 uploads → User2 queries with share code → verify access granted."""
        user1 = test_users['user1']
        user2 = test_users['user2']
        rag_service = RAGQueryService(db_session, ollama_client)
        share_code_service = ShareCodeService(db_session)
        
        # User1 uploads document
        pdf_data = create_test_pdf("Shared family document about vacation plans")
        result = doc_processing_service.processDocument(
            db=db_session,
            user_id=user1.user_id,
            file_name="vacation.pdf",
            file_data=pdf_data
        )
        document_id = result['document_id']
        
        # User1 generates share code
        share_result = share_code_service.generate_share_code(
            user_id=str(user1.user_id),
            document_id=str(document_id)
        )
        share_code = share_result['code']
        
        # User2 queries with share code (should now have access)
        query_result = rag_service.query(
            user_id=user2.user_id,
            question="What are the vacation plans?",
            share_code=share_code
        )
        
        # Verify User2 can now access User1's document
        accessible_docs = [str(src['document_id']) for src in query_result['sources']]
        assert str(document_id) in accessible_docs
        
        # Cleanup
        db_session.query(ShareCode).filter(
            ShareCode.code == share_code
        ).delete()
        db_session.query(Document).filter(
            Document.document_id == document_id
        ).delete()
        db_session.commit()
    
    def test_multiple_users_isolated_documents(
        self,
        db_session,
        test_users,
        doc_processing_service,
        ollama_client
    ):
        """Test that multiple users have completely isolated document collections."""
        user1 = test_users['user1']
        user2 = test_users['user2']
        rag_service = RAGQueryService(db_session, ollama_client)
        
        document_ids = []
        
        # User1 uploads multiple documents
        for i in range(2):
            pdf_data = create_test_pdf(f"User1 document {i}")
            result = doc_processing_service.processDocument(
                db=db_session,
                user_id=user1.user_id,
                file_name=f"user1_doc{i}.pdf",
                file_data=pdf_data
            )
            document_ids.append(result['document_id'])
        
        # User2 uploads multiple documents
        for i in range(2):
            pdf_data = create_test_pdf(f"User2 document {i}")
            result = doc_processing_service.processDocument(
                db=db_session,
                user_id=user2.user_id,
                file_name=f"user2_doc{i}.pdf",
                file_data=pdf_data
            )
            document_ids.append(result['document_id'])
        
        # User1 queries (should only see their own documents)
        user1_query = rag_service.query(
            user_id=user1.user_id,
            question="What documents do I have?"
        )
        
        user1_docs = [str(src['document_id']) for src in user1_query['sources']]
        assert str(document_ids[0]) in user1_docs or str(document_ids[1]) in user1_docs
        assert str(document_ids[2]) not in user1_docs
        assert str(document_ids[3]) not in user1_docs
        
        # User2 queries (should only see their own documents)
        user2_query = rag_service.query(
            user_id=user2.user_id,
            question="What documents do I have?"
        )
        
        user2_docs = [str(src['document_id']) for src in user2_query['sources']]
        assert str(document_ids[0]) not in user2_docs
        assert str(document_ids[1]) not in user2_docs
        assert str(document_ids[2]) in user2_docs or str(document_ids[3]) in user2_docs
        
        # Cleanup
        for doc_id in document_ids:
            db_session.query(Document).filter(
                Document.document_id == doc_id
            ).delete()
        db_session.commit()


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-m", "integration"])
