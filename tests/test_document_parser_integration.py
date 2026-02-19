"""
Integration tests for document parsing with real document creation.

These tests create actual document files to test the full parsing pipeline.
"""

import pytest
import io
from PIL import Image
from docx import Document as DocxDocument
from openpyxl import Workbook
from PyPDF2 import PdfWriter, PdfReader
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter

from app.services.document_parser import (
    extractPDFContent,
    extractWordContent,
    extractExcelContent,
    extractTextContent,
    ParsingError
)


class TestPDFExtractionIntegration:
    """Integration tests for PDF extraction with real PDF files."""
    
    def test_extract_simple_pdf(self):
        """Test extraction from a simple PDF with text."""
        # Create a simple PDF using reportlab
        pdf_buffer = io.BytesIO()
        c = canvas.Canvas(pdf_buffer, pagesize=letter)
        c.drawString(100, 750, "Hello, this is page 1")
        c.showPage()
        c.drawString(100, 750, "This is page 2")
        c.showPage()
        c.save()
        
        pdf_data = pdf_buffer.getvalue()
        
        # Extract content
        result = extractPDFContent(pdf_data)
        
        assert result is not None
        assert 'text' in result
        assert 'page_count' in result
        assert result['page_count'] == 2
        assert 'page 1' in result['text'] or 'page 2' in result['text']
        assert len(result['text_by_page']) == 2
    
    def test_extract_pdf_with_metadata(self):
        """Test that PDF metadata is extracted."""
        # Create PDF with metadata
        pdf_buffer = io.BytesIO()
        c = canvas.Canvas(pdf_buffer, pagesize=letter)
        c.setTitle("Test Document")
        c.setAuthor("Test Author")
        c.drawString(100, 750, "Test content")
        c.save()
        
        pdf_data = pdf_buffer.getvalue()
        result = extractPDFContent(pdf_data)
        
        assert 'metadata' in result
        # Note: reportlab may not set all metadata fields


class TestWordExtractionIntegration:
    """Integration tests for Word document extraction."""
    
    def test_extract_simple_word_document(self):
        """Test extraction from a simple Word document."""
        # Create a simple Word document
        doc = DocxDocument()
        doc.add_paragraph("This is the first paragraph.")
        doc.add_paragraph("This is the second paragraph.")
        doc.add_heading("Section 1", level=1)
        doc.add_paragraph("Content under section 1.")
        
        # Save to bytes
        docx_buffer = io.BytesIO()
        doc.save(docx_buffer)
        docx_data = docx_buffer.getvalue()
        
        # Extract content
        result = extractWordContent(docx_data)
        
        assert result is not None
        assert 'text' in result
        assert 'first paragraph' in result['text']
        assert 'second paragraph' in result['text']
        assert 'Section 1' in result['text']
        assert 'Content under section 1' in result['text']
    
    def test_extract_word_with_table(self):
        """Test extraction from Word document with table."""
        doc = DocxDocument()
        doc.add_paragraph("Document with table:")
        
        # Add a table
        table = doc.add_table(rows=2, cols=3)
        table.cell(0, 0).text = "Header 1"
        table.cell(0, 1).text = "Header 2"
        table.cell(0, 2).text = "Header 3"
        table.cell(1, 0).text = "Row 1 Col 1"
        table.cell(1, 1).text = "Row 1 Col 2"
        table.cell(1, 2).text = "Row 1 Col 3"
        
        docx_buffer = io.BytesIO()
        doc.save(docx_buffer)
        docx_data = docx_buffer.getvalue()
        
        result = extractWordContent(docx_data)
        
        assert 'Header 1' in result['text']
        assert 'Row 1 Col 1' in result['text']
        assert '|' in result['text']  # Table cells separated by |


class TestExcelExtractionIntegration:
    """Integration tests for Excel extraction."""
    
    def test_extract_simple_excel(self):
        """Test extraction from a simple Excel spreadsheet."""
        # Create a simple Excel workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "Sheet1"
        
        # Add data
        ws['A1'] = "Name"
        ws['B1'] = "Age"
        ws['C1'] = "City"
        ws['A2'] = "Alice"
        ws['B2'] = 30
        ws['C2'] = "New York"
        ws['A3'] = "Bob"
        ws['B3'] = 25
        ws['C3'] = "Los Angeles"
        
        # Save to bytes
        excel_buffer = io.BytesIO()
        wb.save(excel_buffer)
        excel_data = excel_buffer.getvalue()
        
        # Extract content
        result = extractExcelContent(excel_data)
        
        assert result is not None
        assert 'text' in result
        assert 'sheets' in result
        assert len(result['sheets']) == 1
        assert result['sheets'][0]['name'] == "Sheet1"
        assert 'Name' in result['text']
        assert 'Alice' in result['text']
        assert 'Bob' in result['text']
        assert '|' in result['text']  # Cells separated by |
    
    def test_extract_excel_multiple_sheets(self):
        """Test extraction from Excel with multiple sheets."""
        wb = Workbook()
        
        # First sheet
        ws1 = wb.active
        ws1.title = "Employees"
        ws1['A1'] = "Employee"
        ws1['A2'] = "John"
        
        # Second sheet
        ws2 = wb.create_sheet("Departments")
        ws2['A1'] = "Department"
        ws2['A2'] = "Engineering"
        
        excel_buffer = io.BytesIO()
        wb.save(excel_buffer)
        excel_data = excel_buffer.getvalue()
        
        result = extractExcelContent(excel_data)
        
        assert len(result['sheets']) == 2
        assert result['sheets'][0]['name'] == "Employees"
        assert result['sheets'][1]['name'] == "Departments"
        assert 'John' in result['text']
        assert 'Engineering' in result['text']
        assert 'Sheet: Employees' in result['text']
        assert 'Sheet: Departments' in result['text']
    
    def test_extract_excel_with_empty_cells(self):
        """Test that empty cells are handled correctly."""
        wb = Workbook()
        ws = wb.active
        
        ws['A1'] = "Data"
        ws['A2'] = "Value1"
        ws['A3'] = None  # Empty cell
        ws['A4'] = "Value2"
        
        excel_buffer = io.BytesIO()
        wb.save(excel_buffer)
        excel_data = excel_buffer.getvalue()
        
        result = extractExcelContent(excel_data)
        
        assert 'Value1' in result['text']
        assert 'Value2' in result['text']


class TestTextExtractionIntegration:
    """Integration tests for text file extraction."""
    
    def test_extract_multiline_text(self):
        """Test extraction of multi-line text file."""
        text_content = """This is a test document.
It has multiple lines.
Each line should be preserved.

Even blank lines should be handled correctly."""
        
        file_data = text_content.encode('utf-8')
        result = extractTextContent(file_data)
        
        assert result['text'] == text_content
        assert result['metadata']['line_count'] == 5
    
    def test_extract_text_with_special_characters(self):
        """Test extraction with special characters."""
        text_content = "Special chars: @#$%^&*()_+-=[]{}|;:',.<>?/~`"
        file_data = text_content.encode('utf-8')
        
        result = extractTextContent(file_data)
        
        assert result['text'] == text_content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
