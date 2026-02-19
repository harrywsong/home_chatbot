# Design Document: Privacy-Focused RAG Chatbot System

## Overview

The Privacy-Focused RAG Chatbot is a local-first, multi-modal document processing system designed for home use with strict privacy guarantees. The system runs entirely on local infrastructure using Ollama models, ensuring no internet access for sensitive data. It supports multi-modal document processing (PDFs, Word, Excel, text, images) with advanced image analysis capabilities for receipts, certificates, and embedded images. The architecture implements per-user isolation with optional cross-user sharing via time-limited share codes, and includes a superuser role for system administration and monitoring.

The system combines vector-based retrieval (RAG) with multi-modal AI processing to enable natural language queries over personal document collections. All processing occurs locally, with user data strictly partitioned and access controlled through a role-based permission system. Share codes provide temporary, secure access to specific documents across user boundaries while maintaining audit trails for compliance and security monitoring.

## Architecture

```mermaid
graph TD
    A[Web UI] --> B[API Gateway]
    B --> C[Authentication Service]
    B --> D[Document Processing Service]
    B --> E[RAG Query Service]
    B --> F[Share Code Service]
    B --> G[Admin Service]
    
    C --> H[(User Database)]
    D --> I[Document Parser]
    D --> J[Image Analyzer]
    D --> K[Vector Embedder]
    
    I --> L[(Document Store)]
    J --> L
    K --> M[(Vector Database)]
    
    E --> M
    E --> N[Ollama Local LLM]
    J --> N
    
    F --> O[(Share Code Store)]
    F --> P[Daily Refresh Scheduler]
    
    G --> H
    G --> L
    G --> Q[(Audit Log)]

```

### Architecture Layers

1. **Presentation Layer**: Web-based UI for document upload, chat interface, and administration
2. **API Layer**: RESTful API gateway with authentication and authorization
3. **Business Logic Layer**: Core services for document processing, RAG queries, sharing, and administration
4. **Data Layer**: Isolated storage for users, documents, vectors, share codes, and audit logs
5. **AI Layer**: Local Ollama model for embeddings, text generation, and image analysis

## Main Workflow Sequences

### Document Upload and Processing Flow

```mermaid
sequenceDiagram
    participant U as User
    participant API as API Gateway
    participant Auth as Auth Service
    participant DocProc as Document Processor
    participant Parser as Document Parser
    participant ImgAnalyzer as Image Analyzer
    participant Embedder as Vector Embedder
    participant Ollama as Ollama LLM
    participant DocStore as Document Store
    participant VectorDB as Vector Database
    
    U->>API: Upload document (PDF/Word/Excel/Image)
    API->>Auth: Validate user session
    Auth-->>API: User ID + permissions
    API->>DocProc: Process document (userID, file)
    
    DocProc->>Parser: Extract text and images
    Parser-->>DocProc: Text chunks + image references
    
    DocProc->>ImgAnalyzer: Analyze images
    ImgAnalyzer->>Ollama: Vision model analysis
    Ollama-->>ImgAnalyzer: Image descriptions
    ImgAnalyzer-->>DocProc: Image metadata
    
    DocProc->>Embedder: Generate embeddings
    Embedder->>Ollama: Embedding model
    Ollama-->>Embedder: Vector embeddings
    Embedder-->>DocProc: Vectors
    
    DocProc->>DocStore: Store document (userID, metadata)
    DocProc->>VectorDB: Store vectors (userID, chunks)
    
    DocProc-->>API: Processing complete
    API-->>U: Success response
```

### RAG Query Flow

```mermaid
sequenceDiagram
    participant U as User
    participant API as API Gateway
    participant Auth as Auth Service
    participant RAG as RAG Query Service
    participant VectorDB as Vector Database
    participant Ollama as Ollama LLM
    participant Audit as Audit Log
    
    U->>API: Submit query
    API->>Auth: Validate user + check permissions
    Auth-->>API: User ID + accessible document IDs
    
    API->>RAG: Query (userID, question, shareCode?)
    RAG->>VectorDB: Similarity search (userID, embeddings)
    VectorDB-->>RAG: Relevant chunks (filtered by access)
    
    RAG->>Ollama: Generate response (context + query)
    Ollama-->>RAG: Answer
    
    RAG->>Audit: Log query and response
    RAG-->>API: Response
    API-->>U: Display answer
```


### Share Code Generation and Access Flow

```mermaid
sequenceDiagram
    participant U1 as User 1
    participant U2 as User 2
    participant API as API Gateway
    participant Share as Share Code Service
    participant Scheduler as Daily Scheduler
    participant Store as Share Code Store
    participant RAG as RAG Service
    
    U1->>API: Request share code for document
    API->>Share: Generate code (userID, documentID)
    Share->>Store: Create share code (expires 12am EST)
    Share-->>API: Share code
    API-->>U1: Display code
    
    Note over Scheduler: Daily at 12am EST
    Scheduler->>Store: Refresh all share codes
    Store-->>Scheduler: Codes regenerated
    
    U2->>API: Query with share code
    API->>Share: Validate share code
    Share->>Store: Check code validity
    Store-->>Share: Document access granted
    Share-->>API: Authorized document IDs
    API->>RAG: Query with expanded access
    RAG-->>API: Response
    API-->>U2: Answer
```

## Components and Interfaces

### Component 1: Authentication Service

**Purpose**: Manages user authentication, session management, and role-based access control

**Interface**:
```typescript
interface AuthenticationService {
  authenticate(username: string, password: string): AuthResult
  validateSession(sessionToken: string): SessionInfo
  checkPermissions(userId: string, resourceId: string, shareCode?: string): AccessResult
  createUser(username: string, password: string, role: UserRole): User
  revokeSession(sessionToken: string): boolean
}

interface AuthResult {
  success: boolean
  sessionToken?: string
  userId?: string
  role?: UserRole
  error?: string
}

interface SessionInfo {
  userId: string
  username: string
  role: UserRole
  expiresAt: Date
}

interface AccessResult {
  allowed: boolean
  accessibleDocuments: string[]
  reason?: string
}

enum UserRole {
  REGULAR_USER = "regular_user",
  SUPERUSER = "superuser"
}
```

**Responsibilities**:
- Authenticate users with secure password hashing
- Maintain active session tokens with expiration
- Enforce per-user isolation for regular users
- Grant superuser full system access
- Validate share codes for cross-user access
- Audit all authentication attempts


### Component 2: Document Processing Service

**Purpose**: Handles multi-modal document ingestion, parsing, and preparation for RAG

**Interface**:
```typescript
interface DocumentProcessingService {
  processDocument(userId: string, file: File): ProcessingResult
  extractText(file: File, fileType: FileType): TextExtractionResult
  extractImages(file: File, fileType: FileType): ImageExtractionResult
  analyzeImage(image: Buffer, context: string): ImageAnalysisResult
  deleteDocument(userId: string, documentId: string): boolean
}

interface ProcessingResult {
  documentId: string
  status: ProcessingStatus
  chunks: TextChunk[]
  images: ImageMetadata[]
  error?: string
}

interface TextChunk {
  chunkId: string
  content: string
  pageNumber?: number
  metadata: Record<string, any>
}

interface ImageMetadata {
  imageId: string
  description: string
  ocrText?: string
  type: ImageType
  location: string
}

enum FileType {
  PDF = "pdf",
  DOCX = "docx",
  XLSX = "xlsx",
  TXT = "txt",
  IMAGE = "image"
}

enum ImageType {
  RECEIPT = "receipt",
  CERTIFICATE = "certificate",
  EMBEDDED = "embedded",
  STANDALONE = "standalone"
}

enum ProcessingStatus {
  PENDING = "pending",
  PROCESSING = "processing",
  COMPLETED = "completed",
  FAILED = "failed"
}
```

**Responsibilities**:
- Accept multi-format document uploads
- Parse PDFs, Word docs, Excel sheets, and text files
- Extract embedded images from documents
- Coordinate with Image Analyzer for vision processing
- Generate text chunks optimized for RAG retrieval
- Store processed documents with user isolation
- Handle processing errors gracefully


### Component 3: RAG Query Service

**Purpose**: Executes retrieval-augmented generation queries with privacy-aware filtering

**Interface**:
```typescript
interface RAGQueryService {
  query(userId: string, question: string, shareCode?: string): QueryResult
  generateEmbedding(text: string): number[]
  retrieveRelevantChunks(userId: string, embedding: number[], accessibleDocs: string[]): Chunk[]
  generateResponse(question: string, context: Chunk[]): string
  rankResults(chunks: Chunk[], query: string): Chunk[]
}

interface QueryResult {
  answer: string
  sources: SourceReference[]
  confidence: number
  processingTime: number
}

interface Chunk {
  chunkId: string
  documentId: string
  content: string
  similarity: number
  metadata: ChunkMetadata
}

interface ChunkMetadata {
  pageNumber?: number
  documentName: string
  uploadDate: Date
  imageReferences?: string[]
}

interface SourceReference {
  documentId: string
  documentName: string
  pageNumber?: number
  excerpt: string
}
```

**Responsibilities**:
- Convert user queries to vector embeddings
- Retrieve relevant chunks from vector database
- Filter results based on user permissions and share codes
- Construct context for LLM generation
- Generate natural language responses via Ollama
- Rank and prioritize results by relevance
- Cite sources for transparency


### Component 4: Share Code Service

**Purpose**: Manages time-limited share codes for cross-user document access

**Interface**:
```typescript
interface ShareCodeService {
  generateShareCode(userId: string, documentId: string): ShareCodeResult
  validateShareCode(code: string): ValidationResult
  revokeShareCode(userId: string, code: string): boolean
  refreshAllCodes(): RefreshResult
  getActiveShareCodes(userId: string): ShareCode[]
}

interface ShareCodeResult {
  code: string
  documentId: string
  expiresAt: Date
  createdBy: string
}

interface ValidationResult {
  valid: boolean
  documentId?: string
  ownerId?: string
  expiresAt?: Date
}

interface ShareCode {
  code: string
  documentId: string
  documentName: string
  createdAt: Date
  expiresAt: Date
}

interface RefreshResult {
  refreshedCount: number
  timestamp: Date
}
```

**Responsibilities**:
- Generate cryptographically secure share codes
- Associate codes with specific documents and owners
- Validate codes during query requests
- Automatically refresh all codes daily at 12am EST
- Allow users to revoke their own share codes
- Maintain audit trail of code usage
- Clean up expired codes


### Component 5: Image Analyzer

**Purpose**: Processes images using Ollama vision models for OCR and content understanding

**Interface**:
```typescript
interface ImageAnalyzer {
  analyzeImage(image: Buffer, imageType: ImageType): ImageAnalysisResult
  extractTextFromImage(image: Buffer): OCRResult
  classifyImage(image: Buffer): ImageClassification
  detectReceiptData(image: Buffer): ReceiptData
  detectCertificateData(image: Buffer): CertificateData
}

interface ImageAnalysisResult {
  description: string
  ocrText?: string
  structuredData?: ReceiptData | CertificateData
  confidence: number
  processingTime: number
}

interface OCRResult {
  text: string
  confidence: number
  language: string
}

interface ImageClassification {
  type: ImageType
  confidence: number
  suggestedTags: string[]
}

interface ReceiptData {
  merchant?: string
  date?: Date
  total?: number
  currency?: string
  items?: LineItem[]
}

interface CertificateData {
  type: string
  issuedTo?: string
  issuedBy?: string
  issueDate?: Date
  expiryDate?: Date
  certificateNumber?: string
}

interface LineItem {
  description: string
  quantity?: number
  price?: number
}
```

**Responsibilities**:
- Analyze images using Ollama vision models
- Extract text via OCR for searchability
- Detect and classify image types (receipt, certificate, etc.)
- Extract structured data from receipts and certificates
- Generate natural language descriptions
- Handle various image formats and qualities


### Component 6: Admin Service

**Purpose**: Provides superuser capabilities for system monitoring and management

**Interface**:
```typescript
interface AdminService {
  getAllUsers(): User[]
  getAllDocuments(): DocumentSummary[]
  getAuditLogs(filters: AuditFilter): AuditEntry[]
  deleteUserData(userId: string): DeletionResult
  getSystemStats(): SystemStats
  viewUserActivity(userId: string): UserActivity
}

interface User {
  userId: string
  username: string
  role: UserRole
  createdAt: Date
  lastLogin: Date
  documentCount: number
}

interface DocumentSummary {
  documentId: string
  ownerId: string
  ownerUsername: string
  fileName: string
  fileType: FileType
  uploadDate: Date
  size: number
  chunkCount: number
}

interface AuditEntry {
  entryId: string
  timestamp: Date
  userId: string
  action: AuditAction
  resourceId?: string
  details: Record<string, any>
}

interface AuditFilter {
  userId?: string
  action?: AuditAction
  startDate?: Date
  endDate?: Date
  limit?: number
}

enum AuditAction {
  LOGIN = "login",
  LOGOUT = "logout",
  UPLOAD = "upload",
  QUERY = "query",
  DELETE = "delete",
  SHARE_CODE_GENERATED = "share_code_generated",
  SHARE_CODE_USED = "share_code_used"
}

interface SystemStats {
  totalUsers: number
  totalDocuments: number
  totalQueries: number
  storageUsed: number
  activeShareCodes: number
}

interface UserActivity {
  userId: string
  username: string
  recentQueries: QueryLog[]
  recentUploads: DocumentSummary[]
  activeShareCodes: ShareCode[]
}

interface QueryLog {
  timestamp: Date
  question: string
  answer: string
  documentsAccessed: string[]
}
```

**Responsibilities**:
- Provide full system visibility to superusers
- Access all user data and documents
- View comprehensive audit logs
- Monitor system health and usage
- Delete user data when required
- Track all queries and responses
- Generate system statistics


## Data Models

### User Model

```typescript
interface User {
  userId: string              // UUID
  username: string            // Unique username
  passwordHash: string        // Bcrypt hashed password
  role: UserRole             // regular_user or superuser
  createdAt: Date
  lastLogin: Date
  settings: UserSettings
}

interface UserSettings {
  defaultModel: string        // Ollama model preference
  chunkSize: number          // Preferred chunk size for documents
  maxResults: number         // Max results per query
}
```

**Validation Rules**:
- username: 3-50 characters, alphanumeric + underscore
- passwordHash: Must be bcrypt with cost factor >= 12
- role: Must be valid UserRole enum value
- userId: Must be valid UUID v4

### Document Model

```typescript
interface Document {
  documentId: string          // UUID
  ownerId: string            // User ID who uploaded
  fileName: string           // Original filename
  fileType: FileType         // pdf, docx, xlsx, txt, image
  uploadDate: Date
  size: number               // File size in bytes
  status: ProcessingStatus
  metadata: DocumentMetadata
  chunks: string[]           // Array of chunk IDs
  images: string[]           // Array of image IDs
}

interface DocumentMetadata {
  title?: string
  author?: string
  pageCount?: number
  language?: string
  tags: string[]
  customFields: Record<string, any>
}
```

**Validation Rules**:
- documentId, ownerId: Must be valid UUID v4
- fileName: Max 255 characters, no path traversal characters
- size: Must be positive integer, max 100MB
- fileType: Must be supported FileType
- chunks, images: Must reference existing chunk/image IDs

### Vector Chunk Model

```typescript
interface VectorChunk {
  chunkId: string            // UUID
  documentId: string         // Parent document
  ownerId: string           // Document owner (for filtering)
  content: string           // Text content
  embedding: number[]       // Vector embedding (dimension based on model)
  metadata: ChunkMetadata
}

interface ChunkMetadata {
  pageNumber?: number
  position: number          // Chunk position in document
  previousChunkId?: string  // For context continuity
  nextChunkId?: string
  imageReferences: string[] // Images in this chunk
}
```

**Validation Rules**:
- chunkId, documentId, ownerId: Must be valid UUID v4
- content: Max 2000 characters per chunk
- embedding: Must match model dimension (e.g., 768 for many models)
- position: Must be non-negative integer


### Image Model

```typescript
interface Image {
  imageId: string            // UUID
  documentId: string         // Parent document
  ownerId: string           // Document owner
  imageData: Buffer         // Raw image data
  format: string            // png, jpg, etc.
  analysis: ImageAnalysisResult
  ocrText?: string
  structuredData?: ReceiptData | CertificateData
}
```

**Validation Rules**:
- imageId, documentId, ownerId: Must be valid UUID v4
- format: Must be supported image format (png, jpg, jpeg, gif, bmp)
- imageData: Max 10MB per image
- analysis.confidence: Must be between 0 and 1

### Share Code Model

```typescript
interface ShareCodeEntry {
  code: string               // 12-character alphanumeric code
  documentId: string         // Document being shared
  ownerId: string           // User who created the share
  createdAt: Date
  expiresAt: Date           // 12am EST next day
  usageCount: number        // Track how many times used
  lastUsedBy?: string       // Last user who used it
  lastUsedAt?: Date
}
```

**Validation Rules**:
- code: Exactly 12 characters, alphanumeric, cryptographically random
- documentId, ownerId: Must be valid UUID v4
- expiresAt: Must be 12am EST on day after creation
- usageCount: Must be non-negative integer
- Document must exist and belong to ownerId

### Audit Log Model

```typescript
interface AuditLog {
  entryId: string            // UUID
  timestamp: Date
  userId: string
  action: AuditAction
  resourceId?: string        // Document/user/etc ID
  ipAddress?: string         // For local network tracking
  success: boolean
  details: AuditDetails
}

interface AuditDetails {
  query?: string
  response?: string
  documentIds?: string[]
  shareCodeUsed?: string
  errorMessage?: string
  metadata: Record<string, any>
}
```

**Validation Rules**:
- entryId, userId: Must be valid UUID v4
- timestamp: Must be valid ISO 8601 date
- action: Must be valid AuditAction enum
- success: Must be boolean
- All sensitive data must be retained for audit purposes


## Algorithmic Pseudocode

### Main Document Processing Algorithm

```pascal
ALGORITHM processDocument(userId, file)
INPUT: userId (UUID), file (File object)
OUTPUT: ProcessingResult
PRECONDITION: userId exists in database AND file is valid
POSTCONDITION: Document stored with user isolation AND vectors generated

BEGIN
  ASSERT userExists(userId) = true
  ASSERT file.size > 0 AND file.size <= MAX_FILE_SIZE
  
  // Step 1: Create document record
  documentId ← generateUUID()
  document ← {
    documentId: documentId,
    ownerId: userId,
    fileName: file.name,
    fileType: detectFileType(file),
    uploadDate: now(),
    status: PROCESSING
  }
  database.documents.insert(document)
  
  // Step 2: Extract content based on file type
  IF document.fileType = PDF THEN
    content ← extractPDFContent(file)
  ELSE IF document.fileType = DOCX THEN
    content ← extractWordContent(file)
  ELSE IF document.fileType = XLSX THEN
    content ← extractExcelContent(file)
  ELSE IF document.fileType = IMAGE THEN
    content ← {text: "", images: [file]}
  ELSE
    content ← extractTextContent(file)
  END IF
  
  // Step 3: Process images with loop invariant
  imageMetadata ← []
  FOR each image IN content.images DO
    ASSERT allProcessedImagesValid(imageMetadata)
    
    analysis ← analyzeImageWithOllama(image)
    imageId ← generateUUID()
    
    imageRecord ← {
      imageId: imageId,
      documentId: documentId,
      ownerId: userId,
      imageData: image.data,
      analysis: analysis,
      ocrText: analysis.ocrText
    }
    
    database.images.insert(imageRecord)
    imageMetadata.add(imageRecord)
  END FOR
  
  // Step 4: Chunk text content
  chunks ← chunkText(content.text, CHUNK_SIZE, CHUNK_OVERLAP)
  
  // Step 5: Generate embeddings and store vectors
  vectorChunks ← []
  FOR i ← 0 TO chunks.length - 1 DO
    ASSERT allPreviousChunksEmbedded(vectorChunks, i)
    
    chunkId ← generateUUID()
    embedding ← generateEmbeddingWithOllama(chunks[i].content)
    
    vectorChunk ← {
      chunkId: chunkId,
      documentId: documentId,
      ownerId: userId,
      content: chunks[i].content,
      embedding: embedding,
      metadata: {
        pageNumber: chunks[i].pageNumber,
        position: i,
        previousChunkId: IF i > 0 THEN vectorChunks[i-1].chunkId ELSE null,
        nextChunkId: null
      }
    }
    
    // Update previous chunk's nextChunkId
    IF i > 0 THEN
      vectorChunks[i-1].metadata.nextChunkId ← chunkId
      database.vectors.update(vectorChunks[i-1])
    END IF
    
    database.vectors.insert(vectorChunk)
    vectorChunks.add(vectorChunk)
  END FOR
  
  // Step 6: Update document status
  document.status ← COMPLETED
  document.chunks ← vectorChunks.map(v => v.chunkId)
  document.images ← imageMetadata.map(i => i.imageId)
  database.documents.update(document)
  
  // Step 7: Create audit log
  auditLog({
    userId: userId,
    action: UPLOAD,
    resourceId: documentId,
    success: true
  })
  
  ASSERT document.status = COMPLETED
  ASSERT vectorChunks.length > 0
  
  RETURN {
    documentId: documentId,
    status: COMPLETED,
    chunks: vectorChunks,
    images: imageMetadata
  }
END
```

**Preconditions**:
- userId must exist in user database
- file must be non-null and within size limits
- Ollama service must be running and accessible

**Postconditions**:
- Document record created with COMPLETED status
- All text chunks embedded and stored in vector database
- All images analyzed and stored with metadata
- Document ownership linked to userId
- Audit log entry created

**Loop Invariants**:
- Image processing loop: All previously processed images have valid analysis results
- Chunking loop: All previous chunks have embeddings and are stored in database
- Chunk linking: previousChunkId and nextChunkId maintain bidirectional chain


### RAG Query Algorithm with Privacy Filtering

```pascal
ALGORITHM executeRAGQuery(userId, question, shareCode)
INPUT: userId (UUID), question (string), shareCode (optional string)
OUTPUT: QueryResult
PRECONDITION: userId exists AND question is non-empty
POSTCONDITION: Response generated from accessible documents only

BEGIN
  ASSERT userExists(userId) = true
  ASSERT question.length > 0
  
  // Step 1: Determine accessible documents
  accessibleDocs ← [userId]  // User's own documents
  
  IF shareCode IS NOT NULL THEN
    validation ← validateShareCode(shareCode)
    IF validation.valid = true THEN
      accessibleDocs.add(validation.documentId)
      auditLog({
        userId: userId,
        action: SHARE_CODE_USED,
        resourceId: validation.documentId,
        details: {shareCode: shareCode}
      })
    END IF
  END IF
  
  // Step 2: Check if user is superuser
  user ← database.users.findById(userId)
  IF user.role = SUPERUSER THEN
    accessibleDocs ← database.documents.getAllIds()
  END IF
  
  // Step 3: Generate query embedding
  queryEmbedding ← generateEmbeddingWithOllama(question)
  
  // Step 4: Retrieve relevant chunks with privacy filter
  allChunks ← database.vectors.similaritySearch(
    embedding: queryEmbedding,
    limit: MAX_RESULTS * 2  // Get extra for filtering
  )
  
  // Step 5: Filter chunks by access permissions
  relevantChunks ← []
  FOR each chunk IN allChunks DO
    IF chunk.ownerId IN accessibleDocs OR 
       chunk.documentId IN accessibleDocs THEN
      relevantChunks.add(chunk)
    END IF
    
    IF relevantChunks.length >= MAX_RESULTS THEN
      BREAK
    END IF
  END FOR
  
  ASSERT relevantChunks.length <= MAX_RESULTS
  
  // Step 6: Rank and reorder chunks
  rankedChunks ← rankByRelevance(relevantChunks, question)
  
  // Step 7: Build context with image descriptions
  context ← ""
  sources ← []
  
  FOR each chunk IN rankedChunks DO
    context ← context + "\n\n" + chunk.content
    
    // Add image descriptions if present
    IF chunk.metadata.imageReferences.length > 0 THEN
      FOR each imageId IN chunk.metadata.imageReferences DO
        image ← database.images.findById(imageId)
        context ← context + "\n[Image: " + image.analysis.description + "]"
        IF image.ocrText IS NOT NULL THEN
          context ← context + "\n[OCR Text: " + image.ocrText + "]"
        END IF
      END FOR
    END IF
    
    // Track sources
    doc ← database.documents.findById(chunk.documentId)
    sources.add({
      documentId: chunk.documentId,
      documentName: doc.fileName,
      pageNumber: chunk.metadata.pageNumber,
      excerpt: chunk.content.substring(0, 200)
    })
  END FOR
  
  // Step 8: Generate response with Ollama
  prompt ← buildPrompt(question, context)
  startTime ← now()
  answer ← ollamaGenerate(prompt)
  processingTime ← now() - startTime
  
  // Step 9: Calculate confidence score
  confidence ← calculateConfidence(rankedChunks, answer)
  
  // Step 10: Audit the query
  auditLog({
    userId: userId,
    action: QUERY,
    success: true,
    details: {
      query: question,
      response: answer,
      documentIds: sources.map(s => s.documentId),
      shareCodeUsed: shareCode
    }
  })
  
  ASSERT answer.length > 0
  ASSERT sources.length > 0
  
  RETURN {
    answer: answer,
    sources: sources,
    confidence: confidence,
    processingTime: processingTime
  }
END
```

**Preconditions**:
- userId must exist in database
- question must be non-empty string
- If shareCode provided, it must be valid format
- Ollama service must be running

**Postconditions**:
- Answer generated only from documents user has access to
- All accessed documents logged in audit trail
- Sources cited for transparency
- Confidence score between 0 and 1

**Loop Invariants**:
- Chunk filtering loop: All added chunks belong to accessible documents
- Context building loop: All image references are valid and accessible
- Source tracking: Each source corresponds to an accessible document


### Share Code Generation and Validation Algorithm

```pascal
ALGORITHM generateShareCode(userId, documentId)
INPUT: userId (UUID), documentId (UUID)
OUTPUT: ShareCodeResult
PRECONDITION: userId owns documentId
POSTCONDITION: Unique share code created with 12am EST expiry

BEGIN
  ASSERT userExists(userId) = true
  ASSERT documentExists(documentId) = true
  
  // Step 1: Verify ownership
  document ← database.documents.findById(documentId)
  IF document.ownerId ≠ userId THEN
    RETURN {error: "Permission denied"}
  END IF
  
  // Step 2: Generate cryptographically secure code
  code ← generateSecureRandomString(12)  // Alphanumeric
  
  // Step 3: Ensure uniqueness
  WHILE database.shareCodes.exists(code) DO
    code ← generateSecureRandomString(12)
  END WHILE
  
  // Step 4: Calculate expiry (12am EST next day)
  currentTime ← now()
  expiryTime ← calculateNextMidnightEST(currentTime)
  
  // Step 5: Create share code entry
  shareCodeEntry ← {
    code: code,
    documentId: documentId,
    ownerId: userId,
    createdAt: currentTime,
    expiresAt: expiryTime,
    usageCount: 0
  }
  
  database.shareCodes.insert(shareCodeEntry)
  
  // Step 6: Audit log
  auditLog({
    userId: userId,
    action: SHARE_CODE_GENERATED,
    resourceId: documentId,
    details: {code: code, expiresAt: expiryTime}
  })
  
  ASSERT code.length = 12
  ASSERT expiryTime > currentTime
  
  RETURN {
    code: code,
    documentId: documentId,
    expiresAt: expiryTime,
    createdBy: userId
  }
END
```

**Preconditions**:
- userId must exist and own documentId
- Document must exist in database
- System clock must be accurate for EST calculation

**Postconditions**:
- Unique 12-character alphanumeric code generated
- Code expires at 12am EST on next day
- Code stored in database with ownership tracking
- Audit log entry created

**Loop Invariants**:
- Uniqueness check loop: All previously checked codes were duplicates
- Loop terminates when unique code found (probability of collision extremely low)

### Daily Share Code Refresh Algorithm

```pascal
ALGORITHM refreshAllShareCodes()
INPUT: None (scheduled task)
OUTPUT: RefreshResult
PRECONDITION: Current time is 12am EST
POSTCONDITION: All active share codes regenerated with new expiry

BEGIN
  currentTime ← now()
  ASSERT currentTime.hour = 0 AND currentTime.minute = 0
  ASSERT currentTime.timezone = "EST"
  
  // Step 1: Get all active share codes
  activeCodes ← database.shareCodes.findAll(
    WHERE expiresAt > currentTime
  )
  
  refreshedCount ← 0
  nextExpiry ← calculateNextMidnightEST(currentTime)
  
  // Step 2: Regenerate each code
  FOR each oldCode IN activeCodes DO
    ASSERT oldCode.expiresAt > currentTime
    
    // Generate new unique code
    newCode ← generateSecureRandomString(12)
    WHILE database.shareCodes.exists(newCode) DO
      newCode ← generateSecureRandomString(12)
    END WHILE
    
    // Update the entry
    updatedEntry ← {
      code: newCode,
      documentId: oldCode.documentId,
      ownerId: oldCode.ownerId,
      createdAt: currentTime,
      expiresAt: nextExpiry,
      usageCount: 0,
      lastUsedBy: null,
      lastUsedAt: null
    }
    
    database.shareCodes.update(
      WHERE code = oldCode.code,
      SET updatedEntry
    )
    
    refreshedCount ← refreshedCount + 1
  END FOR
  
  // Step 3: Clean up expired codes
  database.shareCodes.deleteMany(
    WHERE expiresAt <= currentTime
  )
  
  // Step 4: Audit log
  auditLog({
    userId: "SYSTEM",
    action: "SHARE_CODE_REFRESH",
    success: true,
    details: {
      refreshedCount: refreshedCount,
      timestamp: currentTime
    }
  })
  
  ASSERT refreshedCount = activeCodes.length
  
  RETURN {
    refreshedCount: refreshedCount,
    timestamp: currentTime
  }
END
```

**Preconditions**:
- Scheduler triggers at exactly 12am EST
- Database is accessible and consistent
- System has sufficient entropy for random generation

**Postconditions**:
- All active codes regenerated with new values
- All codes expire at next 12am EST
- Expired codes removed from database
- Usage counters reset to 0

**Loop Invariants**:
- All processed codes have been regenerated with unique values
- All new codes have expiry set to next midnight EST
- refreshedCount accurately tracks number of codes processed


### Image Analysis with Ollama Vision Algorithm

```pascal
ALGORITHM analyzeImageWithOllama(image, imageType)
INPUT: image (Buffer), imageType (ImageType enum)
OUTPUT: ImageAnalysisResult
PRECONDITION: image is valid AND Ollama vision model available
POSTCONDITION: Image analyzed with description and optional structured data

BEGIN
  ASSERT image.size > 0 AND image.size <= MAX_IMAGE_SIZE
  ASSERT ollamaServiceAvailable() = true
  
  startTime ← now()
  
  // Step 1: Prepare image for vision model
  imageBase64 ← encodeBase64(image)
  
  // Step 2: Build prompt based on image type
  IF imageType = RECEIPT THEN
    prompt ← "Analyze this receipt image. Extract: merchant name, date, total amount, currency, and line items with descriptions and prices. Also provide a natural language description."
  ELSE IF imageType = CERTIFICATE THEN
    prompt ← "Analyze this certificate image. Extract: certificate type, issued to, issued by, issue date, expiry date, and certificate number. Also provide a natural language description."
  ELSE IF imageType = EMBEDDED OR imageType = STANDALONE THEN
    prompt ← "Describe this image in detail. If there is any text visible, extract it using OCR."
  END IF
  
  // Step 3: Call Ollama vision model
  visionResponse ← ollamaVisionAPI({
    model: "llava",  // Or configured vision model
    prompt: prompt,
    images: [imageBase64]
  })
  
  // Step 4: Extract OCR text if present
  ocrText ← null
  IF containsText(visionResponse.description) THEN
    ocrText ← extractTextFromVisionResponse(visionResponse)
  END IF
  
  // Step 5: Parse structured data based on type
  structuredData ← null
  
  IF imageType = RECEIPT THEN
    structuredData ← parseReceiptData(visionResponse.description)
  ELSE IF imageType = CERTIFICATE THEN
    structuredData ← parseCertificateData(visionResponse.description)
  END IF
  
  // Step 6: Calculate confidence score
  confidence ← calculateVisionConfidence(visionResponse)
  
  processingTime ← now() - startTime
  
  ASSERT visionResponse.description.length > 0
  ASSERT confidence >= 0 AND confidence <= 1
  
  RETURN {
    description: visionResponse.description,
    ocrText: ocrText,
    structuredData: structuredData,
    confidence: confidence,
    processingTime: processingTime
  }
END
```

**Preconditions**:
- image must be valid buffer with supported format
- image size must be within limits (max 10MB)
- Ollama service must be running with vision model loaded
- imageType must be valid enum value

**Postconditions**:
- Natural language description generated
- OCR text extracted if text present in image
- Structured data extracted for receipts and certificates
- Confidence score between 0 and 1
- Processing time recorded

**Loop Invariants**: N/A (no loops in this algorithm)

## Key Functions with Formal Specifications

### Function 1: checkPermissions()

```typescript
function checkPermissions(
  userId: string, 
  documentId: string, 
  shareCode?: string
): AccessResult
```

**Preconditions**:
- userId must be valid UUID and exist in database
- documentId must be valid UUID
- shareCode, if provided, must be 12-character alphanumeric string

**Postconditions**:
- Returns AccessResult with allowed=true if user has access
- Returns list of accessible document IDs
- If access denied, reason field populated
- No side effects on database state

**Loop Invariants**: N/A

### Function 2: generateEmbedding()

```typescript
function generateEmbedding(text: string): number[]
```

**Preconditions**:
- text must be non-empty string
- text length must be <= MAX_EMBEDDING_LENGTH (typically 8192 tokens)
- Ollama embedding model must be loaded and available

**Postconditions**:
- Returns array of floats representing embedding vector
- Vector dimension matches model specification (e.g., 768 or 1536)
- All values are finite numbers
- Same input text always produces same embedding (deterministic)

**Loop Invariants**: N/A


### Function 3: chunkText()

```typescript
function chunkText(
  text: string, 
  chunkSize: number, 
  overlap: number
): TextChunk[]
```

**Preconditions**:
- text must be non-empty string
- chunkSize must be positive integer (typically 500-2000)
- overlap must be non-negative integer less than chunkSize
- overlap < chunkSize (must have non-overlapping content)

**Postconditions**:
- Returns array of TextChunk objects
- Each chunk.content.length <= chunkSize
- Adjacent chunks overlap by approximately overlap characters
- All chunks together cover entire input text
- Chunks maintain sentence boundaries where possible
- No chunk is empty

**Loop Invariants**:
- For chunking loop: All previous chunks have size <= chunkSize
- Total characters processed <= text.length
- Each chunk overlaps with previous by ~overlap characters

### Function 4: validateShareCode()

```typescript
function validateShareCode(code: string): ValidationResult
```

**Preconditions**:
- code must be non-null string
- code format must be 12 alphanumeric characters

**Postconditions**:
- Returns ValidationResult with valid=true if code exists and not expired
- If valid, includes documentId and ownerId
- If invalid, valid=false with no sensitive data leaked
- Updates usageCount and lastUsedAt if valid
- No exceptions thrown for invalid codes

**Loop Invariants**: N/A

### Function 5: calculateNextMidnightEST()

```typescript
function calculateNextMidnightEST(currentTime: Date): Date
```

**Preconditions**:
- currentTime must be valid Date object
- System must have access to timezone information

**Postconditions**:
- Returns Date object representing next 12:00:00am EST
- If currentTime is before midnight today, returns today at midnight
- If currentTime is at or after midnight, returns tomorrow at midnight
- Returned date is always in future relative to currentTime
- Handles daylight saving time transitions correctly

**Loop Invariants**: N/A

### Function 6: ollamaGenerate()

```typescript
function ollamaGenerate(prompt: string, options?: GenerateOptions): string
```

**Preconditions**:
- prompt must be non-empty string
- Ollama service must be running and accessible
- Model specified in options must be loaded
- prompt length must be within model's context window

**Postconditions**:
- Returns generated text response
- Response is non-empty string
- Response is deterministic if temperature=0 in options
- No internet access occurs during generation
- Generation completes within timeout period

**Loop Invariants**: N/A

## Example Usage

### Example 1: User Uploads and Queries Document

```typescript
// User uploads a PDF receipt
const userId = "user-123-uuid"
const receiptFile = readFile("receipt.pdf")

const uploadResult = await documentProcessingService.processDocument(
  userId, 
  receiptFile
)

console.log(`Document processed: ${uploadResult.documentId}`)
console.log(`Found ${uploadResult.images.length} images`)
console.log(`Created ${uploadResult.chunks.length} text chunks`)

// User queries the document
const query = "What was the total amount on my receipt from Target?"

const queryResult = await ragQueryService.query(userId, query)

console.log(`Answer: ${queryResult.answer}`)
console.log(`Confidence: ${queryResult.confidence}`)
console.log(`Sources: ${queryResult.sources.map(s => s.documentName).join(", ")}`)
```

### Example 2: User Shares Document with Family Member

```typescript
// User 1 generates share code for birth certificate
const user1Id = "user-1-uuid"
const certificateDocId = "doc-456-uuid"

const shareResult = await shareCodeService.generateShareCode(
  user1Id, 
  certificateDocId
)

console.log(`Share code: ${shareResult.code}`)
console.log(`Expires at: ${shareResult.expiresAt}`)

// User 2 queries using share code
const user2Id = "user-2-uuid"
const question = "What is the birth date on this certificate?"

const queryResult = await ragQueryService.query(
  user2Id, 
  question, 
  shareResult.code
)

console.log(`Answer: ${queryResult.answer}`)
// User 2 can now access User 1's document via share code
```

### Example 3: Superuser Monitors System Activity

```typescript
// Superuser views all system activity
const superuserId = "admin-uuid"

const allUsers = await adminService.getAllUsers()
console.log(`Total users: ${allUsers.length}`)

const allDocs = await adminService.getAllDocuments()
console.log(`Total documents: ${allDocs.length}`)

// View specific user's activity
const userActivity = await adminService.viewUserActivity("user-123-uuid")

console.log(`Recent queries:`)
userActivity.recentQueries.forEach(q => {
  console.log(`  ${q.timestamp}: ${q.question}`)
  console.log(`  Answer: ${q.answer}`)
})

// View audit logs
const auditLogs = await adminService.getAuditLogs({
  action: AuditAction.SHARE_CODE_USED,
  startDate: new Date("2024-01-01"),
  limit: 100
})

console.log(`Share code usage events: ${auditLogs.length}`)
```

### Example 4: Multi-Modal Document Processing

```typescript
// Upload Word document with embedded images
const wordFile = readFile("report_with_images.docx")

const result = await documentProcessingService.processDocument(
  userId, 
  wordFile
)

// Check image analysis results
result.images.forEach(img => {
  console.log(`Image ${img.imageId}:`)
  console.log(`  Type: ${img.type}`)
  console.log(`  Description: ${img.description}`)
  if (img.ocrText) {
    console.log(`  OCR Text: ${img.ocrText}`)
  }
})

// Query about image content
const imageQuery = "What does the chart in the document show?"
const answer = await ragQueryService.query(userId, imageQuery)

console.log(`Answer: ${answer.answer}`)
// RAG system uses image descriptions and OCR text in context
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: User Isolation Invariant

For any two regular users, user2 can only access user1's documents if a valid share code exists for that document. Superusers bypass this restriction.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4, 2.5**

### Property 2: Share Code Temporal Validity

For any share code, after its expiration time (12:00:00 AM EST), the validation function returns invalid.

**Validates: Requirements 8.3, 8.5**

### Property 3: Embedding Determinism

For any text string, generating an embedding multiple times produces identical vector representations.

**Validates: Requirement 5.6**

### Property 4: Document Processing Completeness

For any document with status COMPLETED, at least one chunk exists and every chunk has a corresponding vector stored in the database.

**Validates: Requirements 4.6, 5.5**

### Property 5: Audit Trail Completeness

For any successful user action (login, upload, query, delete, share code generation, share code usage), a corresponding audit log entry exists with the user ID, action type, and resource ID.

**Validates: Requirements 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7**

### Property 6: Privacy Guarantee - No Internet Access

For any system operation, no network connections are made to destinations outside the local network.

**Validates: Requirements 11.1, 11.2, 11.3, 11.4**

### Property 7: Superuser Omniscience

For any user with role SUPERUSER and any document in the system, the superuser can access that document regardless of ownership.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5**

### Property 8: Chunk Overlap Consistency

For any text and chunking configuration where overlap is less than chunk size, adjacent chunks overlap by exactly the specified number of characters.

**Validates: Requirement 5.2**

### Property 9: Image Analysis Consistency

For any image, analyzing it multiple times produces consistent descriptions and OCR results.

**Validates: Requirement 6.6**

### Property 10: Share Code Uniqueness

For any two active share codes, if their code strings are equal, then they are the same share code entry (no duplicates exist).

**Validates: Requirement 8.2**

### Property 11: Session Expiration Enforcement

For any session token, if the current time exceeds the session's expiration time (24 hours after creation), then validation rejects the token and requires re-authentication.

**Validates: Requirements 1.3, 1.4, 15.1, 15.2, 15.3**

### Property 12: Password Security

For any user account, the stored password is hashed using bcrypt with a cost factor of at least 12.

**Validates: Requirements 1.5, 19.3**

### Property 13: Document Deletion Completeness

For any document deletion, all associated data (document record, chunks, vectors, images, and share codes) are removed from the system.

**Validates: Requirements 12.2, 12.3, 12.4, 12.5**

### Property 14: File Validation Enforcement

For any file upload, if the file size exceeds 100MB or the file type is unsupported, the upload is rejected with a descriptive error.

**Validates: Requirements 14.1, 14.2, 14.4, 14.5**

### Property 15: Query Result Filtering

For any user query, all returned chunks belong only to documents the user owns or has valid share code access to.

**Validates: Requirements 7.3, 2.2**

### Property 16: Share Code Format and Expiration

For any generated share code, the code is exactly 12 alphanumeric characters and expires at 12:00:00 AM EST on the next day.

**Validates: Requirements 8.1, 8.3**

### Property 17: Chunk Metadata Completeness

For any processed document, all chunks have associated metadata including owner ID, position, and links to adjacent chunks (previousChunkId and nextChunkId).

**Validates: Requirements 18.1, 18.2, 18.4**

### Property 18: Authentication Success Creates Session

For any valid user credentials, successful authentication creates a session token and grants access.

**Validates: Requirement 1.1**

### Property 19: Authentication Failure Logging

For any invalid credentials, the authentication attempt is rejected and logged in the audit trail.

**Validates: Requirements 1.2, 10.7**

### Property 20: Document Ownership Verification

For any document deletion request, the system verifies the requesting user owns the document before allowing deletion.

**Validates: Requirement 12.1**

### Property 21: Multi-Format Document Processing

For any supported file type (PDF, DOCX, XLSX, TXT, image), the document processor extracts text content and embedded images.

**Validates: Requirements 4.1, 4.2, 4.3, 4.4, 4.5**

### Property 22: Image Description Generation

For any image extracted from a document, the image analyzer generates a natural language description using the vision model.

**Validates: Requirement 6.1**

### Property 23: Share Code Refresh Regeneration

For any share code refresh operation at 12:00:00 AM EST, all active share codes are regenerated with new random values and updated expiration times.

**Validates: Requirements 9.2, 9.3**

### Property 24: Query Source Citation

For any query result, the system returns source citations including document names, page numbers, and text excerpts.

**Validates: Requirement 7.6**

### Property 25: System Statistics Accuracy

For any superuser request for system statistics, the returned values (user count, document count, query count, storage used, active share codes) match the actual current database state.

**Validates: Requirements 20.1, 20.2, 20.3, 20.4, 20.5, 20.6**

## Error Handling

### Error Scenario 1: Document Processing Failure

**Condition**: File is corrupted, unsupported format, or exceeds size limit
**Response**: 
- Set document status to FAILED
- Store error message in document metadata
- Return error to user with specific reason
- Do not create vector embeddings
**Recovery**: 
- User can delete failed document
- User can retry with corrected file
- System maintains consistency (no partial data)

### Error Scenario 2: Ollama Service Unavailable

**Condition**: Ollama service is not running or unresponsive
**Response**:
- Return HTTP 503 Service Unavailable
- Queue document for processing when service returns
- Display user-friendly error message
- Log error for admin monitoring
**Recovery**:
- Implement retry logic with exponential backoff
- Admin can restart Ollama service
- Queued documents auto-process when service available

### Error Scenario 3: Invalid Share Code

**Condition**: User provides expired or non-existent share code
**Response**:
- Return validation result with valid=false
- Do not reveal whether code existed or just expired
- Proceed with query using only user's own documents
- Log attempted use for security monitoring
**Recovery**:
- User requests new share code from document owner
- No system intervention needed


### Error Scenario 4: Unauthorized Access Attempt

**Condition**: User attempts to access document without permission or valid share code
**Response**:
- Return HTTP 403 Forbidden
- Do not reveal document existence
- Log attempt in audit trail with user ID and attempted resource
- Increment security alert counter for user
**Recovery**:
- User obtains valid share code
- Admin reviews audit logs for suspicious patterns
- System may temporarily block user after repeated violations

### Error Scenario 5: Database Connection Failure

**Condition**: Database becomes unavailable during operation
**Response**:
- Return HTTP 500 Internal Server Error
- Rollback any partial transactions
- Cache user session state if possible
- Display maintenance message to users
**Recovery**:
- Automatic reconnection attempts with exponential backoff
- Admin receives alert for manual intervention
- System resumes normal operation when database available

### Error Scenario 6: Vector Embedding Dimension Mismatch

**Condition**: Stored vectors have different dimensions than current model
**Response**:
- Detect dimension mismatch during similarity search
- Return error indicating model change
- Prevent queries until re-embedding complete
- Notify admin of required re-indexing
**Recovery**:
- Admin triggers re-embedding of all documents
- System processes documents in background
- Users can upload new documents with new model
- Old documents unavailable until re-indexed

### Error Scenario 7: Image Analysis Timeout

**Condition**: Ollama vision model takes too long to analyze image
**Response**:
- Cancel analysis after timeout (e.g., 30 seconds)
- Store document without image analysis
- Mark image as "analysis pending"
- Continue with text-only processing
**Recovery**:
- Background job retries image analysis
- User can manually trigger re-analysis
- Document remains searchable via text content

## Testing Strategy

### Unit Testing Approach

**Core Components to Test**:
- Authentication Service: Login, session validation, permission checks
- Document Parser: Each file type (PDF, DOCX, XLSX, TXT, images)
- Text Chunking: Various chunk sizes, overlap configurations
- Share Code Generation: Uniqueness, expiry calculation, validation
- Access Control: User isolation, superuser access, share code access

**Test Coverage Goals**:
- Minimum 80% code coverage
- 100% coverage for security-critical paths (authentication, authorization)
- All error handling paths tested
- Edge cases: empty files, maximum sizes, special characters

**Mocking Strategy**:
- Mock Ollama API calls for deterministic tests
- Mock database for isolated unit tests
- Use in-memory databases for integration tests
- Mock file system for document upload tests

### Property-Based Testing Approach

**Property Test Library**: fast-check (for TypeScript/JavaScript implementation)

**Properties to Test**:

1. **User Isolation Property**:
```typescript
fc.assert(
  fc.property(
    fc.array(userGenerator, {minLength: 2}),
    fc.array(documentGenerator),
    (users, documents) => {
      const regularUsers = users.filter(u => u.role !== UserRole.SUPERUSER)
      for (const user of regularUsers) {
        for (const doc of documents) {
          if (doc.ownerId !== user.userId) {
            const access = checkPermissions(user.userId, doc.documentId)
            expect(access.allowed).toBe(false)
          }
        }
      }
    }
  )
)
```

2. **Embedding Determinism Property**:
```typescript
fc.assert(
  fc.property(
    fc.string({minLength: 1, maxLength: 1000}),
    (text) => {
      const embedding1 = generateEmbedding(text)
      const embedding2 = generateEmbedding(text)
      expect(embedding1).toEqual(embedding2)
    }
  )
)
```

3. **Chunk Overlap Property**:
```typescript
fc.assert(
  fc.property(
    fc.string({minLength: 100}),
    fc.integer({min: 50, max: 500}),
    fc.integer({min: 10, max: 100}),
    (text, chunkSize, overlap) => {
      fc.pre(overlap < chunkSize)
      const chunks = chunkText(text, chunkSize, overlap)
      for (let i = 0; i < chunks.length - 1; i++) {
        const suffix = chunks[i].content.slice(-overlap)
        const prefix = chunks[i+1].content.slice(0, overlap)
        expect(suffix).toBe(prefix)
      }
    }
  )
)
```

4. **Share Code Expiry Property**:
```typescript
fc.assert(
  fc.property(
    fc.date(),
    (currentTime) => {
      const nextMidnight = calculateNextMidnightEST(currentTime)
      expect(nextMidnight.getHours()).toBe(0)
      expect(nextMidnight.getMinutes()).toBe(0)
      expect(nextMidnight.getSeconds()).toBe(0)
      expect(nextMidnight > currentTime).toBe(true)
    }
  )
)
```

5. **Audit Trail Completeness Property**:
```typescript
fc.assert(
  fc.property(
    fc.constantFrom(...Object.values(AuditAction)),
    fc.uuid(),
    fc.uuid(),
    async (action, userId, resourceId) => {
      await performAction(userId, action, resourceId)
      const logs = await getAuditLogs({userId, action, resourceId})
      expect(logs.length).toBeGreaterThan(0)
      expect(logs[0].action).toBe(action)
    }
  )
)
```

### Integration Testing Approach

**Integration Test Scenarios**:

1. **End-to-End Document Upload and Query**:
   - Upload document → Process → Embed → Query → Verify response
   - Test with all file types
   - Verify image analysis integration

2. **Share Code Workflow**:
   - User1 uploads document → Generate share code → User2 queries with code → Verify access
   - Test expiry by advancing system time
   - Verify daily refresh mechanism

3. **Superuser Access**:
   - Multiple users upload documents → Superuser queries all → Verify full access
   - Superuser views audit logs → Verify all actions logged

4. **Multi-Modal Processing**:
   - Upload document with embedded images → Verify text and images processed
   - Query about image content → Verify image descriptions used in context

**Test Environment**:
- Local Ollama instance with test models
- Isolated test database (PostgreSQL or SQLite)
- Mock file storage
- Controlled system clock for time-based tests

## Performance Considerations

### Document Processing Performance

**Optimization Strategies**:
- Parallel processing of images within a document
- Batch embedding generation for multiple chunks
- Streaming large file uploads to avoid memory issues
- Background processing queue for large documents

**Performance Targets**:
- PDF processing: < 5 seconds per page
- Image analysis: < 10 seconds per image
- Embedding generation: < 1 second per chunk
- Total upload-to-searchable: < 30 seconds for typical document

### Query Performance

**Optimization Strategies**:
- Vector database indexing (HNSW or IVF)
- Caching of frequently accessed embeddings
- Limit similarity search to top-k results (k=50-100)
- Pre-filter by user permissions before similarity search

**Performance Targets**:
- Query embedding generation: < 500ms
- Vector similarity search: < 1 second
- LLM response generation: < 5 seconds
- Total query response time: < 10 seconds

### Storage Optimization

**Strategies**:
- Compress document storage (gzip)
- Store images in efficient formats (WebP)
- Implement document retention policies
- Archive old audit logs to separate storage

**Storage Estimates**:
- Average document: 1-5 MB
- Average embedding: 3 KB per chunk (768-dim float32)
- Average image: 500 KB - 2 MB
- Audit log entry: 1-2 KB

### Scalability Considerations

**Current Design Limits**:
- Single Ollama instance (local deployment)
- Suitable for 1-10 concurrent users
- Storage limited by local disk space
- No distributed processing

**Future Scaling Options**:
- Multiple Ollama instances with load balancing
- Distributed vector database (Qdrant, Milvus)
- Horizontal scaling of API servers
- Separate processing workers for document ingestion


## Security Considerations

### Authentication and Authorization

**Security Measures**:
- Password hashing with bcrypt (cost factor 12+)
- Session tokens with secure random generation (256-bit)
- Session expiry (default 24 hours)
- Role-based access control (RBAC)
- Per-user data isolation at database level

**Threat Mitigation**:
- Brute force protection: Rate limiting on login attempts
- Session hijacking: Secure token storage, HTTPS only
- Privilege escalation: Strict role validation on every request
- SQL injection: Parameterized queries, ORM usage

### Data Privacy

**Privacy Guarantees**:
- No internet access for document processing or queries
- All data stored locally on user's hardware
- User data isolated by default (no cross-user access)
- Share codes provide controlled, time-limited sharing
- Comprehensive audit trail for compliance

**Privacy Threats and Mitigations**:
- Data leakage via share codes: Time-limited expiry, daily refresh
- Unauthorized access: Strict permission checks, audit logging
- Data persistence: Secure deletion with overwrite
- Backup exposure: Encrypted backups recommended

### Network Security

**Local Network Isolation**:
- System operates entirely on local network
- No external API calls (except local Ollama)
- Firewall rules to block outbound internet
- Optional: Air-gapped deployment for maximum security

**Network Monitoring**:
- Log all network connections
- Alert on any external connection attempts
- Verify Ollama communication stays local

### Audit and Compliance

**Audit Capabilities**:
- All user actions logged with timestamps
- Document access tracked (who, when, what)
- Share code usage monitored
- Failed authentication attempts logged
- Superuser actions fully auditable

**Compliance Support**:
- GDPR: User data deletion, access logs, data portability
- HIPAA: Audit trails, access controls, encryption at rest
- Data retention policies configurable
- Export audit logs for external review

### Secure Document Handling

**Document Security**:
- Virus scanning before processing (optional integration)
- File type validation to prevent malicious uploads
- Size limits to prevent DoS attacks
- Sandboxed document parsing
- Secure temporary file handling

**Image Security**:
- Image format validation
- Metadata stripping to remove EXIF data
- Size and dimension limits
- Safe image processing libraries

### Cryptographic Security

**Cryptographic Practices**:
- Share codes: Cryptographically secure random generation
- Session tokens: 256-bit secure random
- Password hashing: bcrypt with salt
- Optional: Encryption at rest for sensitive documents
- Optional: TLS for web interface

**Key Management**:
- Secure storage of encryption keys
- Key rotation policies
- No hardcoded secrets in code
- Environment variable configuration

## Dependencies

### Core Dependencies

**Backend Framework**:
- Node.js (v18+) with TypeScript or Python (3.10+)
- Express.js or FastAPI for API server
- WebSocket support for real-time updates

**Database**:
- PostgreSQL (v14+) for relational data (users, documents, audit logs)
- pgvector extension for vector storage
- Alternative: SQLite for simpler deployments

**Vector Database**:
- pgvector (PostgreSQL extension) - recommended for simplicity
- Alternative: Qdrant or Milvus for advanced features
- Chroma DB for lightweight deployments

**AI/ML**:
- Ollama (local LLM server) - REQUIRED
- Supported models:
  - Text generation: llama2, mistral, mixtral, phi
  - Embeddings: nomic-embed-text, all-minilm
  - Vision: llava, bakllava

**Document Processing**:
- PDF: pdf-parse, PyPDF2, or pdfplumber
- Word: mammoth.js or python-docx
- Excel: xlsx or openpyxl
- Images: sharp (Node.js) or Pillow (Python)

**Authentication**:
- bcrypt for password hashing
- jsonwebtoken for session tokens
- passport.js or similar for auth middleware

### Development Dependencies

**Testing**:
- Jest or Vitest (JavaScript/TypeScript)
- pytest (Python)
- fast-check for property-based testing
- Supertest for API testing

**Code Quality**:
- ESLint/Prettier (JavaScript/TypeScript)
- Black/Flake8 (Python)
- TypeScript for type safety

**Build Tools**:
- Webpack or Vite for frontend bundling
- Docker for containerization
- Docker Compose for multi-service orchestration

### Infrastructure Dependencies

**Operating System**:
- Linux (Ubuntu 22.04+ recommended)
- macOS (for development)
- Windows with WSL2 (limited support)

**Hardware Requirements**:
- CPU: 4+ cores recommended for Ollama
- RAM: 16GB minimum, 32GB recommended
- GPU: Optional but recommended for faster inference
- Storage: 50GB+ for models and documents

**Network**:
- Local network only (no internet required)
- Optional: Reverse proxy (nginx) for HTTPS

### External Services

**Required**:
- Ollama server (local installation)

**Optional**:
- Virus scanning service (ClamAV)
- Backup service (local or network storage)
- Monitoring (Prometheus, Grafana)
- Log aggregation (ELK stack)

### Model Dependencies

**Ollama Models to Download**:
```bash
# Text generation (choose one)
ollama pull llama2:7b
ollama pull mistral:7b

# Embeddings
ollama pull nomic-embed-text

# Vision (for image analysis)
ollama pull llava:7b
```

**Model Storage**:
- Models stored in ~/.ollama/models
- Total size: 10-20GB depending on models
- Download once, use offline

## Deployment Architecture

### Single-Server Deployment (Recommended for Home Use)

```
┌─────────────────────────────────────────┐
│         Local Server / PC               │
│                                         │
│  ┌─────────────┐  ┌─────────────┐     │
│  │  Web UI     │  │  API Server │     │
│  │  (Frontend) │  │  (Backend)  │     │
│  └─────────────┘  └─────────────┘     │
│         │                │              │
│         └────────┬───────┘              │
│                  │                      │
│  ┌───────────────▼──────────────┐      │
│  │      PostgreSQL + pgvector   │      │
│  └──────────────────────────────┘      │
│                                         │
│  ┌──────────────────────────────┐      │
│  │      Ollama Service          │      │
│  │  - LLM Models                │      │
│  │  - Embedding Models          │      │
│  │  - Vision Models             │      │
│  └──────────────────────────────┘      │
│                                         │
│  ┌──────────────────────────────┐      │
│  │   Document Storage (Disk)    │      │
│  └──────────────────────────────┘      │
└─────────────────────────────────────────┘
         │
         │ Local Network Only
         │
    ┌────▼────┐
    │ Clients │
    │ (Web)   │
    └─────────┘
```

**Deployment Steps**:
1. Install Ollama and download required models
2. Set up PostgreSQL with pgvector extension
3. Deploy backend API server
4. Deploy frontend web UI
5. Configure firewall to block internet access
6. Create initial superuser account
7. Test document upload and query workflows

This comprehensive design provides a privacy-first, locally-hosted RAG chatbot system with multi-modal document processing, secure user isolation, and flexible sharing capabilities.
