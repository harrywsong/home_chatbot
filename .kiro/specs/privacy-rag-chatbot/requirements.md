# Requirements Document: Privacy-Focused RAG Chatbot System

## Introduction

The Privacy-Focused RAG Chatbot is a local-first, multi-modal document processing system designed for home use with strict privacy guarantees. The system enables users to upload personal documents (PDFs, Word files, Excel spreadsheets, text files, and images), process them locally using Ollama AI models, and query their document collection using natural language. The system implements per-user data isolation with optional time-limited sharing capabilities, comprehensive audit logging, and a superuser role for system administration. All processing occurs entirely on local infrastructure with no internet access, ensuring complete privacy for sensitive personal documents.

## Glossary

- **System**: The Privacy-Focused RAG Chatbot application
- **User**: A person with an account in the system (regular user or superuser)
- **Regular_User**: A user with standard permissions (access only to their own documents)
- **Superuser**: A user with administrative privileges (access to all system data)
- **Document**: A file uploaded by a user (PDF, Word, Excel, text, or image)
- **Chunk**: A segment of text extracted from a document for embedding and retrieval
- **Embedding**: A vector representation of text used for semantic similarity search
- **Share_Code**: A time-limited alphanumeric code that grants temporary access to a document
- **Ollama**: The local AI service providing language models and vision models
- **RAG_Service**: The Retrieval-Augmented Generation query service
- **Vector_Database**: The database storing document embeddings for similarity search
- **Audit_Log**: A record of all user actions for security and compliance
- **Session**: An authenticated user connection with an expiration time
- **Image_Analyzer**: The component that processes images using vision models
- **Document_Processor**: The component that parses and processes uploaded documents

## Requirements

### Requirement 1: User Authentication and Session Management

**User Story:** As a user, I want to securely log in to the system, so that my personal documents remain private and protected.

#### Acceptance Criteria

1. WHEN a user provides valid credentials, THE System SHALL create a session token and grant access
2. WHEN a user provides invalid credentials, THE System SHALL reject the login attempt and log the failure
3. WHEN a session token is validated, THE System SHALL verify the token has not expired
4. WHEN a session expires, THE System SHALL require re-authentication before allowing further actions
5. THE System SHALL hash all passwords using bcrypt with a cost factor of at least 12
6. WHEN a user logs out, THE System SHALL revoke the session token immediately

### Requirement 2: Per-User Data Isolation

**User Story:** As a regular user, I want my documents to be completely isolated from other users, so that my privacy is guaranteed.

#### Acceptance Criteria

1. WHEN a Regular_User uploads a document, THE System SHALL associate the document exclusively with that user's ID
2. WHEN a Regular_User queries documents, THE System SHALL return results only from documents owned by that user
3. WHEN a Regular_User attempts to access another user's document without a valid Share_Code, THE System SHALL deny access
4. THE Vector_Database SHALL filter all similarity searches by the requesting user's accessible document IDs
5. WHEN storing document chunks, THE System SHALL tag each chunk with the owner's user ID

### Requirement 3: Superuser Administrative Access

**User Story:** As a superuser, I want full access to all system data and user activity, so that I can monitor system health and investigate issues.

#### Acceptance Criteria

1. WHEN a Superuser queries documents, THE System SHALL grant access to all documents regardless of ownership
2. WHEN a Superuser requests user information, THE System SHALL return data for all users in the system
3. WHEN a Superuser requests audit logs, THE System SHALL provide comprehensive logs with filtering capabilities
4. WHEN a Superuser requests system statistics, THE System SHALL return aggregate metrics across all users
5. THE System SHALL allow Superusers to view any user's activity including queries and uploads

### Requirement 4: Multi-Format Document Processing

**User Story:** As a user, I want to upload various document types, so that I can search across all my personal files regardless of format.

#### Acceptance Criteria

1. WHEN a user uploads a PDF file, THE Document_Processor SHALL extract text and embedded images
2. WHEN a user uploads a Word document, THE Document_Processor SHALL extract text content and embedded images
3. WHEN a user uploads an Excel spreadsheet, THE Document_Processor SHALL extract cell contents as structured text
4. WHEN a user uploads a text file, THE Document_Processor SHALL extract the raw text content
5. WHEN a user uploads an image file, THE Document_Processor SHALL process it as a standalone image
6. WHEN document processing completes successfully, THE System SHALL set the document status to COMPLETED
7. WHEN document processing fails, THE System SHALL set the document status to FAILED and store the error message

### Requirement 5: Text Chunking and Embedding Generation

**User Story:** As a user, I want my documents to be searchable by meaning, so that I can find information using natural language queries.

#### Acceptance Criteria

1. WHEN a document is processed, THE Document_Processor SHALL split the text into chunks of configurable size
2. WHEN creating chunks, THE System SHALL maintain overlap between adjacent chunks to preserve context
3. WHEN chunks are created, THE System SHALL preserve sentence boundaries where possible
4. WHEN a chunk is created, THE System SHALL generate a vector embedding using Ollama
5. THE System SHALL store each embedding in the Vector_Database with the associated chunk content and metadata
6. WHEN generating embeddings for the same text, THE System SHALL produce identical vectors (deterministic)

### Requirement 6: Image Analysis and OCR

**User Story:** As a user, I want images in my documents to be analyzed and made searchable, so that I can find information contained in receipts, certificates, and other visual content.

#### Acceptance Criteria

1. WHEN an image is extracted from a document, THE Image_Analyzer SHALL generate a natural language description using Ollama vision models
2. WHEN an image contains visible text, THE Image_Analyzer SHALL extract the text using OCR
3. WHEN an image is identified as a receipt, THE Image_Analyzer SHALL extract structured data including merchant, date, total, and line items
4. WHEN an image is identified as a certificate, THE Image_Analyzer SHALL extract structured data including issuer, recipient, dates, and certificate number
5. WHEN image analysis completes, THE System SHALL store the description and OCR text with the image metadata
6. WHEN analyzing the same image multiple times, THE Image_Analyzer SHALL produce consistent results

### Requirement 7: RAG Query Processing

**User Story:** As a user, I want to ask questions about my documents in natural language, so that I can quickly find information without manual searching.

#### Acceptance Criteria

1. WHEN a user submits a query, THE RAG_Service SHALL generate an embedding for the query text
2. WHEN searching for relevant content, THE RAG_Service SHALL perform similarity search in the Vector_Database
3. WHEN retrieving chunks, THE RAG_Service SHALL filter results to only include documents the user can access
4. WHEN building context for generation, THE RAG_Service SHALL include image descriptions and OCR text from referenced images
5. WHEN generating a response, THE RAG_Service SHALL use Ollama to create a natural language answer based on the retrieved context
6. WHEN returning results, THE System SHALL cite source documents with page numbers and excerpts
7. WHEN a query completes, THE System SHALL calculate and return a confidence score for the answer

### Requirement 8: Share Code Generation and Management

**User Story:** As a user, I want to share specific documents with family members temporarily, so that they can access information without compromising overall privacy.

#### Acceptance Criteria

1. WHEN a user requests a share code for their document, THE System SHALL generate a cryptographically secure 12-character alphanumeric code
2. WHEN generating a share code, THE System SHALL ensure the code is unique across all active share codes
3. WHEN a share code is created, THE System SHALL set the expiration time to 12:00:00 AM EST on the next day
4. WHEN a user provides a valid share code with a query, THE RAG_Service SHALL grant access to the associated document
5. WHEN a share code has expired, THE System SHALL reject it and deny access to the document
6. WHEN a user requests to revoke a share code, THE System SHALL immediately invalidate the code

### Requirement 9: Daily Share Code Refresh

**User Story:** As a user, I want share codes to automatically refresh daily, so that shared access remains secure without requiring manual updates.

#### Acceptance Criteria

1. WHEN the system time reaches 12:00:00 AM EST, THE System SHALL trigger the share code refresh process
2. WHEN refreshing share codes, THE System SHALL regenerate all active share codes with new random values
3. WHEN a share code is refreshed, THE System SHALL update the expiration time to the next 12:00:00 AM EST
4. WHEN refresh completes, THE System SHALL reset usage counters for all refreshed codes
5. WHEN refresh completes, THE System SHALL delete all expired share codes from the database
6. WHEN refresh completes, THE System SHALL log the refresh event with the count of refreshed codes

### Requirement 10: Comprehensive Audit Logging

**User Story:** As a system administrator, I want all user actions to be logged, so that I can monitor system usage and investigate security incidents.

#### Acceptance Criteria

1. WHEN a user logs in successfully, THE System SHALL create an audit log entry with the user ID and timestamp
2. WHEN a user uploads a document, THE System SHALL log the action with the document ID and file metadata
3. WHEN a user submits a query, THE System SHALL log the query text, response, and accessed document IDs
4. WHEN a user generates a share code, THE System SHALL log the code creation with document ID and expiration time
5. WHEN a share code is used, THE System SHALL log the usage with the user ID who used it and the timestamp
6. WHEN a user deletes a document, THE System SHALL log the deletion with the document ID
7. WHEN an authentication attempt fails, THE System SHALL log the failure with the attempted username
8. THE System SHALL ensure all audit log entries are immutable and cannot be deleted by regular users

### Requirement 11: Privacy Guarantee - No Internet Access

**User Story:** As a privacy-conscious user, I want absolute certainty that my documents never leave my local network, so that my sensitive information remains completely private.

#### Acceptance Criteria

1. WHEN processing documents, THE System SHALL use only local Ollama models without external API calls
2. WHEN generating embeddings, THE System SHALL communicate only with the local Ollama service
3. WHEN analyzing images, THE System SHALL use only local vision models
4. THE System SHALL not make any network connections outside the local network
5. WHEN the system detects an attempted external network connection, THE System SHALL block it and log a security alert

### Requirement 12: Document Deletion and Data Cleanup

**User Story:** As a user, I want to permanently delete documents I no longer need, so that I can manage my storage and remove sensitive information.

#### Acceptance Criteria

1. WHEN a user requests to delete their document, THE System SHALL verify the user owns the document
2. WHEN deleting a document, THE System SHALL remove the document record from the database
3. WHEN deleting a document, THE System SHALL remove all associated chunks from the Vector_Database
4. WHEN deleting a document, THE System SHALL remove all associated images and analysis data
5. WHEN deleting a document, THE System SHALL invalidate all active share codes for that document
6. WHEN a Superuser deletes a user, THE System SHALL remove all documents and data owned by that user
7. WHEN deletion completes, THE System SHALL log the deletion in the Audit_Log

### Requirement 13: Error Handling and Recovery

**User Story:** As a user, I want the system to handle errors gracefully, so that temporary issues don't result in data loss or system instability.

#### Acceptance Criteria

1. WHEN document processing fails, THE System SHALL set the document status to FAILED and store the error message
2. WHEN the Ollama service is unavailable, THE System SHALL return a service unavailable error and queue the request for retry
3. WHEN a database connection fails, THE System SHALL rollback any partial transactions
4. WHEN image analysis times out, THE System SHALL continue processing the document without the image analysis
5. WHEN an invalid share code is provided, THE System SHALL proceed with the query using only the user's own documents
6. WHEN an unauthorized access attempt occurs, THE System SHALL deny access and log the attempt without revealing document existence

### Requirement 14: File Size and Format Validation

**User Story:** As a user, I want the system to validate my uploads, so that I receive clear feedback about unsupported files before processing begins.

#### Acceptance Criteria

1. WHEN a user uploads a file, THE System SHALL validate the file size does not exceed 100MB
2. WHEN a user uploads a file, THE System SHALL validate the file type is supported (PDF, DOCX, XLSX, TXT, or image)
3. WHEN a user uploads an image, THE System SHALL validate the image size does not exceed 10MB
4. WHEN a user uploads a file with an invalid format, THE System SHALL reject the upload and return a descriptive error
5. WHEN a user uploads a file exceeding size limits, THE System SHALL reject the upload and return a size limit error
6. THE System SHALL validate image formats are supported (PNG, JPG, JPEG, GIF, BMP)

### Requirement 15: Session Security and Expiration

**User Story:** As a security-conscious user, I want my sessions to expire automatically, so that my account remains secure if I forget to log out.

#### Acceptance Criteria

1. WHEN a session is created, THE System SHALL set an expiration time of 24 hours from creation
2. WHEN validating a session token, THE System SHALL check if the current time exceeds the expiration time
3. WHEN a session has expired, THE System SHALL reject the token and require re-authentication
4. WHEN a user performs an action, THE System SHALL validate the session before processing the request
5. THE System SHALL generate session tokens using cryptographically secure random generation with 256-bit entropy

### Requirement 16: Query Performance and Result Ranking

**User Story:** As a user, I want query results to be fast and relevant, so that I can efficiently find the information I need.

#### Acceptance Criteria

1. WHEN performing similarity search, THE RAG_Service SHALL limit results to a maximum of 100 candidate chunks
2. WHEN ranking results, THE RAG_Service SHALL order chunks by similarity score in descending order
3. WHEN building context, THE RAG_Service SHALL use only the top-ranked chunks up to a configurable limit
4. WHEN generating embeddings, THE System SHALL complete the operation in less than 1 second per chunk
5. WHEN performing vector similarity search, THE System SHALL complete the operation in less than 1 second

### Requirement 17: Document Metadata and Tracking

**User Story:** As a user, I want to see metadata about my documents, so that I can understand what has been processed and when.

#### Acceptance Criteria

1. WHEN a document is uploaded, THE System SHALL record the upload date and time
2. WHEN a document is uploaded, THE System SHALL record the original filename
3. WHEN a document is processed, THE System SHALL record the file size in bytes
4. WHEN a document is processed, THE System SHALL record the number of chunks created
5. WHEN a document is processed, THE System SHALL record the number of images extracted
6. WHEN a user requests document information, THE System SHALL return all metadata including processing status

### Requirement 18: Chunk Context Preservation

**User Story:** As a user, I want document chunks to maintain context, so that query results include surrounding information for better understanding.

#### Acceptance Criteria

1. WHEN creating chunks, THE System SHALL link each chunk to the previous chunk via previousChunkId
2. WHEN creating chunks, THE System SHALL link each chunk to the next chunk via nextChunkId
3. WHEN storing chunks, THE System SHALL record the page number if available
4. WHEN storing chunks, THE System SHALL record the position of the chunk within the document
5. WHEN a chunk references images, THE System SHALL store the image IDs in the chunk metadata

### Requirement 19: User Account Management

**User Story:** As a superuser, I want to manage user accounts, so that I can add new users and remove accounts when needed.

#### Acceptance Criteria

1. WHEN a Superuser creates a new user, THE System SHALL validate the username is unique
2. WHEN creating a user, THE System SHALL validate the username is 3-50 characters and alphanumeric with underscores
3. WHEN creating a user, THE System SHALL hash the password using bcrypt before storage
4. WHEN creating a user, THE System SHALL assign a role of either Regular_User or Superuser
5. WHEN a user is created, THE System SHALL generate a unique UUID as the user ID
6. WHEN a Superuser requests all users, THE System SHALL return user information including document counts and last login times

### Requirement 20: System Statistics and Monitoring

**User Story:** As a superuser, I want to view system statistics, so that I can monitor usage and plan for capacity needs.

#### Acceptance Criteria

1. WHEN a Superuser requests system statistics, THE System SHALL return the total number of users
2. WHEN a Superuser requests system statistics, THE System SHALL return the total number of documents
3. WHEN a Superuser requests system statistics, THE System SHALL return the total number of queries processed
4. WHEN a Superuser requests system statistics, THE System SHALL return the total storage used in bytes
5. WHEN a Superuser requests system statistics, THE System SHALL return the number of active share codes
6. THE System SHALL calculate statistics in real-time from the current database state
