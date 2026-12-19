class AIError(RuntimeError):
    """Base error for external AI and memory integration failures."""


class AIConfigurationError(AIError):
    """Raised when required API credentials or endpoints are not configured."""


class AIAuthError(AIError):
    """Raised when external provider authentication fails (401/403)."""


class AITimeoutError(AIError):
    """Raised when an external provider request exceeds timeout limits."""


class AIServiceUnavailableError(AIError):
    """Raised when an external provider returns 5xx/429 or network error."""
