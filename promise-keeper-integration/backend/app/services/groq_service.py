import logging
import time

import httpx

from app.core.config import get_settings
from app.services.ai_exceptions import (
    AIAuthError,
    AIConfigurationError,
    AIServiceUnavailableError,
    AITimeoutError,
)

logger = logging.getLogger(__name__)

GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"
_http_client: httpx.Client | None = None
_sdk_client = None


def get_groq_http_client() -> httpx.Client:
    global _http_client
    settings = get_settings()
    if _http_client is None:
        _http_client = httpx.Client(timeout=settings.ai_timeout_seconds)
    return _http_client


def get_groq_client():
    """Return configured Groq SDK client if available, or HTTP client."""
    global _sdk_client
    settings = get_settings()
    if not settings.ai_configured:
        raise AIConfigurationError("GROQ_API_KEY is not configured.")
    try:
        from groq import Groq
        if _sdk_client is None:
            _sdk_client = Groq(
                api_key=settings.groq_api_key,
                timeout=settings.ai_timeout_seconds,
                max_retries=0,
            )
        return _sdk_client
    except ImportError:
        return get_groq_http_client()


def generate_ai_response(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.3,
) -> str:
    if not system_prompt or not system_prompt.strip():
        raise ValueError("System prompt cannot be empty.")
    if not user_message or not user_message.strip():
        raise ValueError("User message cannot be empty.")

    settings = get_settings()
    if not settings.ai_configured:
        raise AIConfigurationError("GROQ_API_KEY is not configured.")

    max_attempts = 1 + settings.ai_max_retries
    backoff = 0.4

    for attempt in range(1, max_attempts + 1):
        try:
            client = get_groq_client()
            if not isinstance(client, httpx.Client) and not hasattr(client, "post"):
                resp = client.chat.completions.create(
                    model=settings.groq_model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_message},
                    ],
                    temperature=temperature,
                )
                content = resp.choices[0].message.content
            else:
                http_resp = client.post(
                    GROQ_CHAT_COMPLETIONS_URL,
                    headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                    json={
                        "model": settings.groq_model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_message},
                        ],
                        "temperature": temperature,
                    },
                )
                if http_resp.status_code in (401, 403):
                    raise AIAuthError("Groq authentication failed.")
                if http_resp.status_code == 429 or http_resp.status_code >= 500:
                    raise AIServiceUnavailableError(f"Groq transient status {http_resp.status_code}")
                if http_resp.status_code >= 400:
                    raise ValueError(f"Groq rejected request with status {http_resp.status_code}")
                data = http_resp.json()
                content = data["choices"][0]["message"]["content"]

            if not isinstance(content, str) or not content.strip():
                raise AIServiceUnavailableError("Groq returned an empty response.")
            return content.strip()

        except (AIConfigurationError, AIAuthError, ValueError):
            raise
        except httpx.TimeoutException as exc:
            logger.warning("Groq request timeout on attempt %s/%s", attempt, max_attempts)
            if attempt == max_attempts:
                raise AITimeoutError("Groq request timed out.") from exc
        except (httpx.TransportError, AIServiceUnavailableError) as exc:
            logger.warning("Groq transient error on attempt %s/%s: %s", attempt, max_attempts, type(exc).__name__)
            if attempt == max_attempts:
                raise AIServiceUnavailableError("Groq service is temporarily unavailable.") from exc
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            if status_code in (401, 403):
                raise AIAuthError("Groq authentication failed.") from exc
            if "timeout" in type(exc).__name__.lower():
                if attempt == max_attempts:
                    raise AITimeoutError("Groq request timed out.") from exc
            elif attempt == max_attempts:
                logger.warning("Groq request failed (%s)", type(exc).__name__)
                raise AIServiceUnavailableError("Groq service is temporarily unavailable.") from exc

        time.sleep(backoff * (2 ** (attempt - 1)))

    raise AIServiceUnavailableError("Groq service is temporarily unavailable.")


def close_groq_client() -> None:
    global _http_client, _sdk_client
    if _sdk_client is not None:
        _sdk_client.close()
        _sdk_client = None
    if _http_client is not None:
        _http_client.close()
        _http_client = None
