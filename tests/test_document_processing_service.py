"""
Unit tests for document processing service.

Tests the complete document processing workflow including:
- Document creation and status management
- Content extraction routing
- Image processing
- Text chunking
- Embedding generation
- Error handling and rollback
"""

import pytest
import uuid
from unittest.mock import Mock, MagicMock, patch
from sqlalchemy.orm import Session

from app.services.document_processing_service import (
    DocumentProcessingService,
    DocumentProcessingError
)
from app.models.document import Document, FileType, ProcessingStatus
from app.models.chunk import VectorChunk
from app.models.image import Image


class TestDocumentProcessingService:
    """Test document processing service."""
    
    @pytest.fixture
    def mock_db(self):
        """Create mock database session."""
        db = Mock(spec=Session)
        db.add = Mock()
        db.commit = Mock()
        db.rollback = Mock()
        db.query = Mock()
        return db
    
    @pytest.fixture
    def mock_ollama_client(self):
        """Create mock Ollama client."""
        client = Mock()
        # Mock embedding generation - return 768-dimensional vector
        client.generate_embedding = Mock(return_value=[0.1] * 768)
        return client
    
    @pytest.fixture
    def mock_image_analyzer(self):
        """Create mock image analyzer."""
        analyzer = Mock()
        analyzer.analyzeImage = Mock(return_value={
            'description': 'Test image description',
            'ocr_text': 'Test OCR text',
            'image_type': 'standalone',
            'structured_data': None,
            'confidence': 0.9
        })
        return analyzer
    
    @pytest.fixture
    def service(self, mock_ollama_client, mock_image_analyzer):
        """Create document processing service with mocked dependencies."""
        return DocumentProcessingService(
            ollama_client=mock_ollama_client,
            image_analyzer=mock_image_analyzer
        )
    
    def test_process_text_document_success(self, service, mock_db):
        """Test successful processing of a text document."""
        user_id = uuid.uuid4()
        file_name = "test.txt"
        file_data = b"This is a test document. It has multiple sentences. This should be chunked properly."
        
        result = service.processDocument(
            db=mock_db,
            user_id=user_id,
            file_name=file_name,
            file_data=file_data
        )
        
        # Verify result
        assert result['status'] == ProcessingStatus.COMPLETED.value
        assert result['document_id'] is not None
        assert result['error'] is None
        assert len(result['chunks']) > 0
        
        # Verify database operations
        assert mock_db.add.called
        assert mock_db.commit.called
    
    def test_process_document_with_validation_error(self, service, mock_db):
        """Test processing with invalid file type."""
        user_id = uuid.uuid4()
        file_name = "test.invalid"
        file_data = b"test data"
        
        result = service.processDocument(
            db=mock_db,
            user_id=user_id,
            file_name=file_name,
            file_data=file_data
        )
        
        # Verify result shows failure
        assert result['status'] == ProcessingStatus.FAILED.value
        assert result['error'] is not None
        assert 'Unsupported file type' in result['error']
    
    def test_process_document_sets_failed_on_error(self, service, mock_db):
        """Test that document status is set to FAILED on processing error."""
        user_id = uuid.uuid4()
        file_name = "test.txt"
        file_data = b"test content"
        
        # Mock Ollama client to raise error
        service.ollama_client.generate_embedding = Mock(
            side_effect=Exception("Embedding failed")
        )
        
        result = service.processDocument(
            db=mock_db,
            user_id=user_id,
            file_name=file_name,
            file_data=file_data
        )
        
        # Verify failure handling
        assert result['status'] == ProcessingStatus.FAILED.value
        assert result['error'] is not None
    
    def test_extract_content_routes_correctly(self, service):
        """Test that content extraction routes to correct parser."""
        # Test PDF routing
        with patch('app.services.document_processing_service.extractPDFContent') as mock_pdf:
            mock_pdf.return_value = {'text': 'test', 'images': [], 'metadata': {}}
            service._extractContent(b"pdf data", FileType.PDF)
            assert mock_pdf.called
        
        # Test DOCX routing
        with patch('app.services.document_processing_service.extractWordContent') as mock_docx:
            mock_docx.return_value = {'text': 'test', 'images': [], 'metadata': {}}
            service._extractContent(b"docx data", FileType.DOCX)
            assert mock_docx.called
        
        # Test XLSX routing
        with patch('app.services.document_processing_service.extractExcelContent') as mock_xlsx:
            mock_xlsx.return_value = {'text': 'test', 'sheets': [], 'metadata': {}}
            service._extractContent(b"xlsx data", FileType.XLSX)
            assert mock_xlsx.called
        
        # Test TXT routing
        with patch('app.services.document_processing_service.extractTextContent') as mock_txt:
            mock_txt.return_value = {'text': 'test', 'metadata': {}}
            service._extractContent(b"txt data", FileType.TXT)
            assert mock_txt.called
    
    def test_process_image_creates_record(self, service, mock_db):
        """Test that image processing creates proper image record."""
        document_id = uuid.uuid4()
        owner_id = uuid.uuid4()
        image_data = b"fake image data"
        
        image_record = service._processImage(
            db=mock_db,
            document_id=document_id,
            owner_id=owner_id,
            image_data=image_data,
            image_format='png',
            page_number=1
        )
        
        # Verify image record
        assert image_record.document_id == document_id
        assert image_record.owner_id == owner_id
        assert image_record.image_data == image_data
        assert image_record.format == 'png'
        assert image_record.description == 'Test image description'
        
        # Verify database add was called
        assert mock_db.add.called
    
    def test_set_document_failed_updates_status(self, service, mock_db):
        """Test that _setDocumentFailed updates document status correctly."""
        document_id = uuid.uuid4()
        error_message = "Test error message"
        
        # Mock document query
        mock_document = Mock(spec=Document)
        mock_query = Mock()
        mock_query.filter.return_value.first.return_value = mock_document
        mock_db.query.return_value = mock_query
        
        service._setDocumentFailed(mock_db, document_id, error_message)
        
        # Verify status was set to FAILED
        assert mock_document.status == ProcessingStatus.FAILED
        assert mock_document.error_message == error_message
        assert mock_db.commit.called


class TestDocumentProcessingIntegration:
    """Integration tests for document processing (requires database)."""
    
    @pytest.mark.integration
    def test_process_small_text_document_end_to_end(self):
        """
        Integration test for processing a small text document.
        
        This test requires:
        - Database connection
        - Ollama service running
        
        Skip if not in integration test mode.
        """
        pytest.skip("Integration test - requires database and Ollama service")
