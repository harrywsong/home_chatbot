"""Application configuration management."""
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Database
    database_url: str = Field(
        default="postgresql://chatbot_user:password@localhost:5432/privacy_rag_chatbot",
        alias="DATABASE_URL"
    )
    
    # Ollama
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    ollama_embedding_model: str = Field(default="nomic-embed-text", alias="OLLAMA_EMBEDDING_MODEL")
    ollama_chat_model: str = Field(default="llama2", alias="OLLAMA_CHAT_MODEL")
    ollama_vision_model: str = Field(default="llava", alias="OLLAMA_VISION_MODEL")
    
    # Security
    secret_key: str = Field(default="change-me-in-production", alias="SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    jwt_expiration_hours: int = Field(default=24, alias="JWT_EXPIRATION_HOURS")
    bcrypt_cost_factor: int = Field(default=12, alias="BCRYPT_COST_FACTOR")
    
    # Application
    max_file_size_mb: int = Field(default=100, alias="MAX_FILE_SIZE_MB")
    max_image_size_mb: int = Field(default=10, alias="MAX_IMAGE_SIZE_MB")
    chunk_size: int = Field(default=1000, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=200, alias="CHUNK_OVERLAP")
    max_query_results: int = Field(default=50, alias="MAX_QUERY_RESULTS")
    
    # Session
    session_expiration_hours: int = Field(default=24, alias="SESSION_EXPIRATION_HOURS")
    
    # Share Codes
    share_code_length: int = Field(default=12, alias="SHARE_CODE_LENGTH")
    share_code_refresh_time: str = Field(default="00:00:00", alias="SHARE_CODE_REFRESH_TIME")
    share_code_timezone: str = Field(default="US/Eastern", alias="SHARE_CODE_TIMEZONE")
    
    # Rate Limiting
    auth_max_attempts: int = Field(default=5, alias="AUTH_MAX_ATTEMPTS")
    auth_window_seconds: int = Field(default=300, alias="AUTH_WINDOW_SECONDS")
    auth_lockout_seconds: int = Field(default=900, alias="AUTH_LOCKOUT_SECONDS")
    
    class Config:
        env_file = ".env"
        case_sensitive = False
        extra = "ignore"  # Ignore extra fields from .env


# Global settings instance
settings = Settings()
