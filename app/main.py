"""Main FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.config import settings
from app.scheduler import start_scheduler, stop_scheduler
from app.middleware import SecurityMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events."""
    # Startup: Start the background scheduler
    start_scheduler()
    yield
    # Shutdown: Stop the background scheduler
    stop_scheduler()


# Create FastAPI application
app = FastAPI(
    title="Privacy-Focused RAG Chatbot",
    description="Local-first multi-modal document processing system with strict privacy guarantees",
    version="1.0.0",
    lifespan=lifespan
)

# Add security middleware
app.add_middleware(SecurityMiddleware)

# Configure CORS for local access only
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Root endpoint for health check."""
    return {
        "message": "Privacy-Focused RAG Chatbot API",
        "status": "running",
        "version": "1.0.0"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}


# Import and include routers
from app.routes import auth, documents, query, share_codes, admin

app.include_router(auth.router, prefix="/auth", tags=["authentication"])
app.include_router(documents.router, prefix="/documents", tags=["documents"])
app.include_router(query.router, prefix="/query", tags=["query"])
app.include_router(share_codes.router, prefix="/share-codes", tags=["share-codes"])
app.include_router(admin.router, prefix="/admin", tags=["admin"])
