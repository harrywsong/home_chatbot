# Installation Guide

This guide will walk you through setting up the Privacy-Focused RAG Chatbot system from scratch.

## Prerequisites

Before you begin, ensure you have the following installed:

1. **Python 3.10 or higher**
   - Download from: https://www.python.org/downloads/
   - Verify: `python --version`

2. **PostgreSQL 14 or higher**
   - Download from: https://www.postgresql.org/download/
   - Verify: `psql --version`

3. **Ollama**
   - Download from: https://ollama.ai
   - Verify: `ollama --version`

## Step-by-Step Installation

### 1. Clone or Download the Project

```bash
cd /path/to/your/projects
# If using git:
git clone <repository-url>
cd privacy-rag-chatbot
```

### 2. Create Virtual Environment

**On Windows:**
```bash
python -m venv venv
venv\Scripts\activate
```

**On Linux/Mac:**
```bash
python -m venv venv
source venv/bin/activate
```

You should see `(venv)` in your terminal prompt.

### 3. Install Python Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

This will install all required packages including:
- FastAPI and Uvicorn (web framework)
- SQLAlchemy and Alembic (database)
- pgvector (vector similarity search)
- Document processing libraries (PyPDF2, python-docx, openpyxl, Pillow)
- Authentication libraries (bcrypt, PyJWT)
- Testing libraries (pytest, hypothesis)

### 4. Set Up PostgreSQL Database

#### 4.1 Start PostgreSQL Service

**On Windows:**
- PostgreSQL should start automatically after installation
- Or use: `pg_ctl -D "C:\Program Files\PostgreSQL\14\data" start`

**On Linux:**
```bash
sudo systemctl start postgresql
sudo systemctl enable postgresql
```

**On Mac:**
```bash
brew services start postgresql
```

#### 4.2 Create Database and User

Open PostgreSQL command line:

```bash
# On Windows (use pgAdmin or):
psql -U postgres

# On Linux/Mac:
sudo -u postgres psql
```

Run these SQL commands:

```sql
-- Create database
CREATE DATABASE privacy_rag_chatbot;

-- Create user
CREATE USER chatbot_user WITH PASSWORD 'your_secure_password';

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE privacy_rag_chatbot TO chatbot_user;

-- Exit
\q
```

#### 4.3 Enable pgvector Extension

Connect to the new database:

```bash
psql -U postgres -d privacy_rag_chatbot
```

Enable the extension:

```sql
CREATE EXTENSION vector;
\q
```

### 5. Configure Environment Variables

Copy the example environment file:

```bash
cp .env.example .env
```

Edit `.env` with your settings:

```bash
# On Windows, use: notepad .env
# On Linux/Mac, use: nano .env or vim .env
```

**Important settings to update:**

```env
# Update with your PostgreSQL password
DATABASE_URL=postgresql://chatbot_user:your_secure_password@localhost:5432/privacy_rag_chatbot

# Generate a secure secret key (use: python -c "import secrets; print(secrets.token_hex(32))")
SECRET_KEY=your-generated-secret-key-here

# Ollama settings (defaults should work if Ollama is running locally)
OLLAMA_BASE_URL=http://localhost:11434
```

### 6. Run Database Migrations

Initialize the database schema:

```bash
alembic upgrade head
```

Or use the setup script:

```bash
python scripts/setup_database.py
```

This will:
- Create all database tables
- Enable pgvector extension
- Create an initial superuser account (username: `admin`, password: `admin123`)

**⚠️ IMPORTANT:** Change the default admin password after first login!

### 7. Install and Configure Ollama

#### 7.1 Start Ollama Service

**On Windows/Mac:**
- Ollama should start automatically after installation
- Or run: `ollama serve`

**On Linux:**
```bash
ollama serve
```

#### 7.2 Pull Required Models

Open a new terminal (keep Ollama running) and pull the models:

```bash
# Embedding model (for text vectorization)
ollama pull nomic-embed-text

# Chat model (for generating responses)
ollama pull llama2

# Vision model (for image analysis)
ollama pull llava
```

**Note:** These models are large (several GB each) and will take time to download.

#### 7.3 Verify Models

```bash
ollama list
```

You should see:
- nomic-embed-text
- llama2
- llava

### 8. Verify Installation

#### 8.1 Test Configuration

```bash
python -c "from app.config import settings; print('✓ Configuration loaded successfully')"
```

#### 8.2 Test Database Connection

```bash
python -c "from app.database import engine; engine.connect(); print('✓ Database connection successful')"
```

#### 8.3 Test Ollama Connection

```bash
curl http://localhost:11434/api/tags
```

Should return JSON with available models.

### 9. Start the Application

**Using the start script (recommended):**

**On Windows:**
```bash
scripts\start.bat
```

**On Linux/Mac:**
```bash
chmod +x scripts/start.sh
./scripts/start.sh
```

**Or manually:**
```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 10. Access the Application

- **API**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

## Troubleshooting

### Issue: "ModuleNotFoundError"

**Solution:** Make sure virtual environment is activated and dependencies are installed:
```bash
# Activate venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
```

### Issue: "Connection refused" to PostgreSQL

**Solution:** 
1. Check if PostgreSQL is running: `pg_isready`
2. Verify connection settings in `.env`
3. Check PostgreSQL logs for errors

### Issue: "Connection refused" to Ollama

**Solution:**
1. Check if Ollama is running: `curl http://localhost:11434/api/tags`
2. Start Ollama: `ollama serve`
3. Verify models are pulled: `ollama list`

### Issue: "pgvector extension not found"

**Solution:**
1. Install pgvector for PostgreSQL:
   - **Ubuntu/Debian:** `sudo apt install postgresql-14-pgvector`
   - **Mac:** `brew install pgvector`
   - **Windows:** Download from https://github.com/pgvector/pgvector/releases
2. Enable in database: `CREATE EXTENSION vector;`

### Issue: Alembic migration errors

**Solution:**
1. Drop and recreate database:
   ```sql
   DROP DATABASE privacy_rag_chatbot;
   CREATE DATABASE privacy_rag_chatbot;
   ```
2. Run migrations again: `alembic upgrade head`

## Next Steps

After successful installation:

1. **Change default admin password** (see API documentation)
2. **Create regular user accounts**
3. **Upload test documents**
4. **Try querying your documents**

## Security Recommendations

1. **Change default passwords immediately**
2. **Use strong SECRET_KEY** (generate with: `python -c "import secrets; print(secrets.token_hex(32))"`)
3. **Keep PostgreSQL password secure**
4. **Run on local network only** (do not expose to internet)
5. **Configure firewall** to block external connections
6. **Regular backups** of PostgreSQL database

## Performance Tuning

For better performance:

1. **Increase PostgreSQL shared_buffers** (in postgresql.conf)
2. **Adjust chunk_size and chunk_overlap** (in .env)
3. **Use faster Ollama models** for quicker responses
4. **Add more RAM** for larger document collections

## Support

If you encounter issues not covered here:

1. Check the logs: `tail -f logs/app.log`
2. Review PostgreSQL logs
3. Check Ollama logs
4. Open an issue on the repository

## Uninstallation

To completely remove the system:

1. Deactivate virtual environment: `deactivate`
2. Delete project directory
3. Drop database: `DROP DATABASE privacy_rag_chatbot;`
4. Remove PostgreSQL user: `DROP USER chatbot_user;`
5. Uninstall Ollama (optional)
