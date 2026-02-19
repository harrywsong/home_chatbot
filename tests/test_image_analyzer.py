"""
Unit tests for image analyzer service.

Tests cover:
- Image analysis with different image types
- Image classification
- OCR text extraction
- Structured data extraction (receipts and certificates)
- Timeout handling
- Error handling
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from app.services.image_analyzer import (
    ImageAnalyzer,
    ImageType,
    ImageAnalysisError
)
from app.services.ollama_client import OllamaServiceUnavailableError


@pytest.fixture
def mock_ollama_client():
    """Create a mock Ollama client."""
    return Mock()


@pytest.fixture
def image_analyzer(mock_ollama_client):
    """Create an ImageAnalyzer instance with mocked client."""
    return ImageAnalyzer(ollama_client=mock_ollama_client)


@pytest.fixture
def sample_image_data():
    """Create sample image data."""
    return b"fake_image_data_bytes"


class TestImageAnalyzer:
    """Test suite for ImageAnalyzer class."""
    
    def test_analyze_image_with_receipt(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test analyzing a receipt image."""
        # Mock vision response
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': """This is a receipt from Target store.
Date: 12/15/2023
Total: $45.99
Items: Milk $3.99, Bread $2.50, Eggs $4.99"""
        }
        
        result = image_analyzer.analyzeImage(sample_image_data, ImageType.RECEIPT)
        
        assert result['analysis_status'] == 'completed'
        assert result['image_type'] == 'receipt'
        assert result['description'] is not None
        assert result['structured_data'] is not None
        assert 'total' in result['structured_data']
        assert result['structured_data']['total'] == 45.99
    
    def test_analyze_image_with_certificate(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test analyzing a certificate image."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': """Certificate of Achievement
Issued to: John Doe
Issued by: ABC University
Issue date: June 1, 2023
Certificate number: CERT-12345"""
        }
        
        result = image_analyzer.analyzeImage(sample_image_data, ImageType.CERTIFICATE)
        
        assert result['analysis_status'] == 'completed'
        assert result['image_type'] == 'certificate'
        assert result['structured_data'] is not None
        assert result['structured_data']['issued_to'] == 'John Doe'
        assert result['structured_data']['certificate_number'] == 'CERT-12345'
    
    def test_analyze_image_with_embedded_type(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test analyzing an embedded image (chart/diagram)."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'This is a bar chart showing sales data for Q4 2023. The chart displays monthly revenue.'
        }
        
        result = image_analyzer.analyzeImage(sample_image_data, ImageType.EMBEDDED)
        
        assert result['analysis_status'] == 'completed'
        assert result['image_type'] == 'embedded'
        assert result['description'] is not None
        assert 'chart' in result['description'].lower()
    
    def test_analyze_image_with_standalone_type(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test analyzing a standalone image."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'A photo of a sunset over the ocean with orange and pink colors in the sky.'
        }
        
        result = image_analyzer.analyzeImage(sample_image_data, ImageType.STANDALONE)
        
        assert result['analysis_status'] == 'completed'
        assert result['image_type'] == 'standalone'
        assert result['description'] is not None
    
    def test_analyze_image_auto_classification(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test image analysis with automatic classification."""
        # Mock classification response
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'RECEIPT - This is a purchase receipt'},
            {'description': 'Receipt from Store. Total: $25.00'}
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['image_type'] == 'receipt'
        assert result['analysis_status'] == 'completed'
    
    def test_analyze_image_with_timeout(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test image analysis timeout handling."""
        # Mock timeout error
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'STANDALONE'},
            OllamaServiceUnavailableError("Request timed out")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['analysis_status'] == 'timeout'
        assert result['description'] is None
        assert result['confidence'] == 0.0
    
    def test_analyze_image_with_empty_data(self, image_analyzer):
        """Test analyzing empty image data raises error."""
        with pytest.raises(ImageAnalysisError, match="Image data cannot be empty"):
            image_analyzer.analyzeImage(b"")
    
    def test_classify_image_as_receipt(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test classifying an image as a receipt."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'RECEIPT - This is a purchase receipt from a store'
        }
        
        result = image_analyzer.classifyImage(sample_image_data)
        
        assert result['type'] == ImageType.RECEIPT
        assert result['confidence'] > 0.8
    
    def test_classify_image_as_certificate(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test classifying an image as a certificate."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'CERTIFICATE - This is an official certificate document'
        }
        
        result = image_analyzer.classifyImage(sample_image_data)
        
        assert result['type'] == ImageType.CERTIFICATE
        assert result['confidence'] > 0.8
    
    def test_classify_image_as_embedded(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test classifying an image as embedded (chart/diagram)."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'EMBEDDED - This is a chart showing data trends'
        }
        
        result = image_analyzer.classifyImage(sample_image_data)
        
        assert result['type'] == ImageType.EMBEDDED
        assert result['confidence'] > 0.7
    
    def test_classify_image_as_standalone(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test classifying an image as standalone."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'STANDALONE - This is a photograph'
        }
        
        result = image_analyzer.classifyImage(sample_image_data)
        
        assert result['type'] == ImageType.STANDALONE
        assert result['confidence'] > 0.6
    
    def test_classify_image_with_error_defaults_to_standalone(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that classification errors default to standalone type."""
        mock_ollama_client.analyze_image_with_vision.side_effect = Exception("Vision model error")
        
        result = image_analyzer.classifyImage(sample_image_data)
        
        assert result['type'] == ImageType.STANDALONE
        assert result['confidence'] == 0.5
    
    def test_extract_ocr_text_with_text_indicators(self, image_analyzer):
        """Test OCR text extraction when text indicators are present."""
        description = "The image shows a sign. The text says 'Welcome to our store'."
        
        ocr_text = image_analyzer._extractOCRText(description)
        
        assert ocr_text is not None
        assert 'Welcome to our store' in ocr_text
    
    def test_extract_ocr_text_without_text_indicators(self, image_analyzer):
        """Test OCR text extraction when no text indicators are present."""
        description = "A photo of a landscape with mountains and trees."
        
        ocr_text = image_analyzer._extractOCRText(description)
        
        assert ocr_text is None
    
    def test_parse_receipt_data_complete(self, image_analyzer):
        """Test parsing complete receipt data."""
        description = """Receipt from Walmart
Date: 01/15/2024
Total: $123.45
Items: Groceries, Electronics"""
        
        receipt_data = image_analyzer._parseReceiptData(description)
        
        assert receipt_data is not None
        assert receipt_data['merchant'] == 'Walmart'
        assert receipt_data['date'] == '01/15/2024'
        assert receipt_data['total'] == 123.45
        assert receipt_data['currency'] == 'USD'
    
    def test_parse_receipt_data_partial(self, image_analyzer):
        """Test parsing partial receipt data."""
        description = "Store: Target. Total amount: $50.00"
        
        receipt_data = image_analyzer._parseReceiptData(description)
        
        assert receipt_data is not None
        assert receipt_data['merchant'] == 'Target'
        assert receipt_data['total'] == 50.00
    
    def test_parse_receipt_data_with_no_data(self, image_analyzer):
        """Test parsing receipt data when no data is present."""
        description = "This is just a random image with no receipt information."
        
        receipt_data = image_analyzer._parseReceiptData(description)
        
        assert receipt_data is None
    
    def test_parse_certificate_data_complete(self, image_analyzer):
        """Test parsing complete certificate data."""
        description = """Certificate of Completion
Issued to: Jane Smith
Issued by: Tech Academy
Issue date: March 15, 2024
Certificate number: CERT-2024-001"""
        
        cert_data = image_analyzer._parseCertificateData(description)
        
        assert cert_data is not None
        assert cert_data['type'] == 'Completion'
        assert cert_data['issued_to'] == 'Jane Smith'
        assert cert_data['issued_by'] == 'Tech Academy'
        assert cert_data['issue_date'] == 'March 15, 2024'
        assert cert_data['certificate_number'] == 'CERT-2024-001'
    
    def test_parse_certificate_data_partial(self, image_analyzer):
        """Test parsing partial certificate data."""
        description = "Awarded to: John Doe. From: University of Example."
        
        cert_data = image_analyzer._parseCertificateData(description)
        
        assert cert_data is not None
        assert cert_data['issued_to'] == 'John Doe'
        assert cert_data['issued_by'] == 'University of Example'
    
    def test_parse_certificate_data_with_no_data(self, image_analyzer):
        """Test parsing certificate data when no data is present."""
        description = "This is just a random photo with no certificate information."
        
        cert_data = image_analyzer._parseCertificateData(description)
        
        # Should return None or empty dict since no certificate patterns match
        assert cert_data is None or len(cert_data) == 0
    
    def test_build_prompt_for_receipt(self, image_analyzer):
        """Test building prompt for receipt analysis."""
        prompt = image_analyzer._buildPrompt(ImageType.RECEIPT)
        
        assert 'receipt' in prompt.lower()
        assert 'merchant' in prompt.lower()
        assert 'total' in prompt.lower()
    
    def test_build_prompt_for_certificate(self, image_analyzer):
        """Test building prompt for certificate analysis."""
        prompt = image_analyzer._buildPrompt(ImageType.CERTIFICATE)
        
        assert 'certificate' in prompt.lower()
        assert 'issued to' in prompt.lower()
        assert 'issued by' in prompt.lower()
    
    def test_build_prompt_for_embedded(self, image_analyzer):
        """Test building prompt for embedded image analysis."""
        prompt = image_analyzer._buildPrompt(ImageType.EMBEDDED)
        
        assert 'describe' in prompt.lower()
        assert 'text' in prompt.lower()
    
    def test_build_prompt_for_standalone(self, image_analyzer):
        """Test building prompt for standalone image analysis."""
        prompt = image_analyzer._buildPrompt(ImageType.STANDALONE)
        
        assert 'describe' in prompt.lower()
        assert 'text' in prompt.lower()
    
    def test_analyze_image_handles_general_exception(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that general exceptions are handled gracefully."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'STANDALONE'},
            Exception("Unexpected error")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['analysis_status'] == 'failed'
        assert result['description'] is None
        assert result['confidence'] == 0.0


class TestImageAnalyzerIntegration:
    """Integration tests for ImageAnalyzer (require actual Ollama service)."""
    
    @pytest.mark.integration
    def test_analyze_real_image_requires_ollama(self):
        """
        Integration test for analyzing a real image.
        
        This test requires Ollama service to be running with a vision model.
        Skipped in unit tests.
        """
        pytest.skip("Integration test - requires Ollama service")
