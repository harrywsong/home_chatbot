"""Main FastAPI application entry point."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings

# Create FastAPI application
app = FastAPI(
    title="Privacy-Focused RAG Chatbot",
    description="Local-first multi-modal document processing system with strict privacy guarantees",
    version="1.0.0"
)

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
from app.routes import auth

app.include_router(auth.router, prefix="/auth", tags=["authentication"])

# Additional routers will be added in later tasks
# from app.routes import documents, query, share_codes, admin
# app.include_router(documents.router, prefix="/documents", tags=["documents"])
# app.include_router(query.router, prefix="/query", tags=["query"])
# app.include_router(share_codes.router, prefix="/share-codes", tags=["share-codes"])
# app.include_router(admin.router, prefix="/admin", tags=["admin"])
