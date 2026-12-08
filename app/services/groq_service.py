"""Groq LLM integration service with structured JSON parsing and safe error handling."""

import json
import logging
import re
from typing import Any, Optional

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)
from pydantic import ValidationError

from app.config import Settings
from app.prompts import SYSTEM_PROMPT, build_user_prompt
from app.schemas import AnalyzeRequest, JDAnalysisResult

logger = logging.getLogger(__name__)


class AnalyzerServiceError(Exception):
    """Base exception for safe, user-facing analyzer errors."""

    status_code: int = 500
    user_message: str = "An unexpected error occurred while analyzing the job description."

    def __init__(self, user_message: Optional[str] = None, status_code: Optional[int] = None):
        if user_message is not None:
            self.user_message = user_message
        if status_code is not None:
            self.status_code = status_code
        super().__init__(self.user_message)


class MissingAPIKeyError(AnalyzerServiceError):
    status_code = 503
    user_message = (
        "AI service is not configured. Please set a valid GROQ_API_KEY in your .env file."
    )


class LLMAuthenticationError(AnalyzerServiceError):
    status_code = 502
    user_message = (
        "AI provider authentication failed. Please verify your GROQ_API_KEY configuration."
    )


class LLMRateLimitError(AnalyzerServiceError):
    status_code = 429
    user_message = (
        "The AI service is currently rate-limited. Please wait a moment and try again."
    )


class LLMTimeoutError(AnalyzerServiceError):
    status_code = 504
    user_message = (
        "The AI analysis request timed out. Please try again or shorten the input text."
    )


class LLMUpstreamError(AnalyzerServiceError):
    status_code = 502
    user_message = (
        "Unable to reach the AI analysis provider right now. Please try again shortly."
    )


class LLMResponseParseError(AnalyzerServiceError):
    status_code = 502
    user_message = (
        "The AI returned an unexpected response format. Please retry the analysis."
    )


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse a JSON object from raw LLM output, tolerating fenced markdown blocks."""
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        candidate = cleaned[start : end + 1]
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError as exc:
            raise LLMResponseParseError() from exc

    raise LLMResponseParseError()


def _normalize_result_payload(
    payload: dict[str, Any], has_resume: bool
) -> JDAnalysisResult:
    """Normalize and validate the parsed JSON into a JDAnalysisResult."""
    normalized = dict(payload)

    red_flags = normalized.get("red_flags_and_vague_requirements")
    if isinstance(red_flags, list):
        clean_flags = []
        for item in red_flags:
            if isinstance(item, dict):
                severity = str(item.get("severity", "medium")).strip().lower()
                if severity not in {"low", "medium", "high"}:
                    severity = "medium"
                clean_flags.append(
                    {
                        "flag": str(item.get("flag", "Unspecified concern")).strip()
                        or "Unspecified concern",
                        "reason": str(item.get("reason", "No explanation provided.")).strip()
                        or "No explanation provided.",
                        "severity": severity,
                    }
                )
            elif isinstance(item, str) and item.strip():
                clean_flags.append(
                    {
                        "flag": item.strip(),
                        "reason": "Flagged in job description text.",
                        "severity": "medium",
                    }
                )
        normalized["red_flags_and_vague_requirements"] = clean_flags

    if not has_resume:
        normalized["match_analysis"] = None
    elif isinstance(normalized.get("match_analysis"), dict):
        match = dict(normalized["match_analysis"])
        raw_score = match.get("match_score", 0)
        try:
            score_int = int(round(float(raw_score)))
        except (TypeError, ValueError):
            score_int = 0
        match["match_score"] = max(0, min(100, score_int))
        normalized["match_analysis"] = match

    try:
        return JDAnalysisResult.model_validate(normalized)
    except ValidationError as exc:
        logger.warning("LLM output failed schema validation: %s", exc.error_count())
        raise LLMResponseParseError() from exc


class GroqJDAnalyzerService:
    """Service wrapper around the Groq Chat Completions API for JD analysis."""

    def __init__(self, settings: Settings, client: Optional[Any] = None):
        self.settings = settings
        self._client = client

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self.settings.is_api_key_configured:
            raise MissingAPIKeyError()
        return Groq(
            api_key=self.settings.groq_api_key,
            timeout=self.settings.groq_timeout_seconds,
        )

    def analyze(self, request: AnalyzeRequest) -> tuple[JDAnalysisResult, str]:
        """Run JD analysis against Groq and return (JDAnalysisResult, model_used)."""
        client = self._get_client()
        has_resume = bool(request.resume_text and request.resume_text.strip())
        user_prompt = build_user_prompt(
            job_description=request.job_description,
            resume_text=request.resume_text,
            target_role=request.target_role,
            experience_level=request.experience_level,
        )

        try:
            completion = client.chat.completions.create(
                model=self.settings.groq_model,
                temperature=self.settings.groq_temperature,
                max_tokens=self.settings.groq_max_tokens,
                response_format={"type": "json_object"},
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
            )
        except AuthenticationError as exc:
            logger.error("Groq authentication failed.")
            raise LLMAuthenticationError() from exc
        except RateLimitError as exc:
            logger.warning("Groq rate limit encountered.")
            raise LLMRateLimitError() from exc
        except APITimeoutError as exc:
            logger.warning("Groq request timed out.")
            raise LLMTimeoutError() from exc
        except APIConnectionError as exc:
            logger.error("Groq connection error.")
            raise LLMUpstreamError() from exc
        except APIStatusError as exc:
            logger.error("Groq API returned status %s.", getattr(exc, "status_code", "unknown"))
            if getattr(exc, "status_code", None) == 429:
                raise LLMRateLimitError() from exc
            raise LLMUpstreamError() from exc
        except Exception as exc:
            logger.exception("Unexpected error during Groq API call.")
            raise LLMUpstreamError() from exc

        choices = getattr(completion, "choices", None) or []
        if not choices or not getattr(choices[0], "message", None):
            raise LLMResponseParseError()

        raw_content = choices[0].message.content or ""
        if not raw_content.strip():
            raise LLMResponseParseError()

        payload = _extract_json_object(raw_content)
        result = _normalize_result_payload(payload, has_resume=has_resume)
        model_used = getattr(completion, "model", None) or self.settings.groq_model
        return result, model_used
