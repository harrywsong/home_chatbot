# Privacy-Focused RAG Chatbot System

A local-first, multi-modal document processing system designed for home use with strict privacy guarantees. The system processes documents (PDFs, Word files, Excel spreadsheets, text files, and images) entirely on local infrastructure using Ollama AI models.

## 🚀 Quick Start with Docker (Recommended for Raspberry Pi)

```bash
# Run setup script
./scripts/docker-setup.sh

# Start services
./scripts/docker-start.sh

# Access at http://localhost:8000
```

**See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for complete Docker deployment guide including Raspberry Pi optimization.**

## Features

- **Multi-Modal Document Processing**: Support for PDF, Word, Excel, text files, and images
- **Local AI Processing**: All processing occurs locally using Ollama models (no internet access)
- **Per-User Data Isolation**: Complete privacy with strict user data separation
- **Time-Limited Sharing**: Share documents temporarily via secure share codes
- **Image Analysis**: OCR and content understanding for receipts, certificates, and embedded images
- **Comprehensive Audit Logging**: Track all user actions for security and compliance
- **Superuser Administration**: Full system monitoring and management capabilities

## Technical Stack

- **Backend**: Python 3.10+ with FastAPI
- **Database**: PostgreSQL 14+ with pgvector extension
- **AI**: Ollama (local LLM server)
- **Document Processing**: PyPDF2, python-docx, openpyxl, Pillow
- **Authentication**: bcrypt, PyJWT

## Prerequisites

### Docker Deployment (Recommended)
- Docker Engine 20.10+
- Docker Compose 2.0+
- 4GB+ RAM (8GB recommended for Raspberry Pi 5)
- 20GB free disk space

### Manual Installation
1. **Python 3.10 or higher**
2. **PostgreSQL 14 or higher** with pgvector extension
3. **Ollama** installed and running locally

## Installation

### Option 1: Docker Deployment (Recommended)

See [DOCKER_DEPLOYMENT.md](DOCKER_DEPLOYMENT.md) for complete instructions.

Quick start:
```bash
./scripts/docker-setup.sh
./scripts/docker-start.sh
```

### Option 2: Manual Installation

### 1. Clone the repository

```bash
git clone <repository-url>
cd privacy-rag-chatbot
```

### 2. Create and activate virtual environment

```bash
python -m venv venv

# On Windows
venv\Scripts\activate

# On Linux/Mac
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Set up PostgreSQL database

```bash
# Create database and user
psql -U postgres
CREATE DATABASE privacy_rag_chatbot;
CREATE USER chatbot_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE privacy_rag_chatbot TO chatbot_user;
\q

# Enable pgvector extension
psql -U postgres -d privacy_rag_chatbot
CREATE EXTENSION vector;
\q
```

### 5. Configure environment variables

```bash
cp .env.example .env
# Edit .env with your configuration
```

### 6. Run database setup

```bash
python scripts/complete_setup.py
```

This will:
- Create all database tables
- Enable pgvector extension
- Create an initial superuser (username: `admin`, password: `admin123`)

**⚠️ Change the default admin password after first login!**

### 7. Install and configure Ollama

```bash
# Install Ollama (see https://ollama.ai)
# Pull required models
ollama pull nomic-embed-text
ollama pull llama2
ollama pull llava
```

## Running the Application

### Development Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000`

API documentation: `http://localhost:8000/docs`

### Production Server

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## Project Structure

```
privacy-rag-chatbot/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI application entry point
│   ├── config.py            # Configuration management
│   ├── database.py          # Database connection
│   ├── models/              # SQLAlchemy models
│   │   ├── user.py
│   │   ├── document.py
│   │   ├── chunk.py
│   │   ├── image.py
│   │   ├── share_code.py
│   │   └── audit_log.py
│   ├── services/            # Business logic services
│   └── routes/              # API route handlers
├── alembic/                 # Database migrations
│   ├── versions/
│   └── env.py
├── tests/                   # Test files
├── requirements.txt         # Python dependencies
├── .env.example            # Example environment configuration
├── alembic.ini             # Alembic configuration
└── README.md               # This file
```

## Configuration

Key environment variables (see `.env.example` for full list):

- `DATABASE_URL`: PostgreSQL connection string
- `OLLAMA_BASE_URL`: Ollama service URL (default: http://localhost:11434)
- `OLLAMA_EMBEDDING_MODEL`: Embedding model name (default: nomic-embed-text)
- `OLLAMA_CHAT_MODEL`: Chat model name (default: llama2)
- `OLLAMA_VISION_MODEL`: Vision model name (default: llava)
- `SECRET_KEY`: Secret key for JWT tokens
- `MAX_FILE_SIZE_MB`: Maximum file upload size (default: 100)
- `CHUNK_SIZE`: Text chunk size for embeddings (default: 1000)

## Privacy Guarantees

This system is designed with privacy as the top priority:

1. **No Internet Access**: All document processing and AI operations occur locally
2. **User Data Isolation**: Each user's documents are completely isolated
3. **Local Storage**: All data stored on your local infrastructure
4. **Audit Trail**: Comprehensive logging of all actions for transparency
5. **Time-Limited Sharing**: Share codes expire automatically for security

## Security Considerations

- Passwords are hashed using bcrypt with cost factor 12+
- Session tokens use 256-bit secure random generation
- Sessions expire after 24 hours by default
- All database queries use parameterized statements
- Share codes are cryptographically secure and time-limited

## Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app tests/

# Run property-based tests
pytest tests/ -k property
```

## License

[Your License Here]

## Support

For issues and questions, please open an issue on the repository.
