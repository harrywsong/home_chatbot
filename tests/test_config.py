"""Tests for configuration management."""
import pytest
from app.config import Settings


def test_settings_defaults():
    """Test that settings have reasonable defaults."""
    settings = Settings()
    
    assert settings.jwt_algorithm == "HS256"
    assert settings.jwt_expiration_hours == 24
    assert settings.bcrypt_cost_factor >= 12
    assert settings.max_file_size_mb == 100
    assert settings.max_image_size_mb == 10
    assert settings.chunk_size == 1000
    assert settings.chunk_overlap == 200
    assert settings.max_query_results == 50


def test_settings_ollama_config():
    """Test Ollama configuration defaults."""
    settings = Settings()
    
    assert settings.ollama_base_url == "http://localhost:11434"
    assert settings.ollama_embedding_model == "nomic-embed-text"
    assert settings.ollama_chat_model == "llama2"
    assert settings.ollama_vision_model == "llava"


def test_settings_share_code_config():
    """Test share code configuration."""
    settings = Settings()
    
    assert settings.share_code_length == 12
    assert settings.share_code_refresh_time == "00:00:00"
    assert settings.share_code_timezone == "US/Eastern"
