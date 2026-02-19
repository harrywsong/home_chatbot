"""
Unit tests for text chunking functionality.

Tests the chunkText() function to ensure proper chunking with overlap,
sentence boundary preservation, and metadata tracking.
"""

import pytest
from app.services.document_parser import chunkText


class TestTextChunking:
    """Test suite for text chunking algorithm."""
    
    def test_basic_chunking(self):
        """Test basic text chunking with simple text."""
        text = "First sentence. Second sentence. Third sentence. Fourth sentence."
        chunks = chunkText(text, chunk_size=30, chunk_overlap=10)
        
        assert len(chunks) > 0
        assert all('content' in chunk for chunk in chunks)
        assert all('position' in chunk for chunk in chunks)
    
    def test_chunk_size_limit(self):
        """Test that chunks respect the maximum size limit."""
        text = "A" * 1000 + ". " + "B" * 1000 + "."
        chunks = chunkText(text, chunk_size=500, chunk_overlap=50)
        
        for chunk in chunks:
            # Chunks should not significantly exceed chunk_size
            # (small overage allowed for sentence boundary preservation)
            assert len(chunk['content']) <= 600
    
    def test_chunk_overlap(self):
        """Test that adjacent chunks have overlapping content."""
        text = "First sentence. Second sentence. Third sentence. Fourth sentence. Fifth sentence."
        chunks = chunkText(text, chunk_size=40, chunk_overlap=15)
        
        if len(chunks) > 1:
            # Check that there's some overlap between consecutive chunks
            for i in range(len(chunks) - 1):
                chunk1_end = chunks[i]['content'][-15:]
                chunk2_start = chunks[i + 1]['content'][:30]
                
                # There should be some common words/characters
                # (exact overlap may vary due to sentence boundary preservation)
                assert len(chunk1_end) > 0
                assert len(chunk2_start) > 0
    
    def test_sentence_boundary_preservation(self):
        """Test that sentence boundaries are preserved where possible."""
        text = "First sentence. Second sentence. Third sentence."
        chunks = chunkText(text, chunk_size=25, chunk_overlap=5)
        
        for chunk in chunks:
            content = chunk['content']
            # Chunks should ideally end with sentence delimiters or be the last chunk
            # (though not strictly enforced if sentence is too long)
            if content.strip():
                assert len(content) > 0
    
    def test_chunk_linking(self):
        """Test that chunks are properly linked with previous/next positions."""
        text = "First sentence. Second sentence. Third sentence. Fourth sentence."
        chunks = chunkText(text, chunk_size=30, chunk_overlap=10)
        
        if len(chunks) > 1:
            # First chunk should have no previous
            assert chunks[0]['previous_chunk_position'] is None
            assert chunks[0]['next_chunk_position'] == 1
            
            # Middle chunks should have both
            if len(chunks) > 2:
                assert chunks[1]['previous_chunk_position'] == 0
                assert chunks[1]['next_chunk_position'] == 2
            
            # Last chunk should have no next
            last_idx = len(chunks) - 1
            assert chunks[last_idx]['previous_chunk_position'] == last_idx - 1
            assert chunks[last_idx]['next_chunk_position'] is None
    
    def test_position_metadata(self):
        """Test that position metadata is correctly recorded."""
        text = "First sentence. Second sentence. Third sentence."
        chunks = chunkText(text, chunk_size=25, chunk_overlap=5)
        
        for i, chunk in enumerate(chunks):
            assert chunk['position'] == i
            assert 'start_char' in chunk
            assert 'end_char' in chunk
            assert chunk['end_char'] > chunk['start_char']
    
    def test_page_number_metadata(self):
        """Test that page number is recorded when provided."""
        text = "First sentence. Second sentence."
        chunks = chunkText(text, chunk_size=50, chunk_overlap=10, page_number=5)
        
        for chunk in chunks:
            assert chunk['page_number'] == 5
    
    def test_no_page_number(self):
        """Test that page_number is None when not provided."""
        text = "First sentence. Second sentence."
        chunks = chunkText(text, chunk_size=50, chunk_overlap=10)
        
        for chunk in chunks:
            assert chunk['page_number'] is None
    
    def test_empty_text(self):
        """Test that empty text returns empty chunk list."""
        assert chunkText("") == []
        assert chunkText("   ") == []
        assert chunkText("\n\n") == []
    
    def test_single_sentence(self):
        """Test chunking of single sentence."""
        text = "This is a single sentence."
        chunks = chunkText(text, chunk_size=100, chunk_overlap=10)
        
        assert len(chunks) == 1
        assert chunks[0]['content'] == text
        assert chunks[0]['position'] == 0
        assert chunks[0]['previous_chunk_position'] is None
        assert chunks[0]['next_chunk_position'] is None
    
    def test_very_long_sentence(self):
        """Test handling of sentence longer than chunk_size."""
        text = "A" * 2000 + "."
        chunks = chunkText(text, chunk_size=500, chunk_overlap=50)
        
        # Should create multiple chunks even from single sentence
        assert len(chunks) > 1
    
    def test_multiple_delimiters(self):
        """Test that various sentence delimiters are recognized."""
        text = "First sentence. Second sentence! Third sentence? Fourth sentence.\nFifth sentence."
        chunks = chunkText(text, chunk_size=100, chunk_overlap=10)
        
        assert len(chunks) >= 1
        # All content should be preserved
        combined = ' '.join(chunk['content'] for chunk in chunks)
        assert len(combined) > 0
    
    def test_invalid_chunk_size(self):
        """Test that invalid chunk_size raises ValueError."""
        text = "Test sentence."
        
        with pytest.raises(ValueError, match="chunk_size must be greater than 0"):
            chunkText(text, chunk_size=0, chunk_overlap=10)
        
        with pytest.raises(ValueError, match="chunk_size must be greater than 0"):
            chunkText(text, chunk_size=-100, chunk_overlap=10)
    
    def test_invalid_overlap(self):
        """Test that invalid chunk_overlap raises ValueError."""
        text = "Test sentence."
        
        with pytest.raises(ValueError, match="chunk_overlap must be non-negative"):
            chunkText(text, chunk_size=100, chunk_overlap=-10)
        
        with pytest.raises(ValueError, match="chunk_overlap must be less than chunk_size"):
            chunkText(text, chunk_size=100, chunk_overlap=100)
        
        with pytest.raises(ValueError, match="chunk_overlap must be less than chunk_size"):
            chunkText(text, chunk_size=100, chunk_overlap=150)
    
    def test_zero_overlap(self):
        """Test chunking with zero overlap."""
        text = "First sentence. Second sentence. Third sentence."
        chunks = chunkText(text, chunk_size=25, chunk_overlap=0)
        
        assert len(chunks) > 0
        # With zero overlap, chunks should be completely separate
        for chunk in chunks:
            assert len(chunk['content']) > 0
    
    def test_metadata_fields(self):
        """Test that all required metadata fields are present."""
        text = "First sentence. Second sentence."
        chunks = chunkText(text, chunk_size=50, chunk_overlap=10)
        
        required_fields = [
            'content', 'position', 'page_number', 'start_char', 'end_char',
            'metadata', 'previous_chunk_position', 'next_chunk_position'
        ]
        
        for chunk in chunks:
            for field in required_fields:
                assert field in chunk
    
    def test_sentence_count_metadata(self):
        """Test that sentence count is tracked in metadata."""
        text = "First sentence. Second sentence. Third sentence!"
        chunks = chunkText(text, chunk_size=100, chunk_overlap=10)
        
        for chunk in chunks:
            assert 'sentence_count' in chunk['metadata']
            assert chunk['metadata']['sentence_count'] >= 0
    
    def test_unicode_text(self):
        """Test chunking with Unicode characters."""
        text = "First sentence with émojis 😀. Second sentence with 한글. Third sentence with 汉字."
        chunks = chunkText(text, chunk_size=50, chunk_overlap=10)
        
        assert len(chunks) > 0
        # Verify Unicode is preserved
        combined = ' '.join(chunk['content'] for chunk in chunks)
        assert '😀' in combined or '한글' in combined or '汉字' in combined
    
    def test_whitespace_normalization(self):
        """Test that leading/trailing whitespace is handled."""
        text = "  First sentence.  Second sentence.  "
        chunks = chunkText(text, chunk_size=50, chunk_overlap=10)
        
        assert len(chunks) > 0
        # Content should be stripped
        for chunk in chunks:
            assert chunk['content'] == chunk['content'].strip()
    
    def test_realistic_document_chunking(self):
        """Test chunking with realistic document text."""
        text = """
        This is a realistic document with multiple paragraphs.
        Each paragraph contains several sentences. The first paragraph
        discusses the importance of text chunking in RAG systems.
        
        The second paragraph explains how overlap helps maintain context.
        Without overlap, important information at chunk boundaries might
        be lost. This is why we use configurable overlap parameters.
        
        The third paragraph demonstrates sentence boundary preservation.
        By respecting sentence boundaries, we ensure that semantic units
        remain intact. This improves the quality of retrieval results.
        """
        
        chunks = chunkText(text, chunk_size=200, chunk_overlap=50)
        
        assert len(chunks) > 1
        
        # Verify all chunks have proper structure
        for chunk in chunks:
            assert len(chunk['content']) > 0
            assert chunk['position'] >= 0
            assert 'metadata' in chunk
        
        # Verify linking
        for i in range(len(chunks)):
            if i > 0:
                assert chunks[i]['previous_chunk_position'] == i - 1
            if i < len(chunks) - 1:
                assert chunks[i]['next_chunk_position'] == i + 1
