# Docker Deployment Guide

This guide covers deploying the Privacy-Focused RAG Chatbot using Docker, with specific instructions for Raspberry Pi deployment.

## Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- At least 4GB RAM (8GB recommended for Raspberry Pi 5)
- 20GB free disk space (for models and data)

## Quick Start

### 1. Initial Setup

Run the setup script to configure your environment:

```bash
./scripts/docker-setup.sh
```

This script will:
- Create `.env` file with generated secrets
- Create necessary directories
- Detect Raspberry Pi and suggest optimal models
- Optionally pull Docker images and download Ollama models

### 2. Configure Environment

Edit `.env` file and verify/update:
- `POSTGRES_PASSWORD` - Database password (auto-generated)
- `SECRET_KEY` - Application secret key (auto-generated)
- `OLLAMA_MODEL` - Language model to use
- `APP_PORT` - Port to expose (default: 8000)

### 3. Run Database Migrations

```bash
docker compose run --rm app alembic upgrade head
```

### 4. Start Services

```bash
./scripts/docker-start.sh
```

Or manually:

```bash
docker compose up -d
```

### 5. Access Application

Open your browser to: `http://localhost:8000`

Or from another device on your network: `http://<raspberry-pi-ip>:8000`

## Raspberry Pi Specific Instructions

### Raspberry Pi 4 (4GB RAM)

Use lightweight models in `.env`:

```env
OLLAMA_MODEL=phi
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
OLLAMA_VISION_MODEL=llava:7b-q4_0
MAX_QUERY_RESULTS=25
```

### Raspberry Pi 5 (8GB RAM)

Can use standard models:

```env
OLLAMA_MODEL=llama2:7b
OLLAMA_EMBEDDING_MODEL=nomic-embed-text
OLLAMA_VISION_MODEL=llava
MAX_QUERY_RESULTS=50
```

For GPU acceleration (Raspberry Pi 5), uncomment in `docker-compose.yml`:

```yaml
ollama:
  devices:
    - /dev/dri:/dev/dri
```

### Resource Optimization

The `docker-compose.yml` includes memory limits optimized for Raspberry Pi:
- PostgreSQL: 512MB limit
- Ollama: 2GB limit
- App: 1GB limit

Adjust these in `docker-compose.yml` under `deploy.resources.limits` if needed.

## Architecture

### Services

1. **postgres** - PostgreSQL 14 with pgvector extension
   - Internal network only (no internet access)
   - Persistent volume for data

2. **ollama** - Local LLM service
   - Internal network only (no internet access)
   - Persistent volume for models

3. **app** - FastAPI application
   - Exposed on port 8000
   - Connects to both internal and external networks

### Network Isolation

The Docker setup enforces privacy through network isolation:

- **Internal Network** (`internal: true`)
  - PostgreSQL and Ollama are on this network
  - No internet access possible
  - Only app can communicate with these services

- **External Network**
  - Only the app service is connected
  - Allows incoming connections to the API
  - No direct access to database or Ollama

This ensures your documents and data never leave your local network.

## Common Operations

### View Logs

```bash
# All services
docker compose logs -f

# Specific service
docker compose logs -f app
docker compose logs -f ollama
docker compose logs -f postgres
```

### Restart Services

```bash
# Restart all
docker compose restart

# Restart specific service
docker compose restart app
```

### Stop Services

```bash
./scripts/docker-stop.sh
```

Or manually:

```bash
docker compose down
```

### Update Application

```bash
# Pull latest changes
git pull

# Rebuild and restart
docker compose up -d --build
```

### Backup Data

```bash
# Backup database
docker compose exec postgres pg_dump -U raguser privacy_rag > backup.sql

# Backup volumes
docker run --rm -v privacy-rag-chatbot_postgres_data:/data -v $(pwd):/backup ubuntu tar czf /backup/postgres_backup.tar.gz /data
docker run --rm -v privacy-rag-chatbot_ollama_data:/data -v $(pwd):/backup ubuntu tar czf /backup/ollama_backup.tar.gz /data
```

### Restore Data

```bash
# Restore database
cat backup.sql | docker compose exec -T postgres psql -U raguser privacy_rag
```

## Downloading Ollama Models

### During Setup

The setup script can download models automatically.

### Manual Download

```bash
# Start Ollama service
docker compose up -d ollama

# Download models
docker compose exec ollama ollama pull llama2
docker compose exec ollama ollama pull nomic-embed-text
docker compose exec ollama ollama pull llava

# List downloaded models
docker compose exec ollama ollama list
```

### Using Setup Profile

```bash
docker compose --profile setup up ollama-setup
```

## Troubleshooting

### Service Won't Start

Check logs:
```bash
docker compose logs <service-name>
```

### Out of Memory (Raspberry Pi)

1. Use smaller models (phi, tinyllama)
2. Reduce memory limits in docker-compose.yml
3. Enable swap space on Raspberry Pi

### Ollama Models Not Downloading

1. Ensure Ollama service is running: `docker compose ps`
2. Check Ollama logs: `docker compose logs ollama`
3. Manually pull models: `docker compose exec ollama ollama pull <model>`

### Database Connection Issues

1. Check PostgreSQL is healthy: `docker compose ps`
2. Verify DATABASE_URL in .env
3. Check PostgreSQL logs: `docker compose logs postgres`

### Port Already in Use

Change `APP_PORT` in `.env` to a different port (e.g., 8080)

## Security Considerations

1. **Change Default Passwords**: Always update `POSTGRES_PASSWORD` and `SECRET_KEY` in `.env`
2. **Firewall**: Configure firewall to only allow access from your local network
3. **HTTPS**: Consider adding a reverse proxy (nginx) with SSL for production
4. **Backups**: Regularly backup your data volumes
5. **Updates**: Keep Docker images updated for security patches

## Performance Tuning

### For Raspberry Pi 4

```env
# Use quantized models
OLLAMA_MODEL=llama2:7b-q4_0
CHUNK_SIZE=500
MAX_QUERY_RESULTS=25
```

### For Raspberry Pi 5

```env
# Can use larger models
OLLAMA_MODEL=llama2:13b
CHUNK_SIZE=1000
MAX_QUERY_RESULTS=50
```

### Enable Swap (if needed)

```bash
sudo dphys-swapfile swapoff
sudo nano /etc/dphys-swapfile
# Set CONF_SWAPSIZE=2048
sudo dphys-swapfile setup
sudo dphys-swapfile swapon
```

## Monitoring

### Check Resource Usage

```bash
docker stats
```

### Check Service Health

```bash
docker compose ps
```

### Application Health Endpoint

```bash
curl http://localhost:8000/health
```

## Uninstall

To completely remove the application and all data:

```bash
# Stop and remove containers, networks, and volumes
docker compose down -v

# Remove images
docker rmi $(docker images 'privacy-rag-*' -q)

# Remove directories
rm -rf uploads logs
```

## Support

For issues or questions:
1. Check logs: `docker compose logs -f`
2. Review this documentation
3. Check Docker and Ollama documentation
4. Verify Raspberry Pi has sufficient resources
