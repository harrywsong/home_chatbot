"""Ollama client wrapper for local AI model interactions."""
import httpx
import base64
import logging
from typing import List, Optional, Dict, Any
from app.config import settings
from app.services.network_monitor import network_monitor

logger = logging.getLogger(__name__)


class OllamaServiceUnavailableError(Exception):
    """Raised when Ollama service is not available."""
    pass


class OllamaClient:
    """Client for interacting with local Ollama service."""
    
    def __init__(self, base_url: Optional[str] = None):
        """
        Initialize Ollama client.
        
        Args:
            base_url: Ollama service URL (defaults to settings.ollama_base_url)
        """
        self.base_url = base_url or settings.ollama_base_url
        self.embedding_model = settings.ollama_embedding_model
        self.chat_model = settings.ollama_chat_model
        self.vision_model = settings.ollama_vision_model
        self.timeout = 60.0  # 60 second timeout for requests
    
    def _make_request(
        self, 
        endpoint: str, 
        payload: Dict[str, Any],
        timeout: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        Make HTTP request to Ollama service.
        
        Args:
            endpoint: API endpoint path
            payload: Request payload
            timeout: Request timeout in seconds (defaults to self.timeout)
            
        Returns:
            Response JSON data
            
        Raises:
            OllamaServiceUnavailableError: If service is not reachable
        """
        url = f"{self.base_url}{endpoint}"
        request_timeout = timeout or self.timeout
        
        # Validate network connection is local only
        if not network_monitor.validate_connection(url):
            logger.error(f"SECURITY: Blocked non-local Ollama connection to {url}")
            raise OllamaServiceUnavailableError(
                f"Connection to {url} blocked by network monitor. "
                f"Only local connections are allowed for privacy."
            )
        
        network_monitor.log_connection_attempt(url, True, context="ollama_request")
        
        try:
            with httpx.Client(timeout=request_timeout) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                return response.json()
        except httpx.ConnectError as e:
            raise OllamaServiceUnavailableError(
                f"Cannot connect to Ollama service at {self.base_url}. "
                f"Ensure Ollama is running locally."
            ) from e
        except httpx.TimeoutException as e:
            raise OllamaServiceUnavailableError(
                f"Ollama service request timed out after {request_timeout} seconds."
            ) from e
        except httpx.HTTPStatusError as e:
            raise OllamaServiceUnavailableError(
                f"Ollama service returned error: {e.response.status_code} - {e.response.text}"
            ) from e
        except Exception as e:
            raise OllamaServiceUnavailableError(
                f"Unexpected error communicating with Ollama: {str(e)}"
            ) from e
    
    def generate_embedding(self, text: str, model: Optional[str] = None) -> List[float]:
        """
        Generate vector embedding for text using Ollama.
        
        Args:
            text: Text to embed
            model: Model name (defaults to settings.ollama_embedding_model)
            
        Returns:
            Vector embedding as list of floats
            
        Raises:
            OllamaServiceUnavailableError: If service is not available
            ValueError: If text is empty
        """
        if not text or not text.strip():
            raise ValueError("Text cannot be empty")
        
        model_name = model or self.embedding_model
        
        payload = {
            "model": model_name,
            "prompt": text
        }
        
        try:
            response = self._make_request("/api/embeddings", payload)
            embedding = response.get("embedding")
            
            if not embedding:
                raise OllamaServiceUnavailableError(
                    "Ollama returned empty embedding"
                )
            
            return embedding
        except OllamaServiceUnavailableError:
            raise
        except Exception as e:
            raise OllamaServiceUnavailableError(
                f"Failed to generate embedding: {str(e)}"
            ) from e
    
    def generate_response(
        self, 
        prompt: str, 
        model: Optional[str] = None,
        system_prompt: Optional[str] = None,
        temperature: float = 0.7
    ) -> str:
        """
        Generate text response using Ollama chat model.
        
        Args:
            prompt: User prompt/question
            model: Model name (defaults to settings.ollama_chat_model)
            system_prompt: Optional system prompt for context
            temperature: Sampling temperature (0.0 to 1.0)
            
        Returns:
            Generated text response
            
        Raises:
            OllamaServiceUnavailableError: If service is not available
            ValueError: If prompt is empty
        """
        if not prompt or not prompt.strip():
            raise ValueError("Prompt cannot be empty")
        
        model_name = model or self.chat_model
        
        payload = {
            "model": model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature
            }
        }
        
        if system_prompt:
            payload["system"] = system_prompt
        
        try:
            response = self._make_request("/api/generate", payload)
            generated_text = response.get("response", "")
            
            if not generated_text:
                raise OllamaServiceUnavailableError(
                    "Ollama returned empty response"
                )
            
            return generated_text
        except OllamaServiceUnavailableError:
            raise
        except Exception as e:
            raise OllamaServiceUnavailableError(
                f"Failed to generate response: {str(e)}"
            ) from e
    
    def analyze_image_with_vision(
        self, 
        image_data: bytes, 
        prompt: str = "Describe this image in detail.",
        model: Optional[str] = None,
        timeout: float = 30.0
    ) -> Dict[str, Any]:
        """
        Analyze image using Ollama vision model.
        
        Args:
            image_data: Raw image bytes
            prompt: Prompt for image analysis
            model: Vision model name (defaults to settings.ollama_vision_model)
            timeout: Request timeout in seconds (default 30s for vision)
            
        Returns:
            Dictionary containing:
                - description: Natural language description
                - raw_response: Full model response
                
        Raises:
            OllamaServiceUnavailableError: If service is not available
            ValueError: If image_data is empty
        """
        if not image_data:
            raise ValueError("Image data cannot be empty")
        
        model_name = model or self.vision_model
        
        # Encode image to base64
        image_base64 = base64.b64encode(image_data).decode('utf-8')
        
        payload = {
            "model": model_name,
            "prompt": prompt,
            "images": [image_base64],
            "stream": False
        }
        
        try:
            response = self._make_request("/api/generate", payload, timeout=timeout)
            description = response.get("response", "")
            
            if not description:
                raise OllamaServiceUnavailableError(
                    "Ollama vision model returned empty response"
                )
            
            return {
                "description": description,
                "raw_response": response
            }
        except OllamaServiceUnavailableError:
            raise
        except Exception as e:
            raise OllamaServiceUnavailableError(
                f"Failed to analyze image: {str(e)}"
            ) from e
    
    def check_health(self) -> bool:
        """
        Check if Ollama service is available.
        
        Returns:
            True if service is reachable, False otherwise
        """
        try:
            with httpx.Client(timeout=5.0) as client:
                response = client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False


# Global Ollama client instance
ollama_client = OllamaClient()
