# Deployment Guide - Privacy-Focused RAG Chatbot

This guide covers deploying the Privacy-Focused RAG Chatbot system with emphasis on privacy, security, and local-only operation.

## Table of Contents

1. [Overview](#overview)
2. [System Requirements](#system-requirements)
3. [Ollama Installation and Configuration](#ollama-installation-and-configuration)
4. [Environment Configuration](#environment-configuration)
5. [Running the Application](#running-the-application)
6. [Firewall Configuration for Privacy](#firewall-configuration-for-privacy)
7. [Production Deployment](#production-deployment)
8. [Monitoring and Maintenance](#monitoring-and-maintenance)
9. [Backup and Recovery](#backup-and-recovery)
10. [Troubleshooting](#troubleshooting)

---

## Overview

The Privacy-Focused RAG Chatbot is designed to run entirely on local infrastructure with **no internet access** for document processing. This deployment guide ensures your system maintains strict privacy guarantees.

### Key Privacy Features

- ✅ All AI processing occurs locally using Ollama
- ✅ No external API calls or internet connections
- ✅ Complete data isolation per user
- ✅ Comprehensive audit logging
- ✅ Time-limited document sharing
- ✅ Encrypted password storage

---

## System Requirements

### Minimum Requirements

- **CPU**: 4 cores (x86_64 or ARM64)
- **RAM**: 8 GB
- **Storage**: 50 GB free space
- **OS**: Linux, macOS, or Windows 10+
- **Network**: Local network only (no internet required)

### Recommended Requirements

- **CPU**: 8+ cores
- **RAM**: 16 GB or more
- **Storage**: 100 GB+ SSD
- **OS**: Ubuntu 22.04 LTS or similar
- **Network**: Isolated local network

### Software Requirements

- Python 3.10 or higher
- PostgreSQL 14+ with pgvector extension
- Ollama (latest version)

---

## Ollama Installation and Configuration

Ollama is the local AI service that powers document processing, embeddings, and natural language generation.

### 1. Install Ollama

#### Linux

```bash
curl -fsSL https://ollama.ai/install.sh | sh
```

#### macOS

```bash
brew install ollama
```

#### Windows

Download and install from: https://ollama.ai/download/windows

### 2. Start Ollama Service

#### Linux (systemd)

```bash
# Start service
sudo systemctl start ollama

# Enable on boot
sudo systemctl enable ollama

# Check status
sudo systemctl status ollama
```

#### macOS

```bash
# Start service
brew services start ollama

# Check status
brew services list
```

#### Windows

Ollama runs as a Windows service automatically after installation.

#### Manual Start (All Platforms)

```bash
ollama serve
```

### 3. Download Required Models

The system requires three Ollama models:

```bash
# Embedding model (for text vectorization)
# Size: ~274 MB
ollama pull nomic-embed-text

# Chat model (for generating responses)
# Size: ~3.8 GB (llama2) or ~4.1 GB (llama2:13b for better quality)
ollama pull llama2

# Vision model (for image analysis)
# Size: ~4.7 GB
ollama pull llava
```

**Alternative Models:**

For better quality (requires more RAM):
```bash
ollama pull llama2:13b        # Better chat responses
ollama pull llava:13b         # Better image analysis
```

For faster responses (lower quality):
```bash
ollama pull llama2:7b-chat-q4_0   # Quantized, faster
```

### 4. Verify Ollama Installation

```bash
# List installed models
ollama list

# Test embedding model
curl http://localhost:11434/api/embeddings -d '{
  "model": "nomic-embed-text",
  "prompt": "test"
}'

# Test chat model
ollama run llama2 "Hello, how are you?"
```

### 5. Configure Ollama for Local-Only Access

Edit Ollama configuration to ensure it only listens on localhost:

#### Linux

Edit `/etc/systemd/system/ollama.service`:

```ini
[Service]
Environment="OLLAMA_HOST=127.0.0.1:11434"
```

Reload and restart:
```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
```

#### macOS/Windows

Set environment variable:
```bash
export OLLAMA_HOST=127.0.0.1:11434
```

### 6. Ollama Performance Tuning

#### Adjust Context Window

For longer documents:
```bash
export OLLAMA_NUM_CTX=4096  # Default is 2048
```

#### Adjust GPU Usage

If you have a GPU:
```bash
export OLLAMA_NUM_GPU=1
```

#### Adjust Thread Count

For better CPU utilization:
```bash
export OLLAMA_NUM_THREAD=8  # Match your CPU cores
```

---

## Environment Configuration

### 1. Create Environment File

Copy the example configuration:

```bash
cp .env.example .env
```

### 2. Configure Database Connection

Edit `.env`:

```env
# PostgreSQL connection
DATABASE_URL=postgresql://chatbot_user:your_secure_password@localhost:5432/privacy_rag_chatbot
```

**Security Note:** Use a strong password for the database user.

### 3. Configure Ollama Connection

```env
# Ollama service URL (local only)
OLLAMA_BASE_URL=http://127.0.0.1:11434

# Model names
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
OLLAMA_CHAT_MODEL=llama2
OLLAMA_VISION_MODEL=llava

# Model parameters
OLLAMA_TEMPERATURE=0.7
OLLAMA_NUM_CTX=2048
```

### 4. Configure Security Settings

```env
# Generate a secure secret key:
# python -c "import secrets; print(secrets.token_hex(32))"
SECRET_KEY=your-generated-secret-key-here

# Password hashing (higher = more secure but slower)
BCRYPT_COST_FACTOR=12

# Session expiration (in hours)
SESSION_EXPIRATION_HOURS=24
```

### 5. Configure File Upload Limits

```env
# Maximum file sizes (in MB)
MAX_FILE_SIZE_MB=100
MAX_IMAGE_SIZE_MB=10

# Supported file types
ALLOWED_FILE_TYPES=pdf,docx,xlsx,txt,png,jpg,jpeg,gif,bmp
```

### 6. Configure Document Processing

```env
# Text chunking parameters
CHUNK_SIZE=1000
CHUNK_OVERLAP=200

# Vector search parameters
MAX_SEARCH_RESULTS=50
SIMILARITY_THRESHOLD=0.7
```

### 7. Configure Logging

```env
# Log level (DEBUG, INFO, WARNING, ERROR)
LOG_LEVEL=INFO

# Log file location
LOG_FILE=logs/app.log
```

### 8. Verify Configuration

```bash
# Test configuration loading
python -c "from app.config import settings; print('✓ Configuration valid')"
```

---

## Running the Application

### Development Mode

For testing and development:

```bash
# Activate virtual environment
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Start with auto-reload
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Access at: http://localhost:8000

### Production Mode

For production deployment:

```bash
# Start with multiple workers
uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000 \
  --workers 4 \
  --log-level info \
  --access-log
```

### Using Gunicorn (Recommended for Production)

Install Gunicorn:
```bash
pip install gunicorn
```

Run with Gunicorn:
```bash
gunicorn app.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 127.0.0.1:8000 \
  --access-logfile logs/access.log \
  --error-logfile logs/error.log \
  --log-level info
```

### Running as a System Service (Linux)

Create `/etc/systemd/system/privacy-rag-chatbot.service`:

```ini
[Unit]
Description=Privacy-Focused RAG Chatbot
After=network.target postgresql.service ollama.service

[Service]
Type=notify
User=chatbot
Group=chatbot
WorkingDirectory=/opt/privacy-rag-chatbot
Environment="PATH=/opt/privacy-rag-chatbot/venv/bin"
ExecStart=/opt/privacy-rag-chatbot/venv/bin/gunicorn app.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 127.0.0.1:8000 \
  --access-logfile /var/log/privacy-rag-chatbot/access.log \
  --error-logfile /var/log/privacy-rag-chatbot/error.log
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable privacy-rag-chatbot
sudo systemctl start privacy-rag-chatbot
sudo systemctl status privacy-rag-chatbot
```

### Running with Docker

See `DOCKER_DEPLOYMENT.md` for containerized deployment.

---

## Firewall Configuration for Privacy

**CRITICAL:** Configure your firewall to ensure no external internet access for document processing.

### 1. Block Outbound Internet Access

#### Linux (iptables)

```bash
# Allow localhost communication
sudo iptables -A OUTPUT -o lo -j ACCEPT

# Allow local network (adjust subnet as needed)
sudo iptables -A OUTPUT -d 192.168.0.0/16 -j ACCEPT
sudo iptables -A OUTPUT -d 10.0.0.0/8 -j ACCEPT

# Block all other outbound traffic
sudo iptables -A OUTPUT -j DROP

# Save rules
sudo iptables-save > /etc/iptables/rules.v4
```

#### Linux (ufw)

```bash
# Enable firewall
sudo ufw enable

# Allow local network
sudo ufw allow from 192.168.0.0/16

# Deny all outbound by default
sudo ufw default deny outgoing
sudo ufw default deny incoming

# Allow localhost
sudo ufw allow out on lo
```

#### macOS (pf)

Create `/etc/pf.conf`:

```
# Block all outbound except localhost and local network
block out all
pass out on lo0 all
pass out to 192.168.0.0/16
pass out to 10.0.0.0/8
```

Enable:
```bash
sudo pfctl -e -f /etc/pf.conf
```

#### Windows Firewall

```powershell
# Block outbound for Python
New-NetFirewallRule -DisplayName "Block Python Internet" `
  -Direction Outbound `
  -Program "C:\path\to\python.exe" `
  -Action Block `
  -RemoteAddress Internet

# Allow local network
New-NetFirewallRule -DisplayName "Allow Python Local" `
  -Direction Outbound `
  -Program "C:\path\to\python.exe" `
  -Action Allow `
  -RemoteAddress LocalSubnet
```

### 2. Restrict Application to Localhost

Configure the application to only listen on localhost:

```bash
# In .env or command line
HOST=127.0.0.1
PORT=8000
```

### 3. Verify Network Isolation

Test that external connections are blocked:

```bash
# Should fail (timeout)
curl https://www.google.com

# Should succeed (local)
curl http://localhost:8000/health
```

### 4. Monitor Network Connections

```bash
# Linux
sudo netstat -tuln | grep python

# macOS
sudo lsof -i -P | grep python

# Windows
netstat -ano | findstr python
```

### 5. Application-Level Network Monitoring

The application includes built-in network monitoring (see `app/middleware/security.py`):

- Logs all network connection attempts
- Blocks external connections
- Alerts on suspicious activity

Check logs:
```bash
tail -f logs/security.log
```

---

## Production Deployment

### 1. Reverse Proxy Setup (Optional)

If you need to access the API from other devices on your local network, use a reverse proxy:

#### Nginx Configuration

```nginx
server {
    listen 80;
    server_name chatbot.local;

    # Restrict to local network
    allow 192.168.0.0/16;
    deny all;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        
        # Increase timeouts for large file uploads
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        client_max_body_size 100M;
    }
}
```

### 2. SSL/TLS Configuration (Local Network)

For encrypted communication on local network:

```bash
# Generate self-signed certificate
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout /etc/ssl/private/chatbot.key \
  -out /etc/ssl/certs/chatbot.crt
```

Update Nginx:
```nginx
server {
    listen 443 ssl;
    ssl_certificate /etc/ssl/certs/chatbot.crt;
    ssl_certificate_key /etc/ssl/private/chatbot.key;
    # ... rest of config
}
```

### 3. Database Optimization

#### PostgreSQL Configuration

Edit `postgresql.conf`:

```ini
# Memory settings
shared_buffers = 2GB
effective_cache_size = 6GB
maintenance_work_mem = 512MB
work_mem = 64MB

# Connection settings
max_connections = 100

# Performance settings
random_page_cost = 1.1  # For SSD
effective_io_concurrency = 200

# Vector search optimization
max_parallel_workers_per_gather = 4
```

Restart PostgreSQL:
```bash
sudo systemctl restart postgresql
```

### 4. Backup Strategy

#### Automated Database Backups

Create `/usr/local/bin/backup-chatbot-db.sh`:

```bash
#!/bin/bash
BACKUP_DIR="/var/backups/privacy-rag-chatbot"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/backup_$DATE.sql.gz"

mkdir -p $BACKUP_DIR

# Backup database
pg_dump -U chatbot_user privacy_rag_chatbot | gzip > $BACKUP_FILE

# Keep only last 7 days
find $BACKUP_DIR -name "backup_*.sql.gz" -mtime +7 -delete

echo "Backup completed: $BACKUP_FILE"
```

Schedule with cron:
```bash
# Daily backup at 2 AM
0 2 * * * /usr/local/bin/backup-chatbot-db.sh
```

### 5. Log Rotation

Create `/etc/logrotate.d/privacy-rag-chatbot`:

```
/var/log/privacy-rag-chatbot/*.log {
    daily
    rotate 14
    compress
    delaycompress
    notifempty
    create 0640 chatbot chatbot
    sharedscripts
    postrotate
        systemctl reload privacy-rag-chatbot
    endscript
}
```

---

## Monitoring and Maintenance

### 1. Health Checks

```bash
# API health
curl http://localhost:8000/health

# Database health
psql -U chatbot_user -d privacy_rag_chatbot -c "SELECT 1"

# Ollama health
curl http://localhost:11434/api/tags
```

### 2. System Monitoring

Monitor key metrics:

```bash
# CPU and memory usage
htop

# Disk usage
df -h

# Database size
psql -U chatbot_user -d privacy_rag_chatbot -c "
  SELECT pg_size_pretty(pg_database_size('privacy_rag_chatbot'))
"

# Active connections
psql -U chatbot_user -d privacy_rag_chatbot -c "
  SELECT count(*) FROM pg_stat_activity
"
```

### 3. Application Logs

```bash
# Application logs
tail -f logs/app.log

# Error logs
tail -f logs/error.log

# Audit logs (via database)
psql -U chatbot_user -d privacy_rag_chatbot -c "
  SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT 10
"
```

### 4. Performance Monitoring

```bash
# Query performance
psql -U chatbot_user -d privacy_rag_chatbot -c "
  SELECT query, calls, total_time, mean_time 
  FROM pg_stat_statements 
  ORDER BY total_time DESC 
  LIMIT 10
"

# Vector search performance
psql -U chatbot_user -d privacy_rag_chatbot -c "
  SELECT count(*) as total_chunks, 
         pg_size_pretty(pg_total_relation_size('vector_chunks')) as size
  FROM vector_chunks
"
```

### 5. Maintenance Tasks

#### Vacuum Database

```bash
# Analyze and vacuum
psql -U chatbot_user -d privacy_rag_chatbot -c "VACUUM ANALYZE"

# Full vacuum (requires downtime)
psql -U chatbot_user -d privacy_rag_chatbot -c "VACUUM FULL"
```

#### Reindex Vector Search

```bash
psql -U chatbot_user -d privacy_rag_chatbot -c "
  REINDEX INDEX vector_chunks_embedding_idx
"
```

#### Clean Up Old Audit Logs

```bash
psql -U chatbot_user -d privacy_rag_chatbot -c "
  DELETE FROM audit_logs 
  WHERE timestamp < NOW() - INTERVAL '90 days'
"
```

---

## Backup and Recovery

### Database Backup

```bash
# Full backup
pg_dump -U chatbot_user privacy_rag_chatbot > backup.sql

# Compressed backup
pg_dump -U chatbot_user privacy_rag_chatbot | gzip > backup.sql.gz

# Backup specific tables
pg_dump -U chatbot_user -t users -t documents privacy_rag_chatbot > backup.sql
```

### Database Restore

```bash
# Restore from backup
psql -U chatbot_user privacy_rag_chatbot < backup.sql

# Restore from compressed backup
gunzip -c backup.sql.gz | psql -U chatbot_user privacy_rag_chatbot
```

### File Backup

Backup uploaded documents (if storing files):

```bash
# Backup uploads directory
tar -czf uploads_backup.tar.gz uploads/

# Restore
tar -xzf uploads_backup.tar.gz
```

---

## Troubleshooting

### Issue: Ollama Connection Failed

**Symptoms:** "AI service unavailable" errors

**Solutions:**
1. Check Ollama is running: `curl http://localhost:11434/api/tags`
2. Restart Ollama: `sudo systemctl restart ollama`
3. Check Ollama logs: `journalctl -u ollama -f`
4. Verify models are downloaded: `ollama list`

### Issue: Slow Query Performance

**Symptoms:** Queries take >10 seconds

**Solutions:**
1. Check vector index: `\d+ vector_chunks` in psql
2. Rebuild index: `REINDEX INDEX vector_chunks_embedding_idx`
3. Increase `shared_buffers` in PostgreSQL
4. Reduce `MAX_SEARCH_RESULTS` in .env

### Issue: Out of Memory

**Symptoms:** Application crashes, OOM errors

**Solutions:**
1. Reduce Ollama context window: `OLLAMA_NUM_CTX=2048`
2. Use smaller models: `ollama pull llama2:7b`
3. Reduce worker count in Gunicorn
4. Increase system swap space

### Issue: Database Connection Pool Exhausted

**Symptoms:** "Too many connections" errors

**Solutions:**
1. Increase `max_connections` in postgresql.conf
2. Reduce worker count
3. Check for connection leaks in logs
4. Restart application

### Issue: File Upload Fails

**Symptoms:** 413 Request Entity Too Large

**Solutions:**
1. Increase `MAX_FILE_SIZE_MB` in .env
2. Increase `client_max_body_size` in Nginx
3. Check disk space: `df -h`

---

## Security Checklist

- [ ] Changed default admin password
- [ ] Generated secure SECRET_KEY
- [ ] Configured firewall to block external access
- [ ] Application only listens on localhost
- [ ] PostgreSQL only accepts local connections
- [ ] Ollama only accepts local connections
- [ ] SSL/TLS enabled for local network access
- [ ] Regular database backups configured
- [ ] Log rotation configured
- [ ] Audit logs monitored regularly
- [ ] System updates applied regularly

---

## Performance Tuning Checklist

- [ ] PostgreSQL shared_buffers optimized
- [ ] Vector search index created
- [ ] Appropriate Ollama models selected
- [ ] Worker count matches CPU cores
- [ ] Chunk size optimized for documents
- [ ] Database vacuumed regularly
- [ ] Logs rotated to prevent disk fill

---

## Support

For deployment issues:

1. Check application logs: `logs/app.log`
2. Check system logs: `journalctl -u privacy-rag-chatbot`
3. Check PostgreSQL logs: `/var/log/postgresql/`
4. Check Ollama logs: `journalctl -u ollama`
5. Review this documentation
6. Open an issue on the repository

---

**Validates Requirements:** 11.1, 11.2, 11.3, 11.4
