"""
Document parsing service for extracting text and images from various file formats.

This module provides parsers for PDF, Word, Excel, and text files, along with
file validation functions to ensure uploaded files meet size and format requirements.
"""

import io
import logging
from typing import Dict, List, Optional, Tuple
from enum import Enum
from PIL import Image
import PyPDF2
from docx import Document as DocxDocument
from openpyxl import load_workbook

logger = logging.getLogger(__name__)


class FileType(str, Enum):
    """Supported file types for document processing."""
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"
    TXT = "txt"
    IMAGE = "image"


class ImageFormat(str, Enum):
    """Supported image formats."""
    PNG = "png"
    JPG = "jpg"
    JPEG = "jpeg"
    GIF = "gif"
    BMP = "bmp"


# File size limits
MAX_DOCUMENT_SIZE = 500 * 1024 * 1024  # 500MB
MAX_IMAGE_SIZE = 100 * 1024 * 1024     # 100MB


class ValidationError(Exception):
    """Exception raised for file validation errors."""
    pass


class ParsingError(Exception):
    """Exception raised for document parsing errors."""
    pass


def validateFileSize(file_data: bytes, file_type: FileType) -> bool:
    """
    Validate file size based on file type.
    
    Args:
        file_data: Raw file data as bytes
        file_type: Type of file being validated
        
    Returns:
        True if file size is within limits
        
    Raises:
        ValidationError: If file size exceeds limits
        
    Requirements: 14.1, 14.3, 14.5
    """
    file_size = len(file_data)
    
    if file_type == FileType.IMAGE:
        if file_size > MAX_IMAGE_SIZE:
            raise ValidationError(
                f"Image size {file_size} bytes exceeds maximum of {MAX_IMAGE_SIZE} bytes (100MB)"
            )
    else:
        if file_size > MAX_DOCUMENT_SIZE:
            raise ValidationError(
                f"Document size {file_size} bytes exceeds maximum of {MAX_DOCUMENT_SIZE} bytes (500MB)"
            )
    
    return True


def validateFileType(filename: str) -> FileType:
    """
    Validate file type based on file extension.
    
    Args:
        filename: Name of the file including extension
        
    Returns:
        FileType enum value for the file
        
    Raises:
        ValidationError: If file type is not supported
        
    Requirements: 14.2, 14.4
    """
    filename_lower = filename.lower()
    
    if filename_lower.endswith('.pdf'):
        return FileType.PDF
    elif filename_lower.endswith('.docx'):
        return FileType.DOCX
    elif filename_lower.endswith('.xlsx'):
        return FileType.XLSX
    elif filename_lower.endswith('.txt'):
        return FileType.TXT
    elif any(filename_lower.endswith(f'.{fmt.value}') for fmt in ImageFormat):
        return FileType.IMAGE
    else:
        raise ValidationError(
            f"Unsupported file type. Supported formats: PDF, DOCX, XLSX, TXT, PNG, JPG, JPEG, GIF, BMP"
        )


def validateImageFormat(filename: str) -> ImageFormat:
    """
    Validate image format based on file extension.
    
    Args:
        filename: Name of the image file including extension
        
    Returns:
        ImageFormat enum value for the image
        
    Raises:
        ValidationError: If image format is not supported
        
    Requirements: 14.6
    """
    filename_lower = filename.lower()
    
    for fmt in ImageFormat:
        if filename_lower.endswith(f'.{fmt.value}'):
            return fmt
    
    raise ValidationError(
        f"Unsupported image format. Supported formats: PNG, JPG, JPEG, GIF, BMP"
    )


def extractPDFContent(file_data: bytes) -> Dict[str, any]:
    """
    Extract text content and embedded images from PDF files.
    
    Args:
        file_data: Raw PDF file data as bytes
        
    Returns:
        Dictionary containing:
            - text: Extracted text content by page
            - images: List of extracted images as bytes
            - page_count: Number of pages in the PDF
            - metadata: PDF metadata (title, author, etc.)
            
    Raises:
        ParsingError: If PDF is corrupted or cannot be parsed
        
    Requirements: 4.1, 13.1
    """
    try:
        pdf_file = io.BytesIO(file_data)
        pdf_reader = PyPDF2.PdfReader(pdf_file)
        
        # Extract metadata
        metadata = {}
        if pdf_reader.metadata:
            metadata = {
                'title': pdf_reader.metadata.get('/Title', ''),
                'author': pdf_reader.metadata.get('/Author', ''),
                'subject': pdf_reader.metadata.get('/Subject', ''),
                'creator': pdf_reader.metadata.get('/Creator', ''),
            }
        
        # Extract text by page
        text_by_page = []
        page_count = len(pdf_reader.pages)
        
        for page_num in range(page_count):
            try:
                page = pdf_reader.pages[page_num]
                text = page.extract_text()
                text_by_page.append({
                    'page_number': page_num + 1,
                    'text': text if text else ''
                })
            except Exception as e:
                logger.warning(f"Error extracting text from page {page_num + 1}: {str(e)}")
                text_by_page.append({
                    'page_number': page_num + 1,
                    'text': ''
                })
        
        # Extract embedded images
        images = []
        for page_num in range(page_count):
            try:
                page = pdf_reader.pages[page_num]
                if '/XObject' in page['/Resources']:
                    xobjects = page['/Resources']['/XObject'].get_object()
                    
                    for obj_name in xobjects:
                        obj = xobjects[obj_name]
                        
                        if obj['/Subtype'] == '/Image':
                            try:
                                # Extract image data
                                if '/Filter' in obj:
                                    filter_type = obj['/Filter']
                                    
                                    if filter_type == '/DCTDecode':
                                        # JPEG image
                                        image_data = obj.get_data()
                                        images.append({
                                            'page_number': page_num + 1,
                                            'data': image_data,
                                            'format': 'jpeg'
                                        })
                                    elif filter_type == '/FlateDecode':
                                        # PNG or other compressed image
                                        try:
                                            width = obj['/Width']
                                            height = obj['/Height']
                                            image_data = obj.get_data()
                                            
                                            # Try to create PIL Image
                                            mode = 'RGB' if obj.get('/ColorSpace', '') == '/DeviceRGB' else 'L'
                                            img = Image.frombytes(mode, (width, height), image_data)
                                            
                                            # Convert to bytes
                                            img_bytes = io.BytesIO()
                                            img.save(img_bytes, format='PNG')
                                            images.append({
                                                'page_number': page_num + 1,
                                                'data': img_bytes.getvalue(),
                                                'format': 'png'
                                            })
                                        except Exception as e:
                                            logger.warning(f"Could not extract compressed image: {str(e)}")
                            except Exception as e:
                                logger.warning(f"Error extracting image from page {page_num + 1}: {str(e)}")
            except Exception as e:
                logger.warning(f"Error processing images on page {page_num + 1}: {str(e)}")
        
        # Combine all text
        full_text = '\n\n'.join([page['text'] for page in text_by_page])
        
        return {
            'text': full_text,
            'text_by_page': text_by_page,
            'images': images,
            'page_count': page_count,
            'metadata': metadata
        }
        
    except PyPDF2.errors.PdfReadError as e:
        # Handle corrupted PDFs gracefully
        logger.error(f"Corrupted PDF file: {str(e)}")
        raise ParsingError(f"PDF file is corrupted or invalid: {str(e)}")
    except Exception as e:
        logger.error(f"Error parsing PDF: {str(e)}")
        raise ParsingError(f"Failed to parse PDF: {str(e)}")


def extractWordContent(file_data: bytes) -> Dict[str, any]:
    """
    Extract text content and embedded images from Word documents.
    
    Args:
        file_data: Raw DOCX file data as bytes
        
    Returns:
        Dictionary containing:
            - text: Extracted text content
            - images: List of extracted images as bytes
            - metadata: Document metadata
            
    Raises:
        ParsingError: If Word document cannot be parsed
        
    Requirements: 4.2
    """
    try:
        docx_file = io.BytesIO(file_data)
        doc = DocxDocument(docx_file)
        
        # Extract metadata
        metadata = {
            'title': doc.core_properties.title or '',
            'author': doc.core_properties.author or '',
            'subject': doc.core_properties.subject or '',
            'created': doc.core_properties.created.isoformat() if doc.core_properties.created else '',
            'modified': doc.core_properties.modified.isoformat() if doc.core_properties.modified else '',
        }
        
        # Extract text content with formatting preservation
        text_parts = []
        for paragraph in doc.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)
        
        # Extract text from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = []
                for cell in row.cells:
                    if cell.text.strip():
                        row_text.append(cell.text.strip())
                if row_text:
                    text_parts.append(' | '.join(row_text))
        
        full_text = '\n\n'.join(text_parts)
        
        # Extract embedded images
        images = []
        try:
            # Access document relationships to find images
            for rel in doc.part.rels.values():
                if "image" in rel.target_ref:
                    try:
                        image_data = rel.target_part.blob
                        # Determine image format from content type
                        content_type = rel.target_part.content_type
                        if 'jpeg' in content_type or 'jpg' in content_type:
                            img_format = 'jpeg'
                        elif 'png' in content_type:
                            img_format = 'png'
                        elif 'gif' in content_type:
                            img_format = 'gif'
                        elif 'bmp' in content_type:
                            img_format = 'bmp'
                        else:
                            img_format = 'unknown'
                        
                        images.append({
                            'data': image_data,
                            'format': img_format
                        })
                    except Exception as e:
                        logger.warning(f"Error extracting image from Word document: {str(e)}")
        except Exception as e:
            logger.warning(f"Error accessing Word document images: {str(e)}")
        
        return {
            'text': full_text,
            'images': images,
            'metadata': metadata
        }
        
    except Exception as e:
        logger.error(f"Error parsing Word document: {str(e)}")
        raise ParsingError(f"Failed to parse Word document: {str(e)}")


def extractExcelContent(file_data: bytes) -> Dict[str, any]:
    """
    Extract cell contents as structured text from Excel spreadsheets.
    
    Args:
        file_data: Raw XLSX file data as bytes
        
    Returns:
        Dictionary containing:
            - text: Extracted text content from all sheets
            - sheets: List of sheet data with names and content
            - metadata: Workbook metadata
            
    Raises:
        ParsingError: If Excel file cannot be parsed
        
    Requirements: 4.3
    """
    try:
        excel_file = io.BytesIO(file_data)
        workbook = load_workbook(excel_file, data_only=True)
        
        # Extract metadata
        metadata = {
            'sheet_count': len(workbook.sheetnames),
            'sheet_names': workbook.sheetnames,
        }
        
        # Extract content from all sheets
        sheets_data = []
        all_text_parts = []
        
        for sheet_name in workbook.sheetnames:
            sheet = workbook[sheet_name]
            sheet_text_parts = [f"Sheet: {sheet_name}"]
            
            # Get the dimensions of the sheet
            if sheet.max_row == 0 or sheet.max_column == 0:
                continue
            
            # Extract cell contents row by row
            for row in sheet.iter_rows(values_only=True):
                # Filter out empty cells and convert to strings
                row_values = [str(cell) if cell is not None else '' for cell in row]
                # Only include rows with at least one non-empty cell
                if any(val.strip() for val in row_values):
                    row_text = ' | '.join(row_values)
                    sheet_text_parts.append(row_text)
            
            sheet_text = '\n'.join(sheet_text_parts)
            sheets_data.append({
                'name': sheet_name,
                'text': sheet_text,
                'row_count': sheet.max_row,
                'column_count': sheet.max_column
            })
            
            all_text_parts.append(sheet_text)
        
        # Combine all sheets into full text
        full_text = '\n\n'.join(all_text_parts)
        
        return {
            'text': full_text,
            'sheets': sheets_data,
            'metadata': metadata
        }
        
    except Exception as e:
        logger.error(f"Error parsing Excel file: {str(e)}")
        raise ParsingError(f"Failed to parse Excel file: {str(e)}")


def extractTextContent(file_data: bytes) -> Dict[str, any]:
    """
    Extract raw text content from plain text files.
    
    Handles various text encodings including UTF-8, Latin-1, Korean (EUC-KR, CP949),
    and Chinese (GB2312, GBK, Big5) for 한자 (Hanja) support.
    
    Args:
        file_data: Raw text file data as bytes
        
    Returns:
        Dictionary containing:
            - text: Extracted text content
            - encoding: Detected encoding used
            - metadata: File metadata
            
    Raises:
        ParsingError: If text file cannot be decoded
        
    Requirements: 4.4
    """
    # Try multiple encodings in order of preference
    # Includes Korean (EUC-KR, CP949) and Chinese (GB2312, GBK, Big5) for 한자 support
    encodings = [
        'utf-8',           # Universal, handles Korean (한글), Chinese (汉字), English
        'euc-kr',          # Korean encoding
        'cp949',           # Extended Korean encoding (includes more characters)
        'gb2312',          # Simplified Chinese
        'gbk',             # Extended Chinese (includes more characters)
        'big5',            # Traditional Chinese
        'latin-1',         # Western European
        'cp1252',          # Windows Western European
        'iso-8859-1',      # Latin-1
        'ascii'            # Basic ASCII
    ]
    
    text = None
    detected_encoding = None
    
    for encoding in encodings:
        try:
            text = file_data.decode(encoding)
            detected_encoding = encoding
            break
        except (UnicodeDecodeError, AttributeError):
            continue
    
    if text is None:
        # Last resort: decode with errors='replace' to avoid complete failure
        try:
            text = file_data.decode('utf-8', errors='replace')
            detected_encoding = 'utf-8 (with replacements)'
            logger.warning("Text file decoded with character replacements")
        except Exception as e:
            logger.error(f"Error decoding text file: {str(e)}")
            raise ParsingError(f"Failed to decode text file: {str(e)}")
    
    metadata = {
        'encoding': detected_encoding,
        'size': len(file_data),
        'line_count': text.count('\n') + 1
    }
    
    return {
        'text': text,
        'encoding': detected_encoding,
        'metadata': metadata
    }
