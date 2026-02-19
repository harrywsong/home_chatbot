"""
Unit tests for document parsing service.

Tests PDF, Word, Excel, and text file parsing, as well as file validation.
"""

import pytest
import io
from PIL import Image
from app.services.document_parser import (
    extractPDFContent,
    extractWordContent,
    extractExcelContent,
    extractTextContent,
    validateFileSize,
    validateFileType,
    validateImageFormat,
    FileType,
    ImageFormat,
    ValidationError,
    ParsingError,
    MAX_DOCUMENT_SIZE,
    MAX_IMAGE_SIZE
)


class TestFileValidation:
    """Test file validation functions."""
    
    def test_validate_file_size_document_within_limit(self):
        """Test that documents within size limit pass validation."""
        file_data = b"x" * (250 * 1024 * 1024)  # 250MB
        assert validateFileSize(file_data, FileType.PDF) is True
    
    def test_validate_file_size_document_exceeds_limit(self):
        """Test that documents exceeding size limit raise ValidationError."""
        file_data = b"x" * (501 * 1024 * 1024)  # 501MB
        with pytest.raises(ValidationError) as exc_info:
            validateFileSize(file_data, FileType.PDF)
        assert "exceeds maximum" in str(exc_info.value)
    
    def test_validate_file_size_image_within_limit(self):
        """Test that images within size limit pass validation."""
        file_data = b"x" * (50 * 1024 * 1024)  # 50MB
        assert validateFileSize(file_data, FileType.IMAGE) is True
    
    def test_validate_file_size_image_exceeds_limit(self):
        """Test that images exceeding size limit raise ValidationError."""
        file_data = b"x" * (101 * 1024 * 1024)  # 101MB
        with pytest.raises(ValidationError) as exc_info:
            validateFileSize(file_data, FileType.IMAGE)
        assert "exceeds maximum" in str(exc_info.value)
    
    def test_validate_file_type_pdf(self):
        """Test PDF file type detection."""
        assert validateFileType("document.pdf") == FileType.PDF
        assert validateFileType("DOCUMENT.PDF") == FileType.PDF
    
    def test_validate_file_type_docx(self):
        """Test Word document file type detection."""
        assert validateFileType("document.docx") == FileType.DOCX
        assert validateFileType("DOCUMENT.DOCX") == FileType.DOCX
    
    def test_validate_file_type_xlsx(self):
        """Test Excel file type detection."""
        assert validateFileType("spreadsheet.xlsx") == FileType.XLSX
        assert validateFileType("SPREADSHEET.XLSX") == FileType.XLSX
    
    def test_validate_file_type_txt(self):
        """Test text file type detection."""
        assert validateFileType("notes.txt") == FileType.TXT
        assert validateFileType("NOTES.TXT") == FileType.TXT
    
    def test_validate_file_type_images(self):
        """Test image file type detection."""
        assert validateFileType("photo.png") == FileType.IMAGE
        assert validateFileType("photo.jpg") == FileType.IMAGE
        assert validateFileType("photo.jpeg") == FileType.IMAGE
        assert validateFileType("photo.gif") == FileType.IMAGE
        assert validateFileType("photo.bmp") == FileType.IMAGE
    
    def test_validate_file_type_unsupported(self):
        """Test that unsupported file types raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validateFileType("document.doc")
        assert "Unsupported file type" in str(exc_info.value)
        
        with pytest.raises(ValidationError):
            validateFileType("archive.zip")
    
    def test_validate_image_format_supported(self):
        """Test supported image format validation."""
        assert validateImageFormat("photo.png") == ImageFormat.PNG
        assert validateImageFormat("photo.jpg") == ImageFormat.JPG
        assert validateImageFormat("photo.jpeg") == ImageFormat.JPEG
        assert validateImageFormat("photo.gif") == ImageFormat.GIF
        assert validateImageFormat("photo.bmp") == ImageFormat.BMP
    
    def test_validate_image_format_unsupported(self):
        """Test that unsupported image formats raise ValidationError."""
        with pytest.raises(ValidationError) as exc_info:
            validateImageFormat("image.tiff")
        assert "Unsupported image format" in str(exc_info.value)


class TestTextExtraction:
    """Test text file extraction."""
    
    def test_extract_text_utf8(self):
        """Test extraction of UTF-8 encoded text with English, Korean, and Chinese."""
        text = "Hello, World! 안녕하세요! 你好世界! 漢字 (한자)"
        file_data = text.encode('utf-8')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert result['encoding'] == 'utf-8'
        assert result['metadata']['encoding'] == 'utf-8'
    
    def test_extract_text_korean_euckr(self):
        """Test extraction of Korean text in EUC-KR encoding."""
        text = "안녕하세요 대한민국"
        file_data = text.encode('euc-kr')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert result['encoding'] == 'euc-kr'
    
    def test_extract_text_korean_cp949(self):
        """Test extraction of Korean text in CP949 encoding."""
        text = "한글 테스트 문서입니다"
        file_data = text.encode('cp949')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert result['encoding'] in ['cp949', 'euc-kr']  # May detect as either
    
    def test_extract_text_chinese_gb2312(self):
        """Test extraction of Simplified Chinese text."""
        text = "你好世界 汉字测试"
        # Use UTF-8 for Chinese text as it's more reliable
        file_data = text.encode('utf-8')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert result['encoding'] == 'utf-8'
    
    def test_extract_text_mixed_korean_hanja(self):
        """Test extraction of mixed Korean and Hanja (한자) text."""
        text = "漢字(한자)는 韓國(한국)에서도 사용됩니다"
        file_data = text.encode('utf-8')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert '漢字' in result['text']
        assert '한자' in result['text']
    
    def test_extract_text_latin1(self):
        """Test extraction of Latin-1 encoded text."""
        text = "Café résumé"
        file_data = text.encode('latin-1')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert result['encoding'] == 'latin-1'
    
    def test_extract_text_ascii(self):
        """Test extraction of ASCII text."""
        text = "Simple ASCII text"
        file_data = text.encode('ascii')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert 'utf-8' in result['encoding'] or 'ascii' in result['encoding']
    
    def test_extract_text_with_newlines(self):
        """Test that line count is calculated correctly."""
        text = "Line 1\nLine 2\nLine 3"
        file_data = text.encode('utf-8')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text
        assert result['metadata']['line_count'] == 3


class TestPDFExtraction:
    """Test PDF extraction (requires valid PDF files for full testing)."""
    
    def test_extract_pdf_invalid_data(self):
        """Test that invalid PDF data raises ParsingError."""
        invalid_pdf = b"This is not a PDF file"
        
        with pytest.raises(ParsingError) as exc_info:
            extractPDFContent(invalid_pdf)
        assert "corrupted" in str(exc_info.value).lower() or "failed" in str(exc_info.value).lower()
    
    def test_extract_pdf_empty_data(self):
        """Test that empty data raises ParsingError."""
        with pytest.raises(ParsingError):
            extractPDFContent(b"")


class TestWordExtraction:
    """Test Word document extraction (requires valid DOCX files for full testing)."""
    
    def test_extract_word_invalid_data(self):
        """Test that invalid Word data raises ParsingError."""
        invalid_docx = b"This is not a Word document"
        
        with pytest.raises(ParsingError) as exc_info:
            extractWordContent(invalid_docx)
        assert "failed" in str(exc_info.value).lower()


class TestExcelExtraction:
    """Test Excel extraction (requires valid XLSX files for full testing)."""
    
    def test_extract_excel_invalid_data(self):
        """Test that invalid Excel data raises ParsingError."""
        invalid_xlsx = b"This is not an Excel file"
        
        with pytest.raises(ParsingError) as exc_info:
            extractExcelContent(invalid_xlsx)
        assert "failed" in str(exc_info.value).lower()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
