"""RAG Query Service for retrieval-augmented generation with privacy-aware filtering."""
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func
import uuid
from datetime import datetime
import time

from app.models.chunk import VectorChunk
from app.models.document import Document
from app.models.image import Image
from app.models.audit_log import AuditLog, AuditAction
from app.services.ollama_client import OllamaClient, OllamaServiceUnavailableError
from app.services.authorization_service import AuthorizationService
from app.services.data_access_service import DataAccessService


class RAGQueryService:
    """Service for executing RAG queries with privacy-aware filtering."""
    
    def __init__(self, db: Session, ollama_client: Optional[OllamaClient] = None):
        """Initialize the RAG query service.
        
        Args:
            db: Database session for queries
            ollama_client: Optional Ollama client (creates new one if not provided)
        """
        self.db = db
        self.ollama_client = ollama_client or OllamaClient()
        self.auth_service = AuthorizationService(db)
        self.data_access_service = DataAccessService(db)
        
        # Configuration
        self.max_results = 50  # Default top-k results
        self.max_context_chunks = 10  # Maximum chunks to include in context
    
    def query(
        self,
        user_id: uuid.UUID,
        question: str,
        share_code: Optional[str] = None,
        max_results: Optional[int] = None
    ) -> Dict[str, Any]:
        """Execute a RAG query with privacy-aware filtering.
        
        This is the main entry point for RAG queries. It follows the algorithm:
        1. Determine accessible documents (user's own + share codes + superuser access)
        2. Generate query embedding using Ollama
        3. Retrieve relevant chunks with similarity search
        4. Filter chunks by access permissions
        5. Rank and reorder chunks by relevance
        6. Build context including image descriptions and OCR text
        7. Generate response with Ollama
        8. Calculate confidence score
        9. Audit the query
        10. Return answer with sources and citations
        
        Args:
            user_id: UUID of the user making the query
            question: Natural language question
            share_code: Optional share code for additional document access
            max_results: Optional override for maximum results (default: self.max_results)
            
        Returns:
            Dictionary containing:
                - answer: Generated natural language response
                - sources: List of source references with citations
                - confidence: Confidence score (0.0 to 1.0)
                - processing_time: Time taken to process query in seconds
                
        Raises:
            ValueError: If question is empty
            OllamaServiceUnavailableError: If Ollama service is not available
            
        Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7
        """
        start_time = time.time()
        
        if not question or not question.strip():
            raise ValueError("Question cannot be empty")
        
        # Use provided max_results or default
        k = max_results or self.max_results
        
        # Step 1: Determine accessible documents
        share_codes = [share_code] if share_code else None
        accessible_doc_ids = self.data_access_service.get_accessible_document_ids(
            user_id=user_id,
            share_codes=share_codes
        )
        
        if not accessible_doc_ids:
            # User has no documents - return empty result
            processing_time = time.time() - start_time
            self._audit_query(user_id, question, "", [], True, share_code)
            
            return {
                'answer': "I don't have access to any documents to answer your question.",
                'sources': [],
                'confidence': 0.0,
                'processing_time': processing_time
            }
        
        # Step 2: Generate query embedding
        query_embedding = self.generate_query_embedding(question)
        
        # Step 3 & 4: Retrieve and filter relevant chunks
        relevant_chunks = self.retrieve_relevant_chunks(
            user_id=user_id,
            embedding=query_embedding,
            accessible_doc_ids=accessible_doc_ids,
            limit=k
        )
        
        if not relevant_chunks:
            # No relevant chunks found
            processing_time = time.time() - start_time
            self._audit_query(user_id, question, "No relevant information found.", [], True, share_code)
            
            return {
                'answer': "I couldn't find any relevant information in your documents to answer that question.",
                'sources': [],
                'confidence': 0.0,
                'processing_time': processing_time
            }
        
        # Step 5: Rank results (already ranked by similarity from database)
        ranked_chunks = self.rank_results(relevant_chunks, question)
        
        # Step 6: Build context with image descriptions
        context, sources = self.build_context(ranked_chunks[:self.max_context_chunks])
        
        # Step 7: Generate response
        answer = self.generate_response(question, context)
        
        # Step 8: Calculate confidence score
        confidence = self.calculate_confidence(ranked_chunks)
        
        processing_time = time.time() - start_time
        
        # Step 9: Audit the query
        accessed_doc_ids = list(set([chunk.document_id for chunk in ranked_chunks]))
        self._audit_query(user_id, question, answer, accessed_doc_ids, True, share_code)
        
        # Step 10: Return result
        return {
            'answer': answer,
            'sources': sources,
            'confidence': confidence,
            'processing_time': processing_time
        }
    
    def generate_query_embedding(self, text: str) -> List[float]:
        """Generate vector embedding for query text.
        
        Args:
            text: Query text to embed
            
        Returns:
            Vector embedding as list of floats
            
        Raises:
            ValueError: If text is empty
            OllamaServiceUnavailableError: If Ollama service is not available
            
        Validates: Requirement 7.1
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")
        
        return self.ollama_client.generate_embedding(text)
    
    def retrieve_relevant_chunks(
        self,
        user_id: uuid.UUID,
        embedding: List[float],
        accessible_doc_ids: List[uuid.UUID],
        limit: int = 50
    ) -> List[VectorChunk]:
        """Retrieve relevant chunks using similarity search with privacy filtering.
        
        This performs vector similarity search and filters results to only include
        chunks from documents the user has access to.
        
        Args:
            user_id: UUID of the user
            embedding: Query embedding vector
            accessible_doc_ids: List of document IDs the user can access
            limit: Maximum number of results to return
            
        Returns:
            List of VectorChunk objects ordered by similarity (highest first)
            
        Validates: Requirements 7.2, 7.3, 16.1, 16.2
        """
        if not accessible_doc_ids:
            return []
        
        # Perform similarity search using pgvector's cosine distance operator
        # The <=> operator computes cosine distance (lower is more similar)
        # We order by distance ascending to get most similar chunks first
        chunks = self.db.query(VectorChunk).filter(
            VectorChunk.document_id.in_(accessible_doc_ids)
        ).order_by(
            VectorChunk.embedding.cosine_distance(embedding)
        ).limit(limit).all()
        
        return chunks
    
    def rank_results(
        self,
        chunks: List[VectorChunk],
        query: str
    ) -> List[VectorChunk]:
        """Rank and reorder chunks by relevance.
        
        Currently, chunks are already ranked by similarity from the database query.
        This method is a placeholder for future ranking enhancements (e.g., reranking).
        
        Args:
            chunks: List of chunks to rank
            query: Original query text
            
        Returns:
            Ranked list of chunks (ordered by relevance, highest first)
            
        Validates: Requirements 16.2, 16.3
        """
        # Chunks are already ordered by similarity from database
        # Future enhancement: implement reranking algorithm here
        return chunks
    
    def build_context(
        self,
        chunks: List[VectorChunk]
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """Build context string from chunks including image descriptions.
        
        This creates the context that will be provided to the LLM for generation.
        It includes:
        - Chunk text content
        - Image descriptions for referenced images
        - OCR text from images
        
        Args:
            chunks: List of chunks to include in context
            
        Returns:
            Tuple of (context_string, sources_list)
            - context_string: Formatted context for LLM
            - sources_list: List of source reference dictionaries
            
        Validates: Requirements 7.4, 7.6
        """
        context_parts = []
        sources = []
        
        for idx, chunk in enumerate(chunks, 1):
            # Get document information
            document = self.db.query(Document).filter(
                Document.document_id == chunk.document_id
            ).first()
            
            if not document:
                continue
            
            # Add chunk content
            context_parts.append(f"[Source {idx}]")
            context_parts.append(f"Document: {document.file_name}")
            if chunk.page_number:
                context_parts.append(f"Page: {chunk.page_number}")
            context_parts.append(f"Content: {chunk.content}")
            
            # Add image descriptions and OCR text if present
            if chunk.image_references:
                for image_id in chunk.image_references:
                    image = self.db.query(Image).filter(
                        Image.image_id == uuid.UUID(image_id)
                    ).first()
                    
                    if image:
                        if image.description:
                            context_parts.append(f"[Image Description: {image.description}]")
                        if image.ocr_text:
                            context_parts.append(f"[OCR Text: {image.ocr_text}]")
            
            context_parts.append("")  # Empty line between sources
            
            # Track source for citation
            sources.append({
                'document_id': str(chunk.document_id),
                'document_name': document.file_name,
                'page_number': chunk.page_number,
                'excerpt': chunk.content[:200] + "..." if len(chunk.content) > 200 else chunk.content
            })
        
        context = "\n".join(context_parts)
        return context, sources
    
    def generate_response(
        self,
        question: str,
        context: str
    ) -> str:
        """Generate natural language response using Ollama.
        
        Args:
            question: User's question
            context: Context built from relevant chunks
            
        Returns:
            Generated natural language answer
            
        Raises:
            OllamaServiceUnavailableError: If Ollama service is not available
            
        Validates: Requirement 7.5
        """
        # Build prompt for LLM
        prompt = self._build_prompt(question, context)
        
        # Generate response using Ollama
        system_prompt = (
            "You are a helpful assistant that answers questions based on the provided context. "
            "Only use information from the context to answer questions. "
            "If the context doesn't contain enough information to answer the question, say so. "
            "Be concise and accurate."
        )
        
        answer = self.ollama_client.generate_response(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=0.7
        )
        
        return answer
    
    def calculate_confidence(
        self,
        chunks: List[VectorChunk]
    ) -> float:
        """Calculate confidence score based on similarity scores.
        
        The confidence score is based on:
        - Number of relevant chunks found
        - Similarity scores of top chunks
        
        Args:
            chunks: List of retrieved chunks
            
        Returns:
            Confidence score between 0.0 and 1.0
            
        Validates: Requirement 7.7
        """
        if not chunks:
            return 0.0
        
        # Simple confidence calculation based on number of chunks
        # More sophisticated approaches could use actual similarity scores
        # For now, we use a simple heuristic:
        # - 1+ chunks: base confidence of 0.5
        # - 3+ chunks: confidence of 0.7
        # - 5+ chunks: confidence of 0.9
        
        num_chunks = len(chunks)
        
        if num_chunks >= 5:
            return 0.9
        elif num_chunks >= 3:
            return 0.7
        elif num_chunks >= 1:
            return 0.5
        else:
            return 0.0
    
    def _build_prompt(self, question: str, context: str) -> str:
        """Build prompt for LLM generation.
        
        Args:
            question: User's question
            context: Context from relevant chunks
            
        Returns:
            Formatted prompt string
        """
        prompt = f"""Based on the following context, please answer the question.

Context:
{context}

Question: {question}

Answer:"""
        
        return prompt
    
    def _audit_query(
        self,
        user_id: uuid.UUID,
        question: str,
        answer: str,
        document_ids: List[uuid.UUID],
        success: bool,
        share_code: Optional[str] = None
    ) -> None:
        """Create audit log entry for query.
        
        Args:
            user_id: UUID of the user
            question: Query text
            answer: Generated answer
            document_ids: List of accessed document IDs
            success: Whether query was successful
            share_code: Optional share code used
            
        Validates: Requirements 10.3, 7.6
        """
        details = {
            'query': question,
            'response': answer,
            'document_ids': [str(doc_id) for doc_id in document_ids]
        }
        
        if share_code:
            details['share_code_used'] = share_code
        
        audit_entry = AuditLog(
            user_id=user_id,
            action=AuditAction.QUERY,
            success=success,
            details=details
        )
        
        self.db.add(audit_entry)
        self.db.commit()
