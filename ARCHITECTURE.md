# Architecture Overview

This document provides a high-level overview of the Privacy-Focused RAG Chatbot system architecture.

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         Web UI / Client                      │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI Application                     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │     Auth     │  │   Documents  │  │    Query     │     │
│  │   Routes     │  │    Routes    │  │   Routes     │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Share Codes  │  │    Admin     │  │  Middleware  │     │
│  │   Routes     │  │   Routes     │  │    (Auth)    │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      Business Logic Layer                    │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │     Auth     │  │   Document   │  │     RAG      │     │
│  │   Service    │  │  Processing  │  │   Service    │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐     │
│  │ Share Code   │  │    Image     │  │    Audit     │     │
│  │   Service    │  │   Analyzer   │  │   Service    │     │
│  └──────────────┘  └──────────────┘  └──────────────┘     │
└─────────────────────────────────────────────────────────────┘
                              │
                ┌─────────────┴─────────────┐
                ▼                           ▼
┌──────────────────────────┐   ┌──────────────────────────┐
│   PostgreSQL + pgvector  │   │    Ollama (Local AI)     │
│  ┌────────────────────┐  │   │  ┌────────────────────┐  │
│  │  Users             │  │   │  │ Embedding Model    │  │
│  │  Documents         │  │   │  │ (nomic-embed-text) │  │
│  │  Vector Chunks     │  │   │  └────────────────────┘  │
│  │  Images            │  │   │  ┌────────────────────┐  │
│  │  Share Codes       │  │   │  │ Chat Model         │  │
│  │  Audit Logs        │  │   │  │ (llama2)           │  │
│  └────────────────────┘  │   │  └────────────────────┘  │
└──────────────────────────┘   │  ┌────────────────────┐  │
                               │  │ Vision Model       │  │
                               │  │ (llava)            │  │
                               │  └────────────────────┘  │
                               └──────────────────────────┘
```

## Component Responsibilities

### 1. API Layer (FastAPI Routes)

**Location:** `app/routes/`

- **auth.py**: User authentication, login, logout, session management
- **documents.py**: Document upload, retrieval, deletion
- **query.py**: RAG query processing and response generation
- **share_codes.py**: Share code generation, validation, revocation
- **admin.py**: Superuser administration endpoints

### 2. Business Logic Layer (Services)

**Location:** `app/services/`

- **auth_service.py**: Password hashing, session token generation, permission checking
- **document_service.py**: Document parsing, text extraction, chunking
- **rag_service.py**: Query embedding, similarity search, response generation
- **share_code_service.py**: Code generation, validation, daily refresh
- **image_service.py**: Image analysis, OCR, structured data extraction
- **audit_service.py**: Audit log creation and querying

### 3. Data Layer (Models)

**Location:** `app/models/`

- **user.py**: User accounts and roles
- **document.py**: Document metadata and processing status
- **chunk.py**: Text chunks with vector embeddings
- **image.py**: Image data and analysis results
- **share_code.py**: Time-limited sharing codes
- **audit_log.py**: Comprehensive action logging

### 4. External Services

- **PostgreSQL**: Relational data storage with pgvector for similarity search
- **Ollama**: Local AI models for embeddings, chat, and vision

## Data Flow

### Document Upload Flow

```
1. User uploads file → API validates file
2. Document record created (status: PENDING)
3. Document parser extracts text and images
4. Text chunked into segments
5. Ollama generates embeddings for each chunk
6. Images analyzed with vision model
7. All data stored in database
8. Document status updated to COMPLETED
9. Audit log entry created
```

### Query Flow

```
1. User submits query → API validates session
2. Query text converted to embedding (Ollama)
3. Similarity search in vector database
4. Results filtered by user permissions
5. Context built from relevant chunks + images
6. Ollama generates natural language response
7. Response returned with source citations
8. Audit log entry created
```

### Share Code Flow

```
1. User requests share code → API validates ownership
2. Cryptographically secure code generated
3. Expiration set to 12:00 AM EST next day
4. Code stored in database
5. Code shared with other user
6. Other user queries with code → Access granted
7. Daily scheduler refreshes all codes at midnight
```

## Database Schema

### Core Tables

1. **users**
   - user_id (UUID, PK)
   - username (unique)
   - password_hash
   - role (regular_user | superuser)
   - created_at, last_login

2. **documents**
   - document_id (UUID, PK)
   - owner_id (FK → users)
   - file_name, file_type, size
   - status (pending | processing | completed | failed)
   - metadata (JSON)
   - chunks (UUID[]), images (UUID[])

3. **vector_chunks**
   - chunk_id (UUID, PK)
   - document_id (FK → documents)
   - owner_id (FK → users)
   - content (text)
   - embedding (vector[768])
   - position, page_number
   - previous_chunk_id, next_chunk_id

4. **images**
   - image_id (UUID, PK)
   - document_id (FK → documents)
   - owner_id (FK → users)
   - image_data (binary)
   - description, ocr_text
   - structured_data (JSON)

5. **share_codes**
   - code (string, PK)
   - document_id (FK → documents)
   - owner_id (FK → users)
   - created_at, expires_at
   - usage_count

6. **audit_logs**
   - entry_id (UUID, PK)
   - timestamp, user_id
   - action (enum)
   - resource_id
   - success, details (JSON)

## Security Architecture

### Authentication & Authorization

1. **Password Security**
   - Bcrypt hashing with cost factor 12+
   - Salted hashes stored in database
   - No plaintext passwords ever stored

2. **Session Management**
   - JWT tokens with 24-hour expiration
   - 256-bit secure random generation
   - Token validation on every request

3. **Access Control**
   - Per-user data isolation at database level
   - Role-based permissions (regular_user | superuser)
   - Share codes for controlled cross-user access

### Privacy Guarantees

1. **No Internet Access**
   - All processing occurs locally
   - Ollama runs on localhost
   - No external API calls

2. **Data Isolation**
   - User data strictly partitioned
   - Database queries filtered by owner_id
   - Share codes provide explicit, time-limited exceptions

3. **Audit Trail**
   - All actions logged immutably
   - Comprehensive tracking for compliance
   - Superuser access fully auditable

## Technology Stack

### Backend
- **Python 3.10+**: Core language
- **FastAPI**: Web framework
- **Uvicorn**: ASGI server
- **SQLAlchemy**: ORM
- **Alembic**: Database migrations

### Database
- **PostgreSQL 14+**: Relational database
- **pgvector**: Vector similarity search extension

### AI/ML
- **Ollama**: Local LLM server
- **nomic-embed-text**: Embedding model (768-dim)
- **llama2**: Chat/generation model
- **llava**: Vision model

### Document Processing
- **PyPDF2**: PDF parsing
- **python-docx**: Word document parsing
- **openpyxl**: Excel parsing
- **Pillow**: Image processing

### Security
- **bcrypt**: Password hashing
- **PyJWT**: JWT token generation
- **python-jose**: Cryptographic operations

### Testing
- **pytest**: Test framework
- **hypothesis**: Property-based testing
- **pytest-asyncio**: Async test support

## Deployment Architecture

### Local Deployment (Recommended)

```
┌─────────────────────────────────────┐
│         Local Machine               │
│  ┌──────────────────────────────┐  │
│  │  FastAPI App (Port 8000)     │  │
│  └──────────────────────────────┘  │
│  ┌──────────────────────────────┐  │
│  │  PostgreSQL (Port 5432)      │  │
│  └──────────────────────────────┘  │
│  ┌──────────────────────────────┐  │
│  │  Ollama (Port 11434)         │  │
│  └──────────────────────────────┘  │
└─────────────────────────────────────┘
         │
         ▼
   Local Network Only
   (No Internet Access)
```

### Network Configuration

- **Firewall**: Block all external connections
- **Access**: Local network only (192.168.x.x or 127.0.0.1)
- **Ports**: 
  - 8000 (FastAPI)
  - 5432 (PostgreSQL)
  - 11434 (Ollama)

## Performance Considerations

### Optimization Strategies

1. **Document Processing**
   - Parallel image processing
   - Batch embedding generation
   - Streaming large file uploads

2. **Query Performance**
   - HNSW vector index for fast similarity search
   - Pre-filtering by user permissions
   - Caching of frequent queries

3. **Storage**
   - Compressed document storage
   - Efficient image formats
   - Indexed database queries

### Scalability Limits

- **Current Design**: 1-10 concurrent users
- **Single Ollama Instance**: Sequential processing
- **Local Storage**: Limited by disk space
- **No Distributed Processing**: Single machine deployment

## Future Enhancements

Potential improvements for future versions:

1. **Multi-Instance Ollama**: Load balancing across multiple AI instances
2. **Distributed Vector DB**: Qdrant or Milvus for larger scale
3. **Horizontal Scaling**: Multiple API servers
4. **Advanced Caching**: Redis for query results
5. **Real-Time Updates**: WebSocket support for live processing status
6. **Enhanced Security**: Hardware security module (HSM) integration

## Monitoring & Maintenance

### Health Checks

- `/health`: API health status
- Database connection monitoring
- Ollama service availability
- Disk space monitoring

### Logging

- Application logs: `logs/app.log`
- PostgreSQL logs: System-dependent
- Ollama logs: System-dependent
- Audit logs: Database table

### Backup Strategy

1. **Database**: Regular PostgreSQL backups
2. **Documents**: File system backups
3. **Configuration**: Version control (.env backup)
4. **Audit Logs**: Separate archive storage

## Development Workflow

### Adding New Features

1. Update requirements in `requirements.md`
2. Design in `design.md`
3. Create tasks in `tasks.md`
4. Implement services in `app/services/`
5. Add routes in `app/routes/`
6. Write tests in `tests/`
7. Update documentation

### Testing Strategy

1. **Unit Tests**: Individual components
2. **Integration Tests**: End-to-end workflows
3. **Property Tests**: Universal correctness properties
4. **Manual Testing**: Real document uploads and queries

## Troubleshooting Guide

### Common Issues

1. **Slow Queries**: Check vector index, increase PostgreSQL resources
2. **Out of Memory**: Reduce chunk size, limit concurrent processing
3. **Ollama Timeout**: Increase timeout, use faster models
4. **Database Locks**: Check for long-running transactions

### Debug Mode

Enable debug logging in `.env`:
```env
LOG_LEVEL=DEBUG
```

### Performance Profiling

Use built-in profiling:
```python
import cProfile
cProfile.run('your_function()')
```
