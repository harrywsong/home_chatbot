"""
Tests for image analysis timeout handling.

This module tests the timeout behavior of image analysis, ensuring that:
- Vision model calls timeout after 30 seconds
- Document processing continues if image analysis fails
- Images are marked as "analysis pending" on timeout
"""

import pytest
from unittest.mock import Mock, patch
from app.services.image_analyzer import ImageAnalyzer, ImageType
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


class TestImageAnalysisTimeout:
    """Test suite for image analysis timeout handling."""
    
    def test_timeout_sets_analysis_status_to_timeout(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout sets analysis_status to 'timeout'."""
        # Mock timeout error during classification
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'STANDALONE'},
            OllamaServiceUnavailableError("Request timed out after 30 seconds")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['analysis_status'] == 'timeout'
    
    def test_timeout_returns_none_for_description(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout returns None for description."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'RECEIPT'},
            OllamaServiceUnavailableError("Timeout")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['description'] is None
    
    def test_timeout_returns_none_for_ocr_text(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout returns None for OCR text."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'CERTIFICATE'},
            OllamaServiceUnavailableError("Timeout")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['ocr_text'] is None
    
    def test_timeout_returns_none_for_structured_data(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout returns None for structured data."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'RECEIPT'},
            OllamaServiceUnavailableError("Timeout")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['structured_data'] is None
    
    def test_timeout_returns_zero_confidence(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout returns 0.0 confidence."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'STANDALONE'},
            OllamaServiceUnavailableError("Timeout")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['confidence'] == 0.0
    
    def test_timeout_preserves_image_type(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout preserves the classified image type."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'RECEIPT - This is a receipt'},
            OllamaServiceUnavailableError("Timeout")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['image_type'] == 'receipt'
        assert result['analysis_status'] == 'timeout'
    
    def test_timeout_with_pre_classified_type(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test timeout handling when image type is pre-classified."""
        mock_ollama_client.analyze_image_with_vision.side_effect = OllamaServiceUnavailableError("Timeout")
        
        result = image_analyzer.analyzeImage(sample_image_data, ImageType.CERTIFICATE)
        
        assert result['image_type'] == 'certificate'
        assert result['analysis_status'] == 'timeout'
        assert result['description'] is None
    
    def test_timeout_uses_30_second_timeout(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that vision model calls use 30 second timeout."""
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'Test description'
        }
        
        image_analyzer.analyzeImage(sample_image_data, ImageType.STANDALONE)
        
        # Verify timeout parameter was passed
        call_args = mock_ollama_client.analyze_image_with_vision.call_args
        assert call_args[1]['timeout'] == 30.0
    
    def test_classification_timeout_defaults_to_standalone(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that classification timeout defaults to standalone type."""
        mock_ollama_client.analyze_image_with_vision.side_effect = Exception("Classification failed")
        
        result = image_analyzer.classifyImage(sample_image_data)
        
        assert result['type'] == ImageType.STANDALONE
        assert result['confidence'] == 0.5
    
    def test_timeout_during_analysis_after_classification(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test timeout during analysis after successful classification."""
        # First call (classification) succeeds, second call (analysis) times out
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'RECEIPT - Purchase receipt'},
            OllamaServiceUnavailableError("Analysis timed out")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['image_type'] == 'receipt'
        assert result['analysis_status'] == 'timeout'
        assert result['description'] is None


class TestImageAnalysisFailureHandling:
    """Test suite for general failure handling in image analysis."""
    
    def test_general_exception_sets_status_to_failed(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that general exceptions set analysis_status to 'failed'."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'STANDALONE'},
            Exception("Unexpected error")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['analysis_status'] == 'failed'
    
    def test_failed_analysis_returns_none_values(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that failed analysis returns None for all data fields."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'RECEIPT'},
            RuntimeError("Vision model crashed")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['description'] is None
        assert result['ocr_text'] is None
        assert result['structured_data'] is None
        assert result['confidence'] == 0.0
    
    def test_failed_analysis_preserves_image_type(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that failed analysis preserves the image type."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'CERTIFICATE'},
            ValueError("Invalid response")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['image_type'] == 'certificate'
        assert result['analysis_status'] == 'failed'
    
    def test_service_unavailable_during_classification(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test handling when service is unavailable during classification."""
        mock_ollama_client.analyze_image_with_vision.side_effect = OllamaServiceUnavailableError("Service down")
        
        # Should not raise exception
        result = image_analyzer.analyzeImage(sample_image_data)
        
        assert result['analysis_status'] in ['timeout', 'failed']
    
    def test_empty_response_from_vision_model(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test handling of empty response from vision model."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'STANDALONE'},
            {'description': ''}  # Empty description
        ]
        
        # Should handle gracefully
        result = image_analyzer.analyzeImage(sample_image_data)
        
        # Empty description should be treated as valid but minimal data
        assert result is not None


class TestTimeoutConfiguration:
    """Test suite for timeout configuration."""
    
    def test_default_timeout_is_30_seconds(self):
        """Test that default vision timeout is 30 seconds."""
        analyzer = ImageAnalyzer()
        
        assert analyzer.vision_timeout == 30.0
    
    def test_timeout_can_be_configured(self):
        """Test that timeout can be configured."""
        analyzer = ImageAnalyzer()
        analyzer.vision_timeout = 60.0
        
        assert analyzer.vision_timeout == 60.0
    
    def test_classify_image_uses_configured_timeout(self, mock_ollama_client, sample_image_data):
        """Test that classifyImage uses the configured timeout."""
        analyzer = ImageAnalyzer(ollama_client=mock_ollama_client)
        analyzer.vision_timeout = 45.0
        
        mock_ollama_client.analyze_image_with_vision.return_value = {
            'description': 'RECEIPT'
        }
        
        analyzer.classifyImage(sample_image_data)
        
        call_args = mock_ollama_client.analyze_image_with_vision.call_args
        assert call_args[1]['timeout'] == 45.0


class TestContinueProcessingOnTimeout:
    """Test that document processing can continue when image analysis times out."""
    
    def test_timeout_allows_document_processing_to_continue(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout doesn't block document processing."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'EMBEDDED'},
            OllamaServiceUnavailableError("Timeout")
        ]
        
        # This should complete without raising an exception
        result = image_analyzer.analyzeImage(sample_image_data)
        
        # Result should indicate timeout but be usable
        assert result is not None
        assert result['analysis_status'] == 'timeout'
        assert result['image_type'] is not None
    
    def test_multiple_images_with_mixed_timeout_results(self, image_analyzer, mock_ollama_client):
        """Test processing multiple images where some timeout and some succeed."""
        images = [b"image1", b"image2", b"image3"]
        
        # First image succeeds, second times out, third succeeds
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'STANDALONE'},
            {'description': 'Image 1 description'},
            {'description': 'RECEIPT'},
            OllamaServiceUnavailableError("Timeout"),
            {'description': 'EMBEDDED'},
            {'description': 'Image 3 description'}
        ]
        
        results = []
        for img in images:
            result = image_analyzer.analyzeImage(img)
            results.append(result)
        
        # First image should succeed
        assert results[0]['analysis_status'] == 'completed'
        
        # Second image should timeout
        assert results[1]['analysis_status'] == 'timeout'
        
        # Third image should succeed
        assert results[2]['analysis_status'] == 'completed'
    
    def test_timeout_result_can_be_stored_in_database(self, image_analyzer, mock_ollama_client, sample_image_data):
        """Test that timeout result structure is suitable for database storage."""
        mock_ollama_client.analyze_image_with_vision.side_effect = [
            {'description': 'CERTIFICATE'},
            OllamaServiceUnavailableError("Timeout")
        ]
        
        result = image_analyzer.analyzeImage(sample_image_data)
        
        # Verify all expected fields are present
        assert 'description' in result
        assert 'ocr_text' in result
        assert 'image_type' in result
        assert 'structured_data' in result
        assert 'confidence' in result
        assert 'analysis_status' in result
        
        # Verify values are database-compatible (None or valid types)
        assert result['description'] is None or isinstance(result['description'], str)
        assert result['ocr_text'] is None or isinstance(result['ocr_text'], str)
        assert isinstance(result['image_type'], str)
        assert result['structured_data'] is None or isinstance(result['structured_data'], dict)
        assert isinstance(result['confidence'], (int, float))
        assert isinstance(result['analysis_status'], str)
