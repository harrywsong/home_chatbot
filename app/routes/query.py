"""Query routes for RAG query processing."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from app.database import get_db
from app.routes.auth import get_current_user
from app.services.rag_query_service import RAGQueryService
from app.services.ollama_client import OllamaServiceUnavailableError
import uuid


# Create router
router = APIRouter()


# Request models
class QueryRequest(BaseModel):
    """Query request model."""
    question: str = Field(..., min_length=1, max_length=2000, description="Natural language question")
    share_code: Optional[str] = Field(None, min_length=12, max_length=12, description="Optional 12-character share code")
    max_results: Optional[int] = Field(None, ge=1, le=100, description="Maximum number of results (default: 50)")


# Response models
class SourceReference(BaseModel):
    """Source reference model for citations."""
    document_id: str
    document_name: str
    page_number: Optional[int] = None
    excerpt: str


class QueryResponse(BaseModel):
    """Query response model."""
    success: bool
    answer: str
    sources: List[SourceReference]
    confidence: float = Field(..., ge=0.0, le=1.0)
    processing_time: float
    error: Optional[str] = None


@router.post("", response_model=QueryResponse, status_code=status.HTTP_200_OK)
async def query_documents(
    request: QueryRequest,
    db: Session = Depends(get_db),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Execute a RAG query over accessible documents.
    
    This endpoint accepts a natural language question and optional share code,
    then performs retrieval-augmented generation to answer the question using
    the user's accessible documents.
    
    The query process:
    1. Validates user session
    2. Determines accessible documents (own documents + share code documents)
    3. Generates query embedding using Ollama
    4. Retrieves relevant chunks via similarity search
    5. Filters results by access permissions
    6. Builds context including image descriptions and OCR text
    7. Generates natural language answer using Ollama
    8. Returns answer with source citations and confidence score
    
    Args:
        request: QueryRequest containing question and optional share code
        db: Database session
        current_user: Current authenticated user
        
    Returns:
        QueryResponse with answer, sources, confidence, and processing time
        
    Raises:
        HTTPException: 400 for invalid input, 503 for service unavailable
        
    Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7
    """
    try:
        # Extract user ID
        user_id = uuid.UUID(current_user['user_id'])
        
        # Validate question
        if not request.question or not request.question.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Question cannot be empty"
            )
        
        # Initialize RAG query service
        rag_service = RAGQueryService(db)
        
        # Execute query
        result = rag_service.query(
            user_id=user_id,
            question=request.question.strip(),
            share_code=request.share_code,
            max_results=request.max_results
        )
        
        # Convert sources to response format
        sources = [
            SourceReference(
                document_id=source['document_id'],
                document_name=source['document_name'],
                page_number=source.get('page_number'),
                excerpt=source['excerpt']
            )
            for source in result['sources']
        ]
        
        # Return successful response
        return QueryResponse(
            success=True,
            answer=result['answer'],
            sources=sources,
            confidence=result['confidence'],
            processing_time=result['processing_time']
        )
        
    except OllamaServiceUnavailableError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"AI service unavailable: {str(e)}"
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query processing failed: {str(e)}"
        )
