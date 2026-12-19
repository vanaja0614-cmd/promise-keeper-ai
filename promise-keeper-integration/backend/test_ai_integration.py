import logging
import os
import tempfile
import uuid
from unittest.mock import MagicMock, patch

import httpx
import pytest
from fastapi.testclient import TestClient

_TEMP_DB = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_TEMP_DB.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_DB.name}"
os.environ["ENV"] = "test"
os.environ["SEED_DEMO_DATA"] = "true"
os.environ["AI_MAX_RETRIES"] = "1"
os.environ["AI_TIMEOUT_SECONDS"] = "2.0"

from app.core.config import get_settings  # noqa: E402
get_settings.cache_clear()

from app.main import app  # noqa: E402
from app.services import groq_service, hindsight_service  # noqa: E402
from app.services.support_ai_service import apply_response_safety  # noqa: E402


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def auth_headers(client: TestClient) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "AI Lead Tester",
            "email": f"ai-lead-{uuid.uuid4().hex[:8]}@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 200
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _clean_ai_settings_after_test():
    yield
    get_settings.cache_clear()
    groq_service.close_groq_client()
    hindsight_service.close_hindsight_client()


def _reset_env(monkeypatch, groq_key: str = "", hindsight_key: str = ""):
    monkeypatch.setenv("GROQ_API_KEY", groq_key)
    monkeypatch.setenv("HINDSIGHT_API_KEY", hindsight_key)
    get_settings.cache_clear()
    groq_service.close_groq_client()
    hindsight_service.close_hindsight_client()


def test_missing_credentials_handled_safely(client: TestClient, auth_headers: dict[str, str], monkeypatch):
    _reset_env(monkeypatch, groq_key="", hindsight_key="")

    r_ai = client.post(
        "/api/v1/ai/support",
        headers=auth_headers,
        json={"customer_id": "C-1042", "message": "Where is my order?"},
    )
    assert r_ai.status_code == 503
    assert "not configured" in r_ai.json()["detail"].lower()

    r_ret = client.post(
        "/memory/retain",
        headers=auth_headers,
        json={"customer_id": "C-1042", "content": "Prefers email"},
    )
    assert r_ret.status_code == 503

    r_rec = client.get("/memory/recall?query=email&customer_id=C-1042", headers=auth_headers)
    assert r_rec.status_code == 503


def test_invalid_credentials_return_502_without_secret_leak(
    client: TestClient, auth_headers: dict[str, str], monkeypatch, caplog
):
    fake_groq = "gsk_FAKE_INVALID_SECRET_123456"
    fake_hs = "hsk_FAKE_INVALID_SECRET_654321"
    _reset_env(monkeypatch, groq_key=fake_groq, hindsight_key=fake_hs)

    mock_http = MagicMock(spec=httpx.Client)
    mock_http.post.return_value = httpx.Response(401, json={"error": "invalid api key"})

    with (
        patch.object(groq_service, "get_groq_client", return_value=mock_http),
        patch.object(hindsight_service, "get_hindsight_http_client", return_value=mock_http),
        caplog.at_level(logging.DEBUG),
    ):
        r_ai = client.post(
            "/api/v1/ai/support",
            headers=auth_headers,
            json={"customer_id": "C-1042", "message": "Secret leak check message"},
        )
        assert r_ai.status_code == 502
        assert fake_groq not in r_ai.text
        assert fake_hs not in r_ai.text

        r_rec = client.get("/memory/recall?query=test&customer_id=C-1042", headers=auth_headers)
        assert r_rec.status_code == 502
        assert fake_hs not in r_rec.text

    assert fake_groq not in caplog.text
    assert fake_hs not in caplog.text
    assert "Secret leak check message" not in caplog.text


def test_timeout_triggers_controlled_retry_and_returns_504(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
):
    _reset_env(monkeypatch, groq_key="gsk_test_timeout", hindsight_key="hsk_test_timeout")

    mock_http = MagicMock(spec=httpx.Client)
    mock_http.post.side_effect = httpx.ReadTimeout("simulated timeout")

    with (
        patch.object(groq_service, "get_groq_client", return_value=mock_http),
        patch.object(hindsight_service, "get_hindsight_http_client", return_value=mock_http),
        patch("time.sleep", return_value=None),
    ):
        r_ai = client.post(
            "/api/v1/ai/support",
            headers=auth_headers,
            json={"customer_id": "C-1042", "message": "Status please"},
        )
        assert r_ai.status_code == 504
        # 1 initial + 1 retry (AI_MAX_RETRIES=1) for Groq, plus 2 for Hindsight recall fallback
        assert mock_http.post.call_count >= 2


def test_external_service_failure_and_hindsight_db_fallback(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
):
    _reset_env(monkeypatch, groq_key="gsk_test_503", hindsight_key="hsk_test_503")

    # Case 1: Hindsight is down (503), Groq is healthy (200) -> /api/v1/ai/support still succeeds using DB context!
    hs_down = MagicMock(spec=httpx.Client)
    hs_down.post.return_value = httpx.Response(503, json={"error": "overloaded"})

    groq_ok = MagicMock(spec=httpx.Client)
    groq_ok.post.return_value = httpx.Response(
        200,
        json={"choices": [{"message": {"content": "Order ORD-88213 is currently Delayed."}}]},
    )

    with (
        patch.object(hindsight_service, "get_hindsight_http_client", return_value=hs_down),
        patch.object(groq_service, "get_groq_client", return_value=groq_ok),
        patch("time.sleep", return_value=None),
    ):
        res = client.post(
            "/api/v1/ai/support",
            headers=auth_headers,
            json={"customer_id": "C-1042", "message": "Where is ORD-88213?"},
        )
        assert res.status_code == 200
        assert "ORD-88213" in res.json()["ai_response"]

    # Case 2: Groq returns 503 -> /api/v1/ai/support returns 503 cleanly
    with (
        patch.object(hindsight_service, "get_hindsight_http_client", return_value=hs_down),
        patch.object(groq_service, "get_groq_client", return_value=hs_down),
        patch("time.sleep", return_value=None),
    ):
        res_fail = client.post(
            "/api/v1/ai/support",
            headers=auth_headers,
            json={"customer_id": "C-1042", "message": "Where is ORD-88213?"},
        )
        assert res_fail.status_code == 503


def test_ai_input_and_output_safety_validation(client: TestClient, auth_headers: dict[str, str], monkeypatch):
    _reset_env(monkeypatch, groq_key="gsk_test", hindsight_key="")

    # Blank message rejected
    blank = client.post(
        "/api/v1/ai/support",
        headers=auth_headers,
        json={"customer_id": "C-1042", "message": "   "},
    )
    assert blank.status_code == 422

    # Output safety strips placeholders and unsupported future-action claims
    raw_output = (
        "Hello [Customer Name],\n"
        "Your order ORD-88213 is currently Delayed.\n"
        "We will let you know as soon as it ships.\n"
        "We can arrange a call right away."
    )
    cleaned = apply_response_safety(raw_output)
    assert "[Customer Name]" not in cleaned
    assert "we will let you know" not in cleaned.lower()
    assert "arrange a call" not in cleaned.lower()
    assert "ORD-88213" in cleaned


def test_customer_memory_isolation_and_tag_filtering(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
):
    _reset_env(monkeypatch, groq_key="", hindsight_key="hsk_test_iso")

    captured_payloads = []

    def fake_post(url, headers=None, json=None):
        captured_payloads.append((url, json))
        # Simulate mixed/leaked upstream return to prove defense-in-depth tag filter
        return httpx.Response(
            200,
            json={
                "results": [
                    {"text": "Memory belonging to C-1042", "tags": ["customer:C-1042"]},
                    {"text": "LEAKED Memory belonging to C-1038", "tags": ["customer:C-1038"]},
                ]
            },
        )

    mock_http = MagicMock(spec=httpx.Client)
    mock_http.post.side_effect = fake_post

    with patch.object(hindsight_service, "get_hindsight_http_client", return_value=mock_http):
        r = client.get("/memory/recall?query=preference&customer_id=C-1042", headers=auth_headers)
        assert r.status_code == 200
        memories = r.json()["memories"]
        assert "Memory belonging to C-1042" in memories
        assert all("C-1038" not in m for m in memories)

    assert len(captured_payloads) == 1
    assert captured_payloads[0][1]["tags"] == ["customer:C-1042"]
    assert captured_payloads[0][1]["tags_match"] == "all_strict"
