"""Unit and integration tests for the AI Job Description Analyzer."""

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from groq import APITimeoutError, AuthenticationError, RateLimitError
import httpx
import pytest

from app.config import Settings
from app.main import create_app
from app.routes.analyzer import get_analyzer_service, get_history_store
from app.services.groq_service import GroqJDAnalyzerService
from app.services.history_service import SessionHistoryStore


SAMPLE_JD_TEXT = (
    "We are hiring a Senior Python Backend Engineer to design and scale FastAPI microservices, "
    "optimize PostgreSQL queries, and mentor junior developers in a remote-first team."
)


def _make_settings(api_key: str = "gsk_test_valid_dummy_key") -> Settings:
    return Settings(
        groq_api_key=api_key,
        groq_model="llama-3.3-70b-versatile",
        groq_temperature=0.2,
        groq_max_tokens=2048,
        groq_timeout_seconds=15.0,
        app_host="127.0.0.1",
        app_port=8000,
        max_history_items=20,
        min_jd_length=50,
        max_jd_length=25000,
    )


def _sample_llm_payload(include_match: bool = False) -> dict:
    payload = {
        "role_title": "Senior Python Backend Engineer",
        "seniority_level": "Senior",
        "role_summary": "Build and scale FastAPI microservices and PostgreSQL databases on a remote team.",
        "employment_details": "Remote-first; compensation not specified in job description.",
        "required_technical_skills": ["Python", "FastAPI", "PostgreSQL"],
        "required_soft_skills": ["Mentorship", "Collaboration"],
        "nice_to_have_qualifications": ["Redis", "Docker"],
        "key_responsibilities": [
            "Design and scale FastAPI microservices",
            "Optimize PostgreSQL queries",
            "Mentor junior developers",
        ],
        "red_flags_and_vague_requirements": [
            {
                "flag": "Missing salary range",
                "reason": "No compensation band is mentioned in the posting.",
                "severity": "medium",
            }
        ],
        "ats_keyword_tips": ["Python", "FastAPI", "PostgreSQL", "microservices"],
        "match_analysis": None,
    }
    if include_match:
        payload["match_analysis"] = {
            "match_score": 84,
            "match_verdict": "Strong alignment on Python, FastAPI, and PostgreSQL.",
            "matching_skills": ["Python", "FastAPI", "PostgreSQL"],
            "skill_gaps": ["Direct mentorship experience not explicitly detailed"],
            "tailoring_recommendations": [
                "Highlight measurable PostgreSQL query optimization outcomes."
            ],
        }
    return payload


def _mock_groq_client(content: str, model: str = "llama-3.3-70b-versatile") -> MagicMock:
    client = MagicMock()
    completion = SimpleNamespace(
        model=model,
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))],
    )
    client.chat.completions.create.return_value = completion
    return client


@pytest.fixture()
def test_client():
    app = create_app()
    store = SessionHistoryStore(max_items_per_session=10)
    app.dependency_overrides[get_history_store] = lambda: store
    with TestClient(app) as client:
        yield client, app, store


def test_serves_frontend_index_and_samples(test_client):
    client, _, _ = test_client

    home_res = client.get("/")
    assert home_res.status_code == 200
    assert "AI Job Description Analyzer" in home_res.text

    samples_res = client.get("/api/samples")
    assert samples_res.status_code == 200
    samples = samples_res.json()
    assert len(samples) >= 3
    assert all("job_description" in s and "label" in s for s in samples)


def test_health_endpoint_reflects_api_key_configuration(test_client, monkeypatch):
    client, _, _ = test_client

    monkeypatch.setenv("GROQ_API_KEY", "your_groq_api_key_here")
    res_missing = client.get("/api/health")
    assert res_missing.status_code == 200
    assert res_missing.json()["api_configured"] is False

    monkeypatch.setenv("GROQ_API_KEY", "gsk_example_configured_key")
    res_ready = client.get("/api/health")
    assert res_ready.status_code == 200
    assert res_ready.json()["api_configured"] is True


def test_empty_and_short_jd_return_400(test_client):
    client, app, _ = test_client
    service = GroqJDAnalyzerService(settings=_make_settings())
    app.dependency_overrides[get_analyzer_service] = lambda: service

    empty_res = client.post("/api/analyze", json={"job_description": "   "})
    assert empty_res.status_code == 400
    assert "empty" in empty_res.json()["detail"].lower()

    short_res = client.post("/api/analyze", json={"job_description": "Python dev needed"})
    assert short_res.status_code == 400
    assert "too short" in short_res.json()["detail"].lower()


def test_missing_api_key_returns_503_without_secrets(test_client):
    client, app, _ = test_client
    service = GroqJDAnalyzerService(settings=_make_settings(api_key="your_groq_api_key_here"))
    app.dependency_overrides[get_analyzer_service] = lambda: service

    res = client.post("/api/analyze", json={"job_description": SAMPLE_JD_TEXT})
    assert res.status_code == 503
    detail = res.json()["detail"]
    assert "not configured" in detail.lower()
    assert "your_groq_api_key_here" not in detail


def test_analyze_success_without_and_with_resume_and_history_lifecycle(test_client):
    client, app, _ = test_client

    # 1) Without resume
    client_no_resume = _mock_groq_client(json.dumps(_sample_llm_payload(include_match=False)))
    app.dependency_overrides[get_analyzer_service] = lambda: GroqJDAnalyzerService(
        settings=_make_settings(), client=client_no_resume
    )

    headers = {"X-Session-ID": "session-abc"}
    res1 = client.post("/api/analyze", json={"job_description": SAMPLE_JD_TEXT}, headers=headers)
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["has_resume_match"] is False
    assert body1["result"]["match_analysis"] is None
    assert body1["result"]["role_title"] == "Senior Python Backend Engineer"

    # 2) With resume (and markdown-fenced JSON from LLM)
    fenced_json = f"```json\n{json.dumps(_sample_llm_payload(include_match=True))}\n```"
    client_with_resume = _mock_groq_client(fenced_json)
    app.dependency_overrides[get_analyzer_service] = lambda: GroqJDAnalyzerService(
        settings=_make_settings(), client=client_with_resume
    )

    res2 = client.post(
        "/api/analyze",
        json={
            "job_description": SAMPLE_JD_TEXT,
            "resume_text": "5 years Python, FastAPI, PostgreSQL.",
            "target_role": "Senior Backend Engineer",
        },
        headers=headers,
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["has_resume_match"] is True
    assert body2["result"]["match_analysis"]["match_score"] == 84

    # 3) Check session history contains 2 items for session-abc and 0 for another session
    hist = client.get("/api/history", headers=headers)
    assert hist.status_code == 200
    assert hist.json()["count"] == 2
    assert hist.json()["items"][0]["analysis_id"] == body2["analysis_id"]

    other_hist = client.get("/api/history", headers={"X-Session-ID": "session-other"})
    assert other_hist.status_code == 200
    assert other_hist.json()["count"] == 0

    # 4) Fetch single history item
    item_res = client.get(f"/api/history/{body1['analysis_id']}", headers=headers)
    assert item_res.status_code == 200
    assert item_res.json()["analysis_id"] == body1["analysis_id"]

    # 5) Clear session history
    del_res = client.delete("/api/history", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["cleared"] == 2

    hist_after = client.get("/api/history", headers=headers)
    assert hist_after.json()["count"] == 0


def test_groq_error_mapping_hides_internals(test_client):
    client, app, _ = test_client
    dummy_request = httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions")

    # Rate limit -> 429
    rate_client = MagicMock()
    rate_client.chat.completions.create.side_effect = RateLimitError(
        message="rate limit exceeded for secret_key",
        response=httpx.Response(429, request=dummy_request),
        body=None,
    )
    app.dependency_overrides[get_analyzer_service] = lambda: GroqJDAnalyzerService(
        settings=_make_settings(), client=rate_client
    )
    res_429 = client.post("/api/analyze", json={"job_description": SAMPLE_JD_TEXT})
    assert res_429.status_code == 429
    assert "secret_key" not in res_429.json()["detail"]

    # Auth error -> 502 without leaking key
    auth_client = MagicMock()
    auth_client.chat.completions.create.side_effect = AuthenticationError(
        message="invalid api key gsk_secret_value",
        response=httpx.Response(401, request=dummy_request),
        body=None,
    )
    app.dependency_overrides[get_analyzer_service] = lambda: GroqJDAnalyzerService(
        settings=_make_settings(), client=auth_client
    )
    res_502 = client.post("/api/analyze", json={"job_description": SAMPLE_JD_TEXT})
    assert res_502.status_code == 502
    assert "gsk_secret_value" not in res_502.json()["detail"]

    # Timeout -> 504
    timeout_client = MagicMock()
    timeout_client.chat.completions.create.side_effect = APITimeoutError(request=dummy_request)
    app.dependency_overrides[get_analyzer_service] = lambda: GroqJDAnalyzerService(
        settings=_make_settings(), client=timeout_client
    )
    res_504 = client.post("/api/analyze", json={"job_description": SAMPLE_JD_TEXT})
    assert res_504.status_code == 504

    # Invalid LLM output -> 502
    bad_json_client = _mock_groq_client("Sorry, I cannot comply with that request.")
    app.dependency_overrides[get_analyzer_service] = lambda: GroqJDAnalyzerService(
        settings=_make_settings(), client=bad_json_client
    )
    res_parse = client.post("/api/analyze", json={"job_description": SAMPLE_JD_TEXT})
    assert res_parse.status_code == 502
    assert "unexpected response format" in res_parse.json()["detail"].lower()


def test_static_assets_and_request_validation_and_length_cap(test_client):
    client, app, _ = test_client

    css_res = client.get("/static/styles.css")
    assert css_res.status_code == 200
    js_res = client.get("/static/app.js")
    assert js_res.status_code == 200

    # Malformed payload type -> 400
    bad_type = client.post("/api/analyze", json={"job_description": 12345})
    assert bad_type.status_code == 400

    # Oversized JD -> 400
    app.dependency_overrides[get_analyzer_service] = lambda: GroqJDAnalyzerService(
        settings=_make_settings()
    )
    oversized = client.post("/api/analyze", json={"job_description": "A" * 25001})
    assert oversized.status_code == 400
    assert "maximum length" in oversized.json()["detail"].lower()
