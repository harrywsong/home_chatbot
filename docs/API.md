# Privacy-Focused RAG Chatbot API Documentation

## Overview

The Privacy-Focused RAG Chatbot provides a RESTful API for local document processing and natural language querying. All operations occur entirely on local infrastructure with no internet access, ensuring complete privacy for sensitive documents.

**Base URL**: `http://localhost:8000`

**API Version**: 1.0.0

## Authentication

All protected endpoints require a Bearer token in the Authorization header.

### Obtaining a Token

Use the `/auth/login` endpoint to obtain a session token. The token expires after 24 hours.

```http
Authorization: Bearer <your-session-token>
```

## Endpoints

### Health Check

#### GET /

Health check endpoint to verify the API is running.

**Response**:
```json
{
  "message": "Privacy-Focused RAG Chatbot API",
  "status": "running",
  "version": "1.0.0"
}
```

#### GET /health

Alternative health check endpoint.

**Response**:
```json
{
  "status": "healthy"
}
```

---

## Authentication Endpoints

### POST /auth/login

Authenticate user and create session token.

**Request Body**:
```json
{
  "username": "string (3-50 chars)",
  "password": "string"
}
```

**Response** (200 OK):
```json
{
  "success": true,
  "session_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "username": "john_doe",
  "role": "regular_user",
  "message": "Login successful"
}
```

**Error Response** (401 Unauthorized):
```json
{
  "detail": "Invalid credentials"
}
```

**Validates**: Requirements 1.1, 1.2, 1.3, 15.1, 15.2

---

### POST /auth/logout

Logout user and revoke session token.

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200 OK):
```json
{
  "success": true,
  "message": "User john_doe logged out successfully"
}
```

**Error Response** (401 Unauthorized):
```json
{
  "detail": "Session has been revoked"
}
```

**Validates**: Requirements 1.4, 1.6, 15.4

---

### GET /auth/session

Get current session information.

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200 OK):
```json
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "username": "john_doe",
  "role": "regular_user",
  "expires_at": "2024-01-15T12:00:00"
}
```

**Error Response** (401 Unauthorized):
```json
{
  "detail": "Session expired"
}
```

**Validates**: Requirements 1.3, 15.2, 15.3

---

## Document Endpoints

### POST /documents/upload

Upload and process a document.

**Headers**:
```
Authorization: Bearer <token>
Content-Type: multipart/form-data
```

**Request Body** (multipart/form-data):
- `file`: File to upload (PDF, DOCX, XLSX, TXT, or image)

**Supported File Types**:
- PDF (.pdf)
- Word (.docx)
- Excel (.xlsx)
- Text (.txt)
- Images (.png, .jpg, .jpeg, .gif, .bmp)

**File Size Limits**:
- Documents: 100 MB
- Images: 10 MB

**Response** (201 Created):
```json
{
  "success": true,
  "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "status": "completed",
  "message": "Document uploaded and processed successfully",
  "chunks_count": 42,
  "images_count": 3
}
```

**Error Response** (400 Bad Request):
```json
{
  "detail": "File size exceeds 100MB limit"
}
```

**Validates**: Requirements 2.1, 14.1, 14.2, 14.3, 14.4, 14.5

---

### GET /documents

Get list of user's documents.

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200 OK):
```json
{
  "success": true,
  "documents": [
    {
      "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "file_name": "receipt.pdf",
      "file_type": "pdf",
      "upload_date": "2024-01-14T10:30:00",
      "size": 1048576,
      "status": "completed",
      "chunks_count": 42,
      "images_count": 3,
      "owner_id": "550e8400-e29b-41d4-a716-446655440000",
      "error_message": null
    }
  ],
  "total_count": 1
}
```

**Notes**:
- Regular users see only their own documents
- Superusers see all documents in the system

**Validates**: Requirements 2.2, 3.1, 17.6

---

### GET /documents/{document_id}

Get document details and metadata.

**Headers**:
```
Authorization: Bearer <token>
```

**Path Parameters**:
- `document_id`: UUID of the document

**Response** (200 OK):
```json
{
  "success": true,
  "document": {
    "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
    "file_name": "receipt.pdf",
    "file_type": "pdf",
    "upload_date": "2024-01-14T10:30:00",
    "size": 1048576,
    "status": "completed",
    "chunks_count": 42,
    "images_count": 3,
    "owner_id": "550e8400-e29b-41d4-a716-446655440000",
    "error_message": null
  }
}
```

**Error Response** (403 Forbidden):
```json
{
  "detail": "Access denied to this document"
}
```

**Error Response** (404 Not Found):
```json
{
  "detail": "Document not found"
}
```

**Validates**: Requirements 2.3, 17.6

---

### DELETE /documents/{document_id}

Delete a document and all associated data.

**Headers**:
```
Authorization: Bearer <token>
```

**Path Parameters**:
- `document_id`: UUID of the document

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Document deleted successfully",
  "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "chunks_deleted": 42,
  "images_deleted": 3,
  "share_codes_deleted": 1
}
```

**Error Response** (403 Forbidden):
```json
{
  "detail": "Permission denied: You do not own this document"
}
```

**Validates**: Requirements 12.1, 12.7

---

## Query Endpoints

### POST /query

Execute a RAG query over accessible documents.

**Headers**:
```
Authorization: Bearer <token>
Content-Type: application/json
```

**Request Body**:
```json
{
  "question": "What was the total amount on my receipt from Target?",
  "share_code": "ABC123XYZ789",
  "max_results": 50
}
```

**Request Fields**:
- `question` (required): Natural language question (1-2000 chars)
- `share_code` (optional): 12-character share code for accessing shared documents
- `max_results` (optional): Maximum number of results (1-100, default: 50)

**Response** (200 OK):
```json
{
  "success": true,
  "answer": "The total amount on your Target receipt was $127.45, dated January 10, 2024.",
  "sources": [
    {
      "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "document_name": "target_receipt.pdf",
      "page_number": 1,
      "excerpt": "Total: $127.45\nDate: 01/10/2024\nStore: Target #1234"
    }
  ],
  "confidence": 0.92,
  "processing_time": 2.34
}
```

**Response Fields**:
- `answer`: Natural language answer to the question
- `sources`: List of source documents with citations
- `confidence`: Confidence score (0.0-1.0)
- `processing_time`: Processing time in seconds

**Error Response** (503 Service Unavailable):
```json
{
  "detail": "AI service unavailable: Ollama service is not responding"
}
```

**Validates**: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7

---

## Share Code Endpoints

### POST /share-codes

Create a share code for a document.

**Headers**:
```
Authorization: Bearer <token>
Content-Type: application/json
```

**Request Body**:
```json
{
  "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7"
}
```

**Response** (201 Created):
```json
{
  "success": true,
  "code": "ABC123XYZ789",
  "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "expires_at": "2024-01-15T05:00:00",
  "message": "Share code created successfully"
}
```

**Notes**:
- Share codes are 12-character alphanumeric strings
- Codes expire at 12:00:00 AM EST on the next day
- Codes are automatically refreshed daily with new values

**Error Response** (403 Forbidden):
```json
{
  "detail": "Permission denied: You do not own this document"
}
```

**Validates**: Requirements 8.1, 8.2, 8.3

---

### GET /share-codes

Get list of user's active share codes.

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200 OK):
```json
{
  "success": true,
  "share_codes": [
    {
      "code": "ABC123XYZ789",
      "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "document_name": "receipt.pdf",
      "created_at": "2024-01-14T10:30:00",
      "expires_at": "2024-01-15T05:00:00",
      "usage_count": 3
    }
  ],
  "total_count": 1
}
```

**Validates**: Requirement 8.1

---

### DELETE /share-codes/{code}

Revoke a share code.

**Headers**:
```
Authorization: Bearer <token>
```

**Path Parameters**:
- `code`: The share code to revoke

**Response** (200 OK):
```json
{
  "success": true,
  "message": "Share code ABC123XYZ789 revoked successfully"
}
```

**Error Response** (404 Not Found):
```json
{
  "detail": "Share code not found"
}
```

**Validates**: Requirement 8.6

---

## Admin Endpoints

All admin endpoints require superuser role.

### GET /admin/users

Get all users with metadata.

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200 OK):
```json
[
  {
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "username": "john_doe",
    "role": "regular_user",
    "created_at": "2024-01-01T00:00:00",
    "last_login": "2024-01-14T10:30:00",
    "document_count": 5
  }
]
```

**Error Response** (403 Forbidden):
```json
{
  "detail": "Superuser access required"
}
```

**Validates**: Requirements 3.2, 19.6

---

### POST /admin/users

Create a new user.

**Headers**:
```
Authorization: Bearer <token>
Content-Type: application/json
```

**Request Body**:
```json
{
  "username": "jane_smith",
  "password": "secure_password",
  "role": "regular_user"
}
```

**Request Fields**:
- `username`: 3-50 characters, alphanumeric + underscore
- `password`: Minimum 1 character (will be hashed with bcrypt)
- `role`: "regular_user" or "superuser" (default: "regular_user")

**Response** (201 Created):
```json
{
  "user_id": "660e8400-e29b-41d4-a716-446655440001",
  "username": "jane_smith",
  "role": "regular_user",
  "created_at": "2024-01-14T11:00:00"
}
```

**Error Response** (400 Bad Request):
```json
{
  "detail": "Username already exists"
}
```

**Validates**: Requirements 19.1, 19.2, 19.3, 19.4, 19.5

---

### DELETE /admin/users/{user_id}

Delete user and all associated data.

**Headers**:
```
Authorization: Bearer <token>
```

**Path Parameters**:
- `user_id`: UUID of the user to delete

**Response** (200 OK):
```json
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "username": "john_doe",
  "documents_deleted": 5,
  "chunks_deleted": 210,
  "images_deleted": 15,
  "share_codes_deleted": 2
}
```

**Validates**: Requirement 12.6

---

### GET /admin/documents

Get all documents across all users.

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200 OK):
```json
[
  {
    "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
    "owner_id": "550e8400-e29b-41d4-a716-446655440000",
    "owner_username": "john_doe",
    "file_name": "receipt.pdf",
    "file_type": "pdf",
    "upload_date": "2024-01-14T10:30:00",
    "size": 1048576,
    "status": "completed",
    "chunk_count": 42
  }
]
```

**Validates**: Requirement 3.1

---

### GET /admin/audit-logs

Get audit logs with filtering.

**Headers**:
```
Authorization: Bearer <token>
```

**Query Parameters**:
- `user_id` (optional): Filter by user ID
- `action` (optional): Filter by action type (login, logout, upload, query, delete, share_code_generated, share_code_used)
- `start_date` (optional): Filter by start date (ISO format)
- `end_date` (optional): Filter by end date (ISO format)
- `limit` (optional): Maximum number of logs (1-1000, default: 100)

**Example Request**:
```
GET /admin/audit-logs?action=query&limit=50
```

**Response** (200 OK):
```json
[
  {
    "entry_id": "770e8400-e29b-41d4-a716-446655440002",
    "timestamp": "2024-01-14T10:35:00",
    "user_id": "550e8400-e29b-41d4-a716-446655440000",
    "username": "john_doe",
    "action": "query",
    "resource_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
    "ip_address": "127.0.0.1",
    "success": true,
    "details": {
      "query": "What was the total?",
      "response": "The total was $127.45",
      "documents_accessed": ["7c9e6679-7425-40de-944b-e07fc1f90ae7"]
    }
  }
]
```

**Validates**: Requirement 3.3

---

### GET /admin/stats

Get system statistics.

**Headers**:
```
Authorization: Bearer <token>
```

**Response** (200 OK):
```json
{
  "total_users": 10,
  "total_documents": 50,
  "total_queries": 1234,
  "storage_used_bytes": 524288000,
  "active_share_codes": 5,
  "timestamp": "2024-01-14T11:00:00"
}
```

**Validates**: Requirements 3.4, 20.1, 20.2, 20.3, 20.4, 20.5, 20.6

---

### GET /admin/users/{user_id}/activity

Get user activity details.

**Headers**:
```
Authorization: Bearer <token>
```

**Path Parameters**:
- `user_id`: UUID of the user

**Query Parameters**:
- `limit` (optional): Maximum number of recent items (1-500, default: 50)

**Response** (200 OK):
```json
{
  "user_id": "550e8400-e29b-41d4-a716-446655440000",
  "username": "john_doe",
  "recent_queries": [
    {
      "timestamp": "2024-01-14T10:35:00",
      "question": "What was the total?",
      "answer": "The total was $127.45",
      "documents_accessed": ["7c9e6679-7425-40de-944b-e07fc1f90ae7"]
    }
  ],
  "recent_uploads": [
    {
      "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "file_name": "receipt.pdf",
      "file_type": "pdf",
      "upload_date": "2024-01-14T10:30:00",
      "size": 1048576,
      "status": "completed"
    }
  ],
  "active_share_codes": [
    {
      "code": "ABC123XYZ789",
      "document_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
      "document_name": "receipt.pdf",
      "created_at": "2024-01-14T10:30:00",
      "expires_at": "2024-01-15T05:00:00",
      "usage_count": 3
    }
  ]
}
```

**Validates**: Requirement 3.5

---

## Error Responses

All endpoints may return the following error responses:

### 400 Bad Request
Invalid request parameters or validation errors.

### 401 Unauthorized
Missing, invalid, or expired authentication token.

### 403 Forbidden
User lacks permission to access the resource.

### 404 Not Found
Requested resource does not exist.

### 500 Internal Server Error
Unexpected server error.

### 503 Service Unavailable
External service (Ollama) is unavailable.

---

## Rate Limiting

The `/auth/login` endpoint is rate-limited to prevent brute force attacks:
- Maximum 5 login attempts per minute per IP address
- Exceeding the limit returns 429 Too Many Requests

---

## Security Considerations

### Authentication
- All passwords are hashed using bcrypt with cost factor 12+
- Session tokens use JWT with 256-bit secure random generation
- Sessions expire after 24 hours
- Tokens are revoked on logout

### Authorization
- Per-user data isolation enforced at database level
- Regular users can only access their own documents
- Superusers have full system access
- Share codes provide time-limited cross-user access

### Privacy
- All processing occurs locally (no internet access)
- No external API calls except to local Ollama service
- Comprehensive audit logging for compliance
- Secure document deletion with cascade

### Network Security
- CORS restricted to localhost origins only
- All connections must be over local network
- External network connections are blocked and logged

---

## Example Usage

### Complete Workflow Example

```bash
# 1. Login
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "john_doe", "password": "secure_password"}'

# Response: {"session_token": "eyJhbGc...", ...}

# 2. Upload a document
curl -X POST http://localhost:8000/documents/upload \
  -H "Authorization: Bearer eyJhbGc..." \
  -F "file=@receipt.pdf"

# Response: {"document_id": "7c9e6679-...", "status": "completed", ...}

# 3. Query the document
curl -X POST http://localhost:8000/query \
  -H "Authorization: Bearer eyJhbGc..." \
  -H "Content-Type: application/json" \
  -d '{"question": "What was the total amount?"}'

# Response: {"answer": "The total was $127.45", ...}

# 4. Create a share code
curl -X POST http://localhost:8000/share-codes \
  -H "Authorization: Bearer eyJhbGc..." \
  -H "Content-Type: application/json" \
  -d '{"document_id": "7c9e6679-..."}'

# Response: {"code": "ABC123XYZ789", "expires_at": "...", ...}

# 5. Logout
curl -X POST http://localhost:8000/auth/logout \
  -H "Authorization: Bearer eyJhbGc..."

# Response: {"success": true, "message": "..."}
```

---

## OpenAPI/Swagger Specification

The complete OpenAPI 3.0 specification is available at:
- JSON: `http://localhost:8000/openapi.json`
- Interactive UI: `http://localhost:8000/docs`
- ReDoc UI: `http://localhost:8000/redoc`

FastAPI automatically generates OpenAPI documentation from the route definitions.
