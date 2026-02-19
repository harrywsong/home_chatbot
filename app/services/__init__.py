"""Services for business logic."""
from app.services.auth_service import AuthService, AuthenticationError, create_user_with_hashed_password
from app.services.authorization_service import AuthorizationService, AccessDeniedError
from app.services.decorators import get_current_user, require_role, require_superuser, require_authenticated
from app.services.data_access_service import DataAccessService
from app.services.ollama_client import OllamaClient, OllamaServiceUnavailableError, ollama_client
from app.services.share_code_service import ShareCodeService, ShareCodeError

__all__ = [
    "AuthService",
    "AuthenticationError",
    "create_user_with_hashed_password",
    "AuthorizationService",
    "AccessDeniedError",
    "get_current_user",
    "require_role",
    "require_superuser",
    "require_authenticated",
    "DataAccessService",
    "OllamaClient",
    "OllamaServiceUnavailableError",
    "ollama_client",
    "ShareCodeService",
    "ShareCodeError",
]
