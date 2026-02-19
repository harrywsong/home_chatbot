"""
Image analysis service using Ollama vision models.

This module provides image analysis capabilities including:
- Natural language description generation
- OCR text extraction
- Image type classification (receipt, certificate, embedded, standalone)
- Structured data extraction from receipts and certificates
"""

import logging
import re
from typing import Dict, Optional, Any
from enum import Enum

from app.services.ollama_client import OllamaClient, OllamaServiceUnavailableError

logger = logging.getLogger(__name__)


class ImageType(str, Enum):
    """Types of images that can be analyzed."""
    RECEIPT = "receipt"
    CERTIFICATE = "certificate"
    EMBEDDED = "embedded"
    STANDALONE = "standalone"


class ImageAnalysisError(Exception):
    """Exception raised for image analysis errors."""
    pass


class ImageAnalyzer:
    """Analyzes images using Ollama vision models."""
    
    def __init__(self, ollama_client: Optional[OllamaClient] = None):
        """
        Initialize image analyzer.
        
        Args:
            ollama_client: Optional OllamaClient instance (creates new if not provided)
        """
        self.ollama_client = ollama_client or OllamaClient()
        self.vision_timeout = 30.0  # 30 second timeout for vision model calls
    
    def analyzeImage(
        self, 
        image_data: bytes, 
        image_type: Optional[ImageType] = None
    ) -> Dict[str, Any]:
        """
        Analyze image using Ollama vision model.
        
        This function generates a natural language description, extracts OCR text,
        classifies the image type, and extracts structured data if applicable.
        
        Args:
            image_data: Raw image bytes
            image_type: Optional pre-classified image type (auto-detects if None)
            
        Returns:
            Dictionary containing:
                - description: Natural language description
                - ocr_text: Extracted text (if present)
                - image_type: Classified image type
                - structured_data: Receipt or certificate data (if applicable)
                - confidence: Confidence score (0.0 to 1.0)
                - analysis_status: "completed", "timeout", or "failed"
                
        Raises:
            ImageAnalysisError: If image analysis fails critically
            
        Requirements: 6.1, 6.2, 13.4
        """
        if not image_data:
            raise ImageAnalysisError("Image data cannot be empty")
        
        try:
            # Step 1: Classify image type if not provided
            if image_type is None:
                classification = self.classifyImage(image_data)
                image_type = classification['type']
                confidence = classification['confidence']
            else:
                confidence = 0.8  # Default confidence for pre-classified images
            
            # Step 2: Build prompt based on image type
            prompt = self._buildPrompt(image_type)
            
            # Step 3: Call Ollama vision model with timeout
            try:
                vision_response = self.ollama_client.analyze_image_with_vision(
                    image_data=image_data,
                    prompt=prompt,
                    timeout=self.vision_timeout
                )
                description = vision_response['description']
                analysis_status = "completed"
            except OllamaServiceUnavailableError as e:
                # Handle timeout gracefully - continue processing without image analysis
                logger.warning(f"Image analysis timed out or failed: {str(e)}")
                return {
                    'description': None,
                    'ocr_text': None,
                    'image_type': image_type.value if image_type else None,
                    'structured_data': None,
                    'confidence': 0.0,
                    'analysis_status': 'timeout'
                }
            
            # Step 4: Extract OCR text if present
            ocr_text = self._extractOCRText(description)
            
            # Step 5: Extract structured data based on type
            structured_data = None
            if image_type == ImageType.RECEIPT:
                structured_data = self._parseReceiptData(description)
            elif image_type == ImageType.CERTIFICATE:
                structured_data = self._parseCertificateData(description)
            
            return {
                'description': description,
                'ocr_text': ocr_text,
                'image_type': image_type.value,
                'structured_data': structured_data,
                'confidence': confidence,
                'analysis_status': analysis_status
            }
            
        except OllamaServiceUnavailableError:
            # Already handled above, but catch again for safety
            return {
                'description': None,
                'ocr_text': None,
                'image_type': image_type.value if image_type else None,
                'structured_data': None,
                'confidence': 0.0,
                'analysis_status': 'timeout'
            }
        except Exception as e:
            logger.error(f"Image analysis failed: {str(e)}")
            # Continue processing - mark as analysis pending
            return {
                'description': None,
                'ocr_text': None,
                'image_type': image_type.value if image_type else None,
                'structured_data': None,
                'confidence': 0.0,
                'analysis_status': 'failed'
            }
    
    def classifyImage(self, image_data: bytes) -> Dict[str, Any]:
        """
        Classify image type using vision model.
        
        Args:
            image_data: Raw image bytes
            
        Returns:
            Dictionary containing:
                - type: ImageType enum value
                - confidence: Confidence score (0.0 to 1.0)
                - suggested_tags: List of suggested tags
                
        Requirements: 6.1
        """
        if not image_data:
            raise ImageAnalysisError("Image data cannot be empty")
        
        prompt = """Classify this image into one of these categories:
1. RECEIPT - A purchase receipt or invoice
2. CERTIFICATE - A certificate, diploma, or official document
3. EMBEDDED - An image embedded in a document (chart, diagram, photo)
4. STANDALONE - A standalone image or photo

Respond with just the category name (RECEIPT, CERTIFICATE, EMBEDDED, or STANDALONE) and a brief explanation."""
        
        try:
            response = self.ollama_client.analyze_image_with_vision(
                image_data=image_data,
                prompt=prompt,
                timeout=self.vision_timeout
            )
            
            description = response['description'].upper()
            
            # Determine image type from response
            if 'RECEIPT' in description or 'INVOICE' in description:
                image_type = ImageType.RECEIPT
                confidence = 0.9
            elif 'CERTIFICATE' in description or 'DIPLOMA' in description:
                image_type = ImageType.CERTIFICATE
                confidence = 0.9
            elif 'EMBEDDED' in description or 'CHART' in description or 'DIAGRAM' in description:
                image_type = ImageType.EMBEDDED
                confidence = 0.8
            else:
                image_type = ImageType.STANDALONE
                confidence = 0.7
            
            # Extract suggested tags
            suggested_tags = []
            if 'receipt' in description.lower():
                suggested_tags.append('receipt')
            if 'certificate' in description.lower():
                suggested_tags.append('certificate')
            if 'document' in description.lower():
                suggested_tags.append('document')
            
            return {
                'type': image_type,
                'confidence': confidence,
                'suggested_tags': suggested_tags
            }
            
        except Exception as e:
            logger.warning(f"Image classification failed, defaulting to STANDALONE: {str(e)}")
            return {
                'type': ImageType.STANDALONE,
                'confidence': 0.5,
                'suggested_tags': []
            }
    
    def _buildPrompt(self, image_type: ImageType) -> str:
        """
        Build analysis prompt based on image type.
        
        Args:
            image_type: Type of image being analyzed
            
        Returns:
            Prompt string for vision model
        """
        if image_type == ImageType.RECEIPT:
            return """Analyze this receipt image in detail. Extract and provide:
1. Merchant/store name
2. Date of purchase
3. Total amount and currency
4. Line items with descriptions and prices (if visible)
5. Any other visible text

Provide a natural language description of the receipt."""
        
        elif image_type == ImageType.CERTIFICATE:
            return """Analyze this certificate image in detail. Extract and provide:
1. Type of certificate
2. Issued to (recipient name)
3. Issued by (issuing organization)
4. Issue date
5. Expiry date (if present)
6. Certificate number (if present)
7. Any other visible text

Provide a natural language description of the certificate."""
        
        elif image_type == ImageType.EMBEDDED or image_type == ImageType.STANDALONE:
            return """Describe this image in detail. Include:
1. What the image shows
2. Any visible text (extract all text you can see)
3. Key elements, colors, and composition
4. Context or purpose of the image

If there is any text visible in the image, extract it completely."""
        
        return "Describe this image in detail. If there is any text visible, extract it."
    
    def _extractOCRText(self, description: str) -> Optional[str]:
        """
        Extract OCR text from vision model description.
        
        Args:
            description: Vision model description
            
        Returns:
            Extracted text or None if no text found
        """
        if not description:
            return None
        
        # Look for common patterns indicating text extraction
        text_indicators = [
            'text says', 'text reads', 'visible text', 'text on',
            'written', 'states', 'shows the text', 'contains the text'
        ]
        
        # Check if description contains text indicators
        description_lower = description.lower()
        has_text = any(indicator in description_lower for indicator in text_indicators)
        
        if has_text:
            # Return the full description as OCR text
            # The vision model typically includes extracted text in its description
            return description
        
        return None
    
    def _parseReceiptData(self, description: str) -> Optional[Dict[str, Any]]:
        """
        Parse structured receipt data from vision model description.
        
        Args:
            description: Vision model description
            
        Returns:
            Dictionary with receipt data or None if parsing fails
            
        Requirements: 6.3
        """
        if not description:
            return None
        
        receipt_data = {}
        
        try:
            # Extract merchant name
            merchant_patterns = [
                r'merchant[:\s]+([^\n\.]+)',
                r'store[:\s]+([^\n\.]+)',
                r'from[:\s]+([^\n\.]+)',
            ]
            for pattern in merchant_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    receipt_data['merchant'] = match.group(1).strip()
                    break
            
            # Extract date
            date_patterns = [
                r'date[:\s]+([^\n]+)',
                r'purchased on[:\s]+([^\n]+)',
                r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',
            ]
            for pattern in date_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    receipt_data['date'] = match.group(1).strip() if match.lastindex else match.group(0).strip()
                    break
            
            # Extract total amount
            total_patterns = [
                r'total[:\s]+\$?([0-9,]+\.?\d{0,2})',
                r'amount[:\s]+\$?([0-9,]+\.?\d{0,2})',
                r'\$([0-9,]+\.?\d{2})',
            ]
            for pattern in total_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    total_str = match.group(1).replace(',', '')
                    try:
                        receipt_data['total'] = float(total_str)
                        receipt_data['currency'] = 'USD'  # Default to USD
                        break
                    except ValueError:
                        pass
            
            # Extract line items (simplified - just look for item patterns)
            items = []
            item_patterns = [
                r'item[s]?[:\s]+([^\n]+)',
                r'purchased[:\s]+([^\n]+)',
            ]
            for pattern in item_patterns:
                matches = re.finditer(pattern, description, re.IGNORECASE)
                for match in matches:
                    item_text = match.group(1).strip()
                    if item_text:
                        items.append({'description': item_text})
            
            if items:
                receipt_data['items'] = items
            
            # Only return if we extracted at least some data
            if receipt_data:
                return receipt_data
            
        except Exception as e:
            logger.warning(f"Failed to parse receipt data: {str(e)}")
        
        return None
    
    def _parseCertificateData(self, description: str) -> Optional[Dict[str, Any]]:
        """
        Parse structured certificate data from vision model description.
        
        Args:
            description: Vision model description
            
        Returns:
            Dictionary with certificate data or None if parsing fails
            
        Requirements: 6.4
        """
        if not description:
            return None
        
        cert_data = {}
        
        try:
            # Extract certificate type - only match if it looks like a certificate
            type_patterns = [
                r'certificate of[:\s]+([^\n\.]+)',
                r'type[:\s]+([^\n\.]+)',
            ]
            for pattern in type_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    cert_type = match.group(1).strip()
                    # Only accept if it's a reasonable certificate type
                    if len(cert_type) < 100 and 'photo' not in cert_type.lower():
                        cert_data['type'] = cert_type
                        break
            
            # Extract recipient
            recipient_patterns = [
                r'issued to[:\s]+([^\n\.]+)',
                r'awarded to[:\s]+([^\n\.]+)',
                r'presented to[:\s]+([^\n\.]+)',
                r'recipient[:\s]+([^\n\.]+)',
            ]
            for pattern in recipient_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    cert_data['issued_to'] = match.group(1).strip()
                    break
            
            # Extract issuer
            issuer_patterns = [
                r'issued by[:\s]+([^\n\.]+)',
                r'from[:\s]+([^\n\.]+)',
            ]
            for pattern in issuer_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    cert_data['issued_by'] = match.group(1).strip()
                    break
            
            # Extract issue date
            issue_date_patterns = [
                r'issue date[:\s]+([^\n]+)',
                r'issued on[:\s]+([^\n]+)',
                r'date[:\s]+([^\n]+)',
            ]
            for pattern in issue_date_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    cert_data['issue_date'] = match.group(1).strip()
                    break
            
            # Extract expiry date
            expiry_patterns = [
                r'expir(?:y|es) date[:\s]+([^\n]+)',
                r'valid until[:\s]+([^\n]+)',
                r'expires[:\s]+([^\n]+)',
            ]
            for pattern in expiry_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    cert_data['expiry_date'] = match.group(1).strip()
                    break
            
            # Extract certificate number
            number_patterns = [
                r'certificate number[:\s]+([^\n]+)',
                r'cert(?:ificate)?\s*#[:\s]*([^\n]+)',
                r'number[:\s]+([A-Z0-9-]+)',
            ]
            for pattern in number_patterns:
                match = re.search(pattern, description, re.IGNORECASE)
                if match:
                    cert_data['certificate_number'] = match.group(1).strip()
                    break
            
            # Only return if we extracted at least some data
            if cert_data:
                return cert_data
            
        except Exception as e:
            logger.warning(f"Failed to parse certificate data: {str(e)}")
        
        return None


# Global image analyzer instance
image_analyzer = ImageAnalyzer()
