"""
Document processing service for handling document uploads and processing.

This service orchestrates the complete document processing workflow:
1. Create document record with PROCESSING status
2. Route to appropriate parser based on file type
3. Process all extracted images through image analyzer
4. Generate text chunks with overlap
5. Generate embeddings for all chunks using Ollama
6. Store chunks and vectors in database with ownerId
7. Update document status to COMPLETED or FAILED
"""

import logging
import uuid
from typing import Dict, Any, Optional, List
from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError

from app.models.document import Document, FileType, ProcessingStatus
from app.models.chunk import VectorChunk
from app.models.image import Image
from app.services.audit_service import AuditService
from app.services.document_parser import (
    validateFileSize,
    validateFileType,
    extractPDFContent,
    extractWordContent,
    extractExcelContent,
    extractTextContent,
    chunkText,
    ValidationError,
    ParsingError
)
from app.services.image_analyzer import ImageAnalyzer, ImageType
from app.services.ollama_client import OllamaClient, OllamaServiceUnavailableError

logger = logging.getLogger(__name__)


class DocumentProcessingError(Exception):
    """Exception raised for document processing errors."""
    pass


class DocumentProcessingService:
    """Service for processing uploaded documents."""
    
    def __init__(
        self,
        ollama_client: Optional[OllamaClient] = None,
        image_analyzer: Optional[ImageAnalyzer] = None
    ):
        """
        Initialize document processing service.
        
        Args:
            ollama_client: Optional OllamaClient instance
            image_analyzer: Optional ImageAnalyzer instance
        """
        self.ollama_client = ollama_client or OllamaClient()
        self.image_analyzer = image_analyzer or ImageAnalyzer(self.ollama_client)
        
        # Configuration
        self.chunk_size = 1000
        self.chunk_overlap = 200
    
    def processDocument(
        self,
        db: Session,
        user_id: uuid.UUID,
        file_name: str,
        file_data: bytes
    ) -> Dict[str, Any]:
        """
        Process uploaded document following the design algorithm.
        
        This function implements the complete document processing workflow:
        1. Validate file and create document record with PROCESSING status
        2. Extract content based on file type (PDF, DOCX, XLSX, TXT, IMAGE)
        3. Process all extracted images through image analyzer
        4. Generate text chunks with overlap
        5. Generate embeddings for all chunks using Ollama
        6. Store chunks and vectors in database with ownerId
        7. Update document status to COMPLETED
        
        Args:
            db: Database session
            user_id: UUID of the user uploading the document
            file_name: Original filename
            file_data: Raw file data as bytes
            
        Returns:
            Dictionary containing:
                - document_id: UUID of created document
                - status: Processing status (COMPLETED or FAILED)
                - chunks: List of created chunk IDs
                - images: List of created image IDs
                - error: Error message if processing failed
                
        Raises:
            DocumentProcessingError: If processing fails critically
            
        Requirements: 4.6, 4.7, 5.4, 5.5, 17.4, 17.5
        """
        document_id = None
        
        try:
            # Step 1: Validate file
            logger.info(f"Starting document processing for user {user_id}: {file_name}")
            
            file_type = validateFileType(file_name)
            validateFileSize(file_data, file_type)
            
            # Step 2: Create document record with PROCESSING status
            document_id = uuid.uuid4()
            document = Document(
                document_id=document_id,
                owner_id=user_id,
                file_name=file_name,
                file_type=file_type,
                size=len(file_data),
                status=ProcessingStatus.PROCESSING,
                doc_metadata={},
                chunks=[],
                images=[]
            )
            
            db.add(document)
            db.commit()
            logger.info(f"Created document record {document_id} with PROCESSING status")
            
            # Step 3: Extract content based on file type
            content = self._extractContent(file_data, file_type)
            logger.info(f"Extracted content: {len(content.get('text', ''))} chars, {len(content.get('images', []))} images")
            
            # Step 4: Process all extracted images through image analyzer
            image_records = []
            for idx, image_info in enumerate(content.get('images', [])):
                try:
                    logger.info(f"Processing image {idx + 1}/{len(content['images'])}")
                    image_record = self._processImage(
                        db=db,
                        document_id=document_id,
                        owner_id=user_id,
                        image_data=image_info['data'],
                        image_format=image_info['format'],
                        page_number=image_info.get('page_number')
                    )
                    image_records.append(image_record)
                except Exception as e:
                    # Log error but continue processing - image analysis is not critical
                    logger.warning(f"Failed to process image {idx + 1}: {str(e)}")
            
            logger.info(f"Processed {len(image_records)} images successfully")
            
            # Step 5: Generate text chunks with overlap
            text_content = content.get('text', '')
            if not text_content.strip():
                logger.warning("No text content extracted from document")
                chunks_data = []
            else:
                chunks_data = chunkText(
                    text=text_content,
                    chunk_size=self.chunk_size,
                    chunk_overlap=self.chunk_overlap
                )
                logger.info(f"Generated {len(chunks_data)} text chunks")
            
            # Step 6: Generate embeddings and store chunks
            vector_chunks = []
            chunk_ids = []
            
            for i, chunk_data in enumerate(chunks_data):
                try:
                    logger.info(f"Generating embedding for chunk {i + 1}/{len(chunks_data)}")
                    
                    # Generate embedding using Ollama
                    embedding = self.ollama_client.generate_embedding(chunk_data['content'])
                    
                    # Create vector chunk
                    chunk_id = uuid.uuid4()
                    vector_chunk = VectorChunk(
                        chunk_id=chunk_id,
                        document_id=document_id,
                        owner_id=user_id,
                        content=chunk_data['content'],
                        embedding=embedding,
                        position=chunk_data['position'],
                        page_number=chunk_data.get('page_number'),
                        previous_chunk_id=None,  # Will be set after all chunks created
                        next_chunk_id=None,
                        image_references=[]
                    )
                    
                    vector_chunks.append(vector_chunk)
                    chunk_ids.append(chunk_id)
                    
                except OllamaServiceUnavailableError as e:
                    # Ollama service unavailable - fail the document processing
                    logger.error(f"Ollama service unavailable: {str(e)}")
                    raise DocumentProcessingError(f"Embedding service unavailable: {str(e)}")
                except Exception as e:
                    logger.error(f"Failed to process chunk {i + 1}: {str(e)}")
                    raise DocumentProcessingError(f"Failed to process chunk: {str(e)}")
            
            # Link chunks with previousChunkId and nextChunkId
            for i in range(len(vector_chunks)):
                if i > 0:
                    vector_chunks[i].previous_chunk_id = vector_chunks[i - 1].chunk_id
                if i < len(vector_chunks) - 1:
                    vector_chunks[i].next_chunk_id = vector_chunks[i + 1].chunk_id
            
            # Add all chunks to database
            for chunk in vector_chunks:
                db.add(chunk)
            
            logger.info(f"Created {len(vector_chunks)} vector chunks with embeddings")
            
            # Step 7: Update document status to COMPLETED
            document.status = ProcessingStatus.COMPLETED
            document.chunks = chunk_ids
            document.images = [img.image_id for img in image_records]
            document.doc_metadata = content.get('metadata', {})
            
            db.commit()
            logger.info(f"Document {document_id} processing completed successfully")
            
            # Log document upload to audit log
            audit_service = AuditService(db)
            audit_service.log_upload(
                user_id=str(user_id),
                document_id=str(document_id),
                file_name=file_name,
                file_type=file_type.value,
                file_size=len(file_data)
            )
            
            return {
                'document_id': str(document_id),
                'status': ProcessingStatus.COMPLETED.value,
                'chunks': [str(cid) for cid in chunk_ids],
                'images': [str(img.image_id) for img in image_records],
                'error': None
            }
            
        except (ValidationError, ParsingError) as e:
            # Validation or parsing errors - set document to FAILED
            logger.error(f"Document processing failed: {str(e)}")
            if document_id:
                self._setDocumentFailed(db, document_id, str(e))
            return {
                'document_id': str(document_id) if document_id else None,
                'status': ProcessingStatus.FAILED.value,
                'chunks': [],
                'images': [],
                'error': str(e)
            }
        except DocumentProcessingError as e:
            # Processing errors - set document to FAILED
            logger.error(f"Document processing failed: {str(e)}")
            if document_id:
                self._setDocumentFailed(db, document_id, str(e))
            return {
                'document_id': str(document_id) if document_id else None,
                'status': ProcessingStatus.FAILED.value,
                'chunks': [],
                'images': [],
                'error': str(e)
            }
        except Exception as e:
            # Unexpected errors - set document to FAILED and rollback
            logger.error(f"Unexpected error during document processing: {str(e)}")
            if document_id:
                try:
                    db.rollback()
                    self._setDocumentFailed(db, document_id, f"Unexpected error: {str(e)}")
                except Exception as rollback_error:
                    logger.error(f"Failed to rollback transaction: {str(rollback_error)}")
            return {
                'document_id': str(document_id) if document_id else None,
                'status': ProcessingStatus.FAILED.value,
                'chunks': [],
                'images': [],
                'error': f"Unexpected error: {str(e)}"
            }
    
    def _extractContent(self, file_data: bytes, file_type: FileType) -> Dict[str, Any]:
        """
        Extract content from file based on file type.
        
        Args:
            file_data: Raw file data
            file_type: Type of file
            
        Returns:
            Dictionary with extracted content (text, images, metadata)
            
        Raises:
            ParsingError: If extraction fails
        """
        if file_type == FileType.PDF:
            return extractPDFContent(file_data)
        elif file_type == FileType.DOCX:
            return extractWordContent(file_data)
        elif file_type == FileType.XLSX:
            return extractExcelContent(file_data)
        elif file_type == FileType.TXT:
            return extractTextContent(file_data)
        elif file_type == FileType.IMAGE:
            # For standalone images, return empty text and the image itself
            return {
                'text': '',
                'images': [{
                    'data': file_data,
                    'format': 'image'
                }],
                'metadata': {}
            }
        else:
            raise ParsingError(f"Unsupported file type: {file_type}")
    
    def _processImage(
        self,
        db: Session,
        document_id: uuid.UUID,
        owner_id: uuid.UUID,
        image_data: bytes,
        image_format: str,
        page_number: Optional[int] = None
    ) -> Image:
        """
        Process image through image analyzer and store in database.
        
        Args:
            db: Database session
            document_id: Parent document ID
            owner_id: Document owner ID
            image_data: Raw image bytes
            image_format: Image format (png, jpg, etc.)
            page_number: Optional page number where image was found
            
        Returns:
            Created Image record
        """
        # Analyze image
        analysis = self.image_analyzer.analyzeImage(image_data)
        
        # Create image record
        image_id = uuid.uuid4()
        image_record = Image(
            image_id=image_id,
            document_id=document_id,
            owner_id=owner_id,
            image_data=image_data,
            format=image_format,
            description=analysis.get('description'),
            ocr_text=analysis.get('ocr_text'),
            image_type=analysis.get('image_type'),
            structured_data=analysis.get('structured_data'),
            confidence=str(analysis.get('confidence', 0.0))
        )
        
        db.add(image_record)
        
        return image_record
    
    def _setDocumentFailed(
        self,
        db: Session,
        document_id: uuid.UUID,
        error_message: str
    ) -> None:
        """
        Set document status to FAILED and store error message.
        
        Args:
            db: Database session
            document_id: Document ID
            error_message: Error message to store
            
        Requirements: 13.1, 13.3
        """
        try:
            document = db.query(Document).filter(
                Document.document_id == document_id
            ).first()
            
            if document:
                document.status = ProcessingStatus.FAILED
                document.error_message = error_message[:1000]  # Limit to 1000 chars
                db.commit()
                logger.info(f"Set document {document_id} to FAILED status")
        except Exception as e:
            logger.error(f"Failed to set document status to FAILED: {str(e)}")
            db.rollback()


# Global document processing service instance
document_processing_service = DocumentProcessingService()
