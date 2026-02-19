# Implementation Plan: Privacy-Focused RAG Chatbot System

## Overview

This implementation plan creates a local-first, privacy-focused RAG chatbot system using Python. The system processes multi-modal documents (PDF, Word, Excel, text, images) entirely on local infrastructure using Ollama models. It implements per-user data isolation, time-limited document sharing via share codes, comprehensive audit logging, and superuser administrative capabilities. All processing occurs locally with no internet access, ensuring complete privacy for sensitive personal documents.

## Technical Stack

- Backend: Python 3.10+ with FastAPI
- Database: PostgreSQL 14+ with pgvector extension
- AI: Ollama (local LLM server)
- Document Processing: PyPDF2, python-docx, openpyxl, Pillow
- Authentication: bcrypt, PyJWT
- Testing: pytest, Hypothesis (property-based testing)

## Tasks

- [x] 1. Set up project structure and core infrastructure
  - Create Python project with virtual environment
  - Set up FastAPI application structure
  - Configure PostgreSQL database with pgvector extension
  - Create database schema for users, documents, chunks, images, share codes, and audit logs
  - Set up environment configuration (database URL, Ollama endpoint, secrets)
  - Create requirements.txt with all dependencies
  - _Requirements: 11.1, 11.2, 11.3, 11.4_

- [ ] 2. Implement authentication and session management
  - [x] 2.1 Create User model and database table
    - Define User model with userId (UUID), username, passwordHash, role, createdAt, lastLogin
    - Implement database migrations for users table
    - Add username uniqueness constraint
    - _Requirements: 19.1, 19.2, 19.5_

  - [x] 2.2 Implement password hashing and authentication
    - Create password hashing function using bcrypt with cost factor 12+
    - Implement authenticate() function to validate credentials
    - Create session token generation using PyJWT with 256-bit secure random
    - Implement session validation with expiration checking (24 hours)
    - _Requirements: 1.1, 1.2, 1.5, 15.1, 15.2, 15.5, 19.3_

  - [ ]* 2.3 Write property test for password security
    - **Property 12: Password Security**
    - **Validates: Requirements 1.5, 19.3**

  - [x] 2.4 Implement session management endpoints
    - Create POST /auth/login endpoint
    - Create POST /auth/logout endpoint with session revocation
    - Create middleware for session validation on protected routes
    - _Requirements: 1.3, 1.4, 1.6, 15.3, 15.4_

  - [ ]* 2.5 Write property test for session expiration
    - **Property 11: Session Expiration Enforcement**
    - **Validates: Requirements 1.3, 1.4, 15.1, 15.2, 15.3**

  - [ ]* 2.6 Write unit tests for authentication
    - Test successful login creates session
    - Test invalid credentials rejection
    - Test session expiration
    - Test logout revokes session
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.6_

- [ ] 3. Implement authorization and access control
  - [ ] 3.1 Create permission checking system
    - Implement checkPermissions() function for user/document access
    - Implement role-based access control (Regular_User vs Superuser)
    - Create decorator for protecting endpoints by role
    - _Requirements: 2.3, 3.1, 3.2_

  - [ ] 3.2 Implement per-user data isolation
    - Add ownerId filtering to all document queries
    - Implement accessibleDocuments calculation (own docs + share codes)
    - Create database query filters for user isolation
    - _Requirements: 2.1, 2.2, 2.4, 2.5_

  - [ ]* 3.3 Write property test for user isolation
    - **Property 1: User Isolation Invariant**
    - **Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**

  - [ ]* 3.4 Write property test for superuser access
    - **Property 7: Superuser Omniscience**
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5**

- [ ] 4. Implement document models and database schema
  - [ ] 4.1 Create Document model and table
    - Define Document model with documentId, ownerId, fileName, fileType, uploadDate, size, status, metadata
    - Create database migration for documents table
    - Add foreign key constraint to users table
    - _Requirements: 17.1, 17.2, 17.3, 17.6_

  - [ ] 4.2 Create VectorChunk model and table
    - Define VectorChunk model with chunkId, documentId, ownerId, content, embedding, metadata
    - Create database migration with pgvector column for embeddings
    - Add indexes for ownerId and documentId
    - Create vector similarity search index (HNSW or IVF)
    - _Requirements: 5.5, 18.1, 18.2, 18.3, 18.4_

  - [ ] 4.3 Create Image model and table
    - Define Image model with imageId, documentId, ownerId, imageData, format, analysis, ocrText, structuredData
    - Create database migration for images table
    - Add foreign key constraint to documents table
    - _Requirements: 6.5, 17.5_

  - [ ] 4.4 Create ShareCode model and table
    - Define ShareCode model with code, documentId, ownerId, createdAt, expiresAt, usageCount, lastUsedBy, lastUsedAt
    - Create database migration for share_codes table
    - Add unique constraint on code column
    - Add index on expiresAt for efficient cleanup
    - _Requirements: 8.1, 8.2, 8.3_

  - [ ] 4.5 Create AuditLog model and table
    - Define AuditLog model with entryId, timestamp, userId, action, resourceId, ipAddress, success, details
    - Create database migration for audit_logs table
    - Add indexes on userId, action, and timestamp
    - Make table append-only (no updates or deletes)
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7, 10.8_

- [ ] 5. Checkpoint - Ensure database schema is complete
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 6. Implement Ollama client integration
  - [ ] 6.1 Create Ollama client wrapper
    - Implement connection to local Ollama service
    - Create generateEmbedding() function for text embeddings
    - Create generateResponse() function for text generation
    - Create analyzeImageWithVision() function for vision model
    - Add error handling for service unavailable
    - _Requirements: 11.1, 11.2, 11.3, 13.2_

  - [ ]* 6.2 Write property test for embedding determinism
    - **Property 3: Embedding Determinism**
    - **Validates: Requirement 5.6**

  - [ ]* 6.3 Write unit tests for Ollama client
    - Test embedding generation
    - Test text generation
    - Test vision model analysis
    - Test error handling when service unavailable
    - _Requirements: 11.1, 11.2, 11.3, 13.2_

- [ ] 7. Implement document parsing and text extraction
  - [ ] 7.1 Create PDF parser
    - Implement extractPDFContent() using PyPDF2
    - Extract text content by page
    - Extract embedded images from PDF
    - Handle corrupted PDFs gracefully
    - _Requirements: 4.1, 13.1_

  - [ ] 7.2 Create Word document parser
    - Implement extractWordContent() using python-docx
    - Extract text content and formatting
    - Extract embedded images
    - _Requirements: 4.2_

  - [ ] 7.3 Create Excel parser
    - Implement extractExcelContent() using openpyxl
    - Extract cell contents as structured text
    - Handle multiple sheets
    - _Requirements: 4.3_

  - [ ] 7.4 Create text file parser
    - Implement extractTextContent() for plain text files
    - Handle various text encodings (UTF-8, Latin-1, etc.)
    - _Requirements: 4.4_

  - [ ] 7.5 Implement file validation
    - Create validateFileSize() function (max 100MB for documents, 10MB for images)
    - Create validateFileType() function for supported formats
    - Create validateImageFormat() function (PNG, JPG, JPEG, GIF, BMP)
    - _Requirements: 14.1, 14.2, 14.3, 14.4, 14.5, 14.6_

  - [ ]* 7.6 Write unit tests for document parsers
    - Test PDF extraction with sample files
    - Test Word extraction with sample files
    - Test Excel extraction with sample files
    - Test text file extraction
    - Test file validation
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 14.1, 14.2, 14.3, 14.4, 14.5, 14.6_

- [ ] 8. Implement text chunking algorithm
  - [ ] 8.1 Create text chunking function
    - Implement chunkText() with configurable chunk size and overlap
    - Preserve sentence boundaries where possible
    - Link chunks with previousChunkId and nextChunkId
    - Record position and page number in metadata
    - _Requirements: 5.1, 5.2, 5.3, 18.1, 18.2, 18.3, 18.4_

  - [ ]* 8.2 Write property test for chunk overlap
    - **Property 8: Chunk Overlap Consistency**
    - **Validates: Requirement 5.2**

  - [ ]* 8.3 Write unit tests for text chunking
    - Test chunk size limits
    - Test overlap between adjacent chunks
    - Test sentence boundary preservation
    - Test chunk linking (previousChunkId/nextChunkId)
    - _Requirements: 5.1, 5.2, 5.3, 18.1, 18.2_

- [ ] 9. Implement image analysis with Ollama vision
  - [ ] 9.1 Create image analyzer component
    - Implement analyzeImage() function using Ollama vision model
    - Generate natural language descriptions for images
    - Extract OCR text from images with visible text
    - Classify image types (receipt, certificate, embedded, standalone)
    - _Requirements: 6.1, 6.2_

  - [ ] 9.2 Implement structured data extraction
    - Create parseReceiptData() for receipt images (merchant, date, total, items)
    - Create parseCertificateData() for certificates (issuer, recipient, dates, number)
    - Handle extraction failures gracefully
    - _Requirements: 6.3, 6.4_

  - [ ] 9.3 Add image analysis timeout handling
    - Implement timeout for vision model calls (30 seconds)
    - Continue document processing if image analysis fails
    - Mark images as "analysis pending" on timeout
    - _Requirements: 13.4_

  - [ ]* 9.4 Write property test for image analysis consistency
    - **Property 9: Image Analysis Consistency**
    - **Validates: Requirement 6.6**

  - [ ]* 9.5 Write unit tests for image analyzer
    - Test image description generation
    - Test OCR text extraction
    - Test receipt data extraction
    - Test certificate data extraction
    - Test timeout handling
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 13.4_

- [ ] 10. Checkpoint - Ensure document processing components are working
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 11. Implement document processing service
  - [ ] 11.1 Create main document processing workflow
    - Implement processDocument() function following design algorithm
    - Create document record with PROCESSING status
    - Route to appropriate parser based on file type
    - Process all extracted images through image analyzer
    - Generate text chunks with overlap
    - Generate embeddings for all chunks using Ollama
    - Store chunks and vectors in database with ownerId
    - Update document status to COMPLETED
    - _Requirements: 4.6, 4.7, 5.4, 5.5, 17.4, 17.5_

  - [ ] 11.2 Implement error handling for document processing
    - Set document status to FAILED on errors
    - Store error messages in document metadata
    - Rollback partial transactions on failure
    - _Requirements: 13.1, 13.3_

  - [ ]* 11.3 Write property test for document processing completeness
    - **Property 4: Document Processing Completeness**
    - **Validates: Requirements 4.6, 5.5**

  - [ ]* 11.4 Write integration tests for document processing
    - Test end-to-end PDF processing
    - Test end-to-end Word processing
    - Test end-to-end Excel processing
    - Test image processing
    - Test error handling
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7_

- [ ] 12. Implement document upload endpoint
  - [ ] 12.1 Create POST /documents/upload endpoint
    - Accept multipart file upload
    - Validate user session
    - Validate file size and type
    - Call processDocument() asynchronously
    - Return document ID and processing status
    - _Requirements: 2.1, 14.1, 14.2, 14.3, 14.4, 14.5_

  - [ ] 12.2 Create GET /documents endpoint
    - Return list of user's documents with metadata
    - Filter by ownerId for regular users
    - Return all documents for superusers
    - _Requirements: 2.2, 3.1, 17.6_

  - [ ] 12.3 Create GET /documents/{documentId} endpoint
    - Return document details and metadata
    - Verify user has access to document
    - _Requirements: 2.3, 17.6_

- [ ] 13. Implement RAG query service
  - [ ] 13.1 Create query embedding and retrieval
    - Implement generateQueryEmbedding() function
    - Implement retrieveRelevantChunks() with similarity search
    - Filter chunks by accessible document IDs (ownerId + share codes)
    - Rank results by similarity score
    - Limit to top-k results (configurable, default 50)
    - _Requirements: 7.1, 7.2, 7.3, 16.1, 16.2, 16.3, 16.4, 16.5_

  - [ ] 13.2 Create context building with image descriptions
    - Implement buildContext() function
    - Include chunk content in context
    - Add image descriptions and OCR text for referenced images
    - Track source documents for citations
    - _Requirements: 7.4, 7.6_

  - [ ] 13.3 Create response generation
    - Implement generateResponse() using Ollama
    - Build prompt with question and context
    - Generate natural language answer
    - Calculate confidence score based on similarity scores
    - Return answer with source citations
    - _Requirements: 7.5, 7.6, 7.7_

  - [ ]* 13.4 Write property test for query result filtering
    - **Property 15: Query Result Filtering**
    - **Validates: Requirements 7.3, 2.2**

  - [ ]* 13.5 Write unit tests for RAG query service
    - Test query embedding generation
    - Test similarity search with filtering
    - Test context building with images
    - Test response generation
    - Test source citation
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7_

- [ ] 14. Implement RAG query endpoint
  - [ ] 14.1 Create POST /query endpoint
    - Accept query text and optional share code
    - Validate user session
    - Determine accessible documents (own + share code)
    - Call RAG query service
    - Return answer, sources, confidence, and processing time
    - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7_

- [ ] 15. Checkpoint - Ensure RAG query system is working
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 16. Implement share code service
  - [ ] 16.1 Create share code generation
    - Implement generateShareCode() function following design algorithm
    - Generate cryptographically secure 12-character alphanumeric code
    - Ensure uniqueness across active codes
    - Calculate expiration time (12:00:00 AM EST next day)
    - Store share code in database
    - _Requirements: 8.1, 8.2, 8.3_

  - [ ] 16.2 Create share code validation
    - Implement validateShareCode() function
    - Check code exists and not expired
    - Update usageCount and lastUsedBy on valid use
    - Return document access information
    - _Requirements: 8.4, 8.5_

  - [ ] 16.3 Create share code revocation
    - Implement revokeShareCode() function
    - Verify user owns the document
    - Delete share code from database
    - _Requirements: 8.6_

  - [ ]* 16.4 Write property test for share code temporal validity
    - **Property 2: Share Code Temporal Validity**
    - **Validates: Requirements 8.3, 8.5**

  - [ ]* 16.5 Write property test for share code uniqueness
    - **Property 10: Share Code Uniqueness**
    - **Validates: Requirement 8.2**

  - [ ]* 16.6 Write property test for share code format
    - **Property 16: Share Code Format and Expiration**
    - **Validates: Requirements 8.1, 8.3**

  - [ ]* 16.7 Write unit tests for share code service
    - Test code generation and uniqueness
    - Test expiration calculation
    - Test validation with valid code
    - Test validation with expired code
    - Test revocation
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6_

- [ ] 17. Implement share code endpoints
  - [ ] 17.1 Create POST /share-codes endpoint
    - Accept documentId
    - Verify user owns document
    - Generate share code
    - Return code and expiration time
    - _Requirements: 8.1, 8.2, 8.3_

  - [ ] 17.2 Create GET /share-codes endpoint
    - Return list of user's active share codes
    - Include document names and expiration times
    - _Requirements: 8.1_

  - [ ] 17.3 Create DELETE /share-codes/{code} endpoint
    - Verify user owns the document
    - Revoke share code
    - _Requirements: 8.6_

- [ ] 18. Implement daily share code refresh scheduler
  - [ ] 18.1 Create share code refresh function
    - Implement refreshAllShareCodes() following design algorithm
    - Get all active share codes
    - Regenerate each code with new random value
    - Update expiration to next 12:00:00 AM EST
    - Reset usage counters
    - Delete expired codes
    - _Requirements: 9.1, 9.2, 9.3, 9.4, 9.5_

  - [ ] 18.2 Create scheduler for daily execution
    - Set up APScheduler or similar for cron-like scheduling
    - Schedule refresh at 12:00:00 AM EST daily
    - Log refresh completion with count
    - _Requirements: 9.1, 9.6_

  - [ ]* 18.3 Write property test for share code refresh
    - **Property 23: Share Code Refresh Regeneration**
    - **Validates: Requirements 9.2, 9.3**

  - [ ]* 18.4 Write unit tests for share code refresh
    - Test code regeneration
    - Test expiration update
    - Test usage counter reset
    - Test expired code cleanup
    - _Requirements: 9.2, 9.3, 9.4, 9.5_

- [ ] 19. Implement audit logging service
  - [ ] 19.1 Create audit logging functions
    - Implement auditLog() function for creating entries
    - Create helper functions for each action type (login, upload, query, etc.)
    - Ensure all entries are immutable (append-only)
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7, 10.8_

  - [ ] 19.2 Integrate audit logging into all services
    - Add audit log calls to authentication service (login, logout, failures)
    - Add audit log calls to document service (upload, delete)
    - Add audit log calls to RAG service (queries with details)
    - Add audit log calls to share code service (generation, usage)
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7_

  - [ ]* 19.3 Write property test for audit trail completeness
    - **Property 5: Audit Trail Completeness**
    - **Validates: Requirements 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7**

  - [ ]* 19.4 Write property test for authentication failure logging
    - **Property 19: Authentication Failure Logging**
    - **Validates: Requirements 1.2, 10.7**

  - [ ]* 19.5 Write unit tests for audit logging
    - Test log entry creation
    - Test immutability (no updates/deletes)
    - Test all action types logged
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7, 10.8_

- [ ] 20. Checkpoint - Ensure audit logging is comprehensive
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 21. Implement document deletion
  - [ ] 21.1 Create document deletion service
    - Implement deleteDocument() function
    - Verify user owns document (or is superuser)
    - Delete document record
    - Delete all associated chunks from vector database
    - Delete all associated images
    - Invalidate all share codes for document
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5_

  - [ ] 21.2 Create DELETE /documents/{documentId} endpoint
    - Validate user session and ownership
    - Call deleteDocument() service
    - Log deletion in audit log
    - _Requirements: 12.1, 12.7_

  - [ ]* 21.3 Write property test for deletion completeness
    - **Property 13: Document Deletion Completeness**
    - **Validates: Requirements 12.2, 12.3, 12.4, 12.5**

  - [ ]* 21.4 Write property test for ownership verification
    - **Property 20: Document Ownership Verification**
    - **Validates: Requirement 12.1**

  - [ ]* 21.5 Write unit tests for document deletion
    - Test successful deletion
    - Test ownership verification
    - Test cascade deletion of chunks, images, share codes
    - Test unauthorized deletion attempt
    - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5_

- [ ] 22. Implement admin service for superusers
  - [ ] 22.1 Create user management functions
    - Implement getAllUsers() for superusers
    - Implement createUser() with validation
    - Implement deleteUser() with cascade deletion
    - _Requirements: 3.2, 12.6, 19.1, 19.2, 19.4, 19.5, 19.6_

  - [ ] 22.2 Create system statistics functions
    - Implement getSystemStats() for real-time metrics
    - Calculate total users, documents, queries, storage, active share codes
    - _Requirements: 20.1, 20.2, 20.3, 20.4, 20.5, 20.6_

  - [ ] 22.3 Create user activity monitoring
    - Implement viewUserActivity() for superusers
    - Return recent queries, uploads, and active share codes
    - _Requirements: 3.5_

  - [ ] 22.4 Create audit log access
    - Implement getAuditLogs() with filtering
    - Support filters by userId, action, date range
    - _Requirements: 3.3_

  - [ ]* 22.5 Write property test for system statistics accuracy
    - **Property 25: System Statistics Accuracy**
    - **Validates: Requirements 20.1, 20.2, 20.3, 20.4, 20.5, 20.6**

  - [ ]* 22.6 Write unit tests for admin service
    - Test getAllUsers()
    - Test createUser() with validation
    - Test deleteUser() cascade
    - Test getSystemStats()
    - Test viewUserActivity()
    - Test getAuditLogs() with filters
    - _Requirements: 3.2, 3.3, 3.5, 19.1, 19.2, 19.4, 19.5, 19.6, 20.1, 20.2, 20.3, 20.4, 20.5, 20.6_

- [ ] 23. Implement admin endpoints
  - [ ] 23.1 Create GET /admin/users endpoint
    - Require superuser role
    - Return all users with metadata
    - _Requirements: 3.2, 19.6_

  - [ ] 23.2 Create POST /admin/users endpoint
    - Require superuser role
    - Create new user with validation
    - _Requirements: 19.1, 19.2, 19.3, 19.4, 19.5_

  - [ ] 23.3 Create DELETE /admin/users/{userId} endpoint
    - Require superuser role
    - Delete user and all associated data
    - _Requirements: 12.6_

  - [ ] 23.4 Create GET /admin/documents endpoint
    - Require superuser role
    - Return all documents across all users
    - _Requirements: 3.1_

  - [ ] 23.5 Create GET /admin/audit-logs endpoint
    - Require superuser role
    - Return audit logs with filtering
    - _Requirements: 3.3_

  - [ ] 23.6 Create GET /admin/stats endpoint
    - Require superuser role
    - Return system statistics
    - _Requirements: 3.4, 20.1, 20.2, 20.3, 20.4, 20.5, 20.6_

  - [ ] 23.7 Create GET /admin/users/{userId}/activity endpoint
    - Require superuser role
    - Return user activity details
    - _Requirements: 3.5_

- [ ] 24. Implement privacy and security measures
  - [ ] 24.1 Create network monitoring
    - Implement network connection logging
    - Block external network connections (except local Ollama)
    - Log security alerts for external connection attempts
    - _Requirements: 11.4, 11.5_

  - [ ] 24.2 Implement error handling for unauthorized access
    - Return 403 Forbidden without revealing document existence
    - Log unauthorized access attempts
    - _Requirements: 13.6_

  - [ ] 24.3 Add rate limiting for authentication
    - Implement rate limiting on login endpoint
    - Prevent brute force attacks
    - _Requirements: 1.2_

  - [ ]* 24.4 Write property test for privacy guarantee
    - **Property 6: Privacy Guarantee - No Internet Access**
    - **Validates: Requirements 11.1, 11.2, 11.3, 11.4**

- [ ] 25. Checkpoint - Ensure security measures are in place
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 26. Create API documentation and setup scripts
  - [ ] 26.1 Create API documentation
    - Document all endpoints with request/response examples
    - Create OpenAPI/Swagger specification
    - Document authentication requirements
    - _Requirements: All API endpoints_

  - [ ] 26.2 Create database setup script
    - Create script to initialize PostgreSQL database
    - Install pgvector extension
    - Run all migrations
    - Create initial superuser account
    - _Requirements: Infrastructure setup_

  - [ ] 26.3 Create deployment documentation
    - Document Ollama installation and model downloads
    - Document environment configuration
    - Document running the application
    - Document firewall configuration for privacy
    - _Requirements: 11.1, 11.2, 11.3, 11.4_

- [ ] 27. Integration testing and end-to-end workflows
  - [ ]* 27.1 Write integration test for document upload and query
    - Test complete workflow: upload PDF → process → query → verify response
    - Test with multiple file types
    - Test image analysis integration
    - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5, 7.1, 7.2, 7.3, 7.4, 7.5_

  - [ ]* 27.2 Write integration test for share code workflow
    - Test: User1 uploads → generate share code → User2 queries with code → verify access
    - Test share code expiry
    - Test daily refresh
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 9.1, 9.2, 9.3_

  - [ ]* 27.3 Write integration test for superuser access
    - Test: Multiple users upload → superuser queries all → verify full access
    - Test superuser views audit logs
    - Test superuser views system stats
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_

  - [ ]* 27.4 Write integration test for multi-modal processing
    - Test: Upload document with embedded images → verify text and images processed
    - Test: Query about image content → verify image descriptions used
    - _Requirements: 4.1, 4.2, 6.1, 6.2, 7.4_

  - [ ]* 27.5 Write integration test for user isolation
    - Test: User1 uploads → User2 queries without share code → verify no access
    - Test: User1 uploads → User2 queries with share code → verify access granted
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 8.4_

- [ ] 28. Final checkpoint and system validation
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation throughout implementation
- Property tests validate universal correctness properties from the design
- Unit tests validate specific examples and edge cases
- Integration tests validate end-to-end workflows
- All implementation uses Python with FastAPI, PostgreSQL, and Ollama
- System operates entirely locally with no internet access for privacy
