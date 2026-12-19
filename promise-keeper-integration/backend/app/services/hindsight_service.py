import logging
import time
from dataclasses import dataclass
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.services.ai_exceptions import (
    AIAuthError,
    AIConfigurationError,
    AIServiceUnavailableError,
    AITimeoutError,
)

logger = logging.getLogger(__name__)

_http_client: httpx.Client | None = None
_sdk_client = None


@dataclass
class MemoryItemResult:
    text: str
    tags: list[str] | None = None


@dataclass
class MemoryRecallResult:
    results: list[MemoryItemResult]


@dataclass
class MemoryReflectResult:
    text: str


def normalize_customer_tag(customer_id: int | str) -> str:
    raw = str(customer_id).strip()
    if not raw or any(ch.isspace() for ch in raw):
        raise ValueError("Invalid customer ID")
    return f"customer:{raw}"


def get_hindsight_http_client() -> httpx.Client:
    global _http_client
    settings = get_settings()
    if _http_client is None:
        _http_client = httpx.Client(timeout=settings.ai_timeout_seconds)
    return _http_client


def get_hindsight_client():
    """Return configured Hindsight SDK client if compatible, or HTTP client + bank ID."""
    global _sdk_client
    settings = get_settings()
    if not settings.hindsight_configured:
        raise AIConfigurationError("HINDSIGHT_API_KEY is not configured.")
    try:
        from hindsight_client import Hindsight
        if _sdk_client is None:
            _sdk_client = Hindsight(
                base_url=settings.hindsight_base_url,
                api_key=settings.hindsight_api_key,
                timeout=settings.ai_timeout_seconds,
            )
        return _sdk_client, settings.hindsight_bank_id
    except ImportError:
        return get_hindsight_http_client(), settings.hindsight_bank_id


def _post_hindsight(path: str, payload: dict, retryable: bool) -> dict:
    settings = get_settings()
    if not settings.hindsight_configured:
        raise AIConfigurationError("HINDSIGHT_API_KEY is not configured.")

    base_url = settings.hindsight_base_url.rstrip("/")
    url = f"{base_url}{path}"
    max_attempts = (1 + settings.ai_max_retries) if retryable else 1
    backoff = 0.4

    for attempt in range(1, max_attempts + 1):
        try:
            client = get_hindsight_http_client()
            resp = client.post(
                url,
                headers={"Authorization": f"Bearer {settings.hindsight_api_key}"},
                json=payload,
            )
            if resp.status_code in (401, 403):
                raise AIAuthError("Hindsight authentication failed.")
            if resp.status_code == 429 or resp.status_code >= 500:
                raise AIServiceUnavailableError(f"Hindsight transient status {resp.status_code}")
            if resp.status_code >= 400:
                raise ValueError(f"Hindsight rejected request with status {resp.status_code}")
            return resp.json()
        except (AIConfigurationError, AIAuthError, ValueError):
            raise
        except httpx.TimeoutException as exc:
            logger.warning("Hindsight timeout on attempt %s/%s", attempt, max_attempts)
            if attempt == max_attempts:
                raise AITimeoutError("Hindsight request timed out.") from exc
        except (httpx.TransportError, AIServiceUnavailableError) as exc:
            logger.warning("Hindsight transient error on attempt %s/%s: %s", attempt, max_attempts, type(exc).__name__)
            if attempt == max_attempts:
                raise AIServiceUnavailableError("Hindsight service is temporarily unavailable.") from exc

        time.sleep(backoff * (2 ** (attempt - 1)))

    raise AIServiceUnavailableError("Hindsight service is temporarily unavailable.")


def retain_memory(
    customer_id: int | str,
    content: str,
    context: str | None = "Customer interaction",
):
    if not content or not content.strip():
        raise ValueError("Memory content cannot be empty.")

    tag = normalize_customer_tag(customer_id)
    client, bank_id = get_hindsight_client()

    if not isinstance(client, httpx.Client) and not hasattr(client, "post"):
        return client.retain(
            bank_id=bank_id,
            content=content.strip(),
            context=context,
            tags=[tag],
        )

    encoded_bank = quote(bank_id, safe="")
    # Synchronous retain is non-idempotent: do not blindly retry on 5xx
    return _post_hindsight(
        f"/v1/default/banks/{encoded_bank}/memories",
        {
            "items": [{"content": content.strip(), "context": context, "tags": [tag]}],
            "async": False,
        },
        retryable=False,
    )


def recall_memory(customer_id: int | str, query: str) -> MemoryRecallResult:
    if not query or not query.strip():
        raise ValueError("Recall query cannot be empty.")

    tag = normalize_customer_tag(customer_id)
    client, bank_id = get_hindsight_client()

    if not isinstance(client, httpx.Client) and not hasattr(client, "post"):
        raw = client.recall(
            bank_id=bank_id,
            query=query.strip(),
            budget="low",
            tags=[tag],
            tags_match="all_strict",
        )
        items = [
            MemoryItemResult(text=getattr(r, "text", ""), tags=getattr(r, "tags", None))
            for r in getattr(raw, "results", [])
        ]
    else:
        encoded_bank = quote(bank_id, safe="")
        data = _post_hindsight(
            f"/v1/default/banks/{encoded_bank}/memories/recall",
            {
                "query": query.strip(),
                "budget": "low",
                "tags": [tag],
                "tags_match": "all_strict",
            },
            retryable=True,
        )
        items = [
            MemoryItemResult(text=r.get("text", ""), tags=r.get("tags"))
            for r in data.get("results", [])
            if r.get("text")
        ]

    # Defense-in-depth customer isolation filter when tags metadata is returned
    isolated = [
        item
        for item in items
        if item.tags is None or tag in item.tags
    ]
    return MemoryRecallResult(results=isolated)


def reflect_memory(customer_id: int | str, query: str) -> MemoryReflectResult:
    if not query or not query.strip():
        raise ValueError("Reflection query cannot be empty.")

    tag = normalize_customer_tag(customer_id)
    client, bank_id = get_hindsight_client()

    if not isinstance(client, httpx.Client) and not hasattr(client, "post"):
        raw = client.reflect(
            bank_id=bank_id,
            query=query.strip(),
            budget="low",
            tags=[tag],
            tags_match="all_strict",
        )
        return MemoryReflectResult(text=getattr(raw, "text", ""))

    encoded_bank = quote(bank_id, safe="")
    data = _post_hindsight(
        f"/v1/default/banks/{encoded_bank}/reflect",
        {
            "query": query.strip(),
            "budget": "low",
            "tags": [tag],
            "tags_match": "all_strict",
        },
        retryable=True,
    )
    return MemoryReflectResult(text=data.get("text", ""))


def close_hindsight_client() -> None:
    global _http_client, _sdk_client
    if _sdk_client is not None:
        _sdk_client.close()
        _sdk_client = None
    if _http_client is not None:
        _http_client.close()
        _http_client = None
