"""API routes for job description analysis, session history, health, and samples."""

from datetime import datetime, timezone
from typing import Optional
import uuid

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response, status

from app.config import Settings, get_settings
from app.schemas import (
    AnalyzeRequest,
    AnalyzeResponse,
    HealthResponse,
    HistoryEntry,
    HistoryResponse,
    SampleJD,
)
from app.services.groq_service import AnalyzerServiceError, GroqJDAnalyzerService
from app.services.history_service import SessionHistoryStore

router = APIRouter(prefix="/api", tags=["analyzer"])

_SESSION_COOKIE_NAME = "jd_session_id"
_history_store = SessionHistoryStore()


def get_history_store() -> SessionHistoryStore:
    """Dependency returning the shared session history store."""
    return _history_store


def get_analyzer_service(
    settings: Settings = Depends(get_settings),
) -> GroqJDAnalyzerService:
    """Dependency creating a GroqJDAnalyzerService for the current settings."""
    return GroqJDAnalyzerService(settings=settings)


def _resolve_session_id(
    response: Response,
    x_session_id: Optional[str],
    jd_session_id: Optional[str],
) -> str:
    candidate = (x_session_id or jd_session_id or "").strip()
    if candidate and len(candidate) <= 64:
        session_id = candidate
    else:
        session_id = str(uuid.uuid4())
    response.set_cookie(
        key=_SESSION_COOKIE_NAME,
        value=session_id,
        httponly=True,
        samesite="lax",
    )
    return session_id


_SAMPLE_JDS: list[SampleJD] = [
    SampleJD(
        id="backend-fastapi",
        label="Senior Backend Engineer (Python/FastAPI)",
        target_role="Senior Backend Engineer",
        experience_level="Senior (5+ years)",
        job_description=(
            "Role: Senior Backend Engineer (Python / FastAPI)\n"
            "Location: Remote (US / Canada timezones) | Full-time\n"
            "Compensation: $155,000 - $180,000 base + equity + health benefits\n\n"
            "About the Team:\n"
            "Our Platform Engineering group builds high-throughput APIs and data ingestion pipelines "
            "powering real-time B2B workflow analytics for 400+ enterprise customers.\n\n"
            "Key Responsibilities:\n"
            "- Architect, build, and maintain low-latency REST and async services using Python 3.12 and FastAPI.\n"
            "- Design PostgreSQL schemas, optimize slow queries, and manage Redis caching layers.\n"
            "- Own production reliability: define SLOs, instrument OpenTelemetry traces, and lead incident postmortems.\n"
            "- Collaborate with frontend engineers and product managers to scope technical specs and mentor mid-level engineers.\n\n"
            "Required Qualifications:\n"
            "- 5+ years of production backend engineering experience, with deep proficiency in Python and FastAPI or Django.\n"
            "- Strong command of PostgreSQL, SQLAlchemy, and Redis.\n"
            "- Hands-on experience with Docker, Kubernetes, CI/CD pipelines (GitHub Actions), and AWS (ECS/RDS/SQS).\n"
            "- Clear written communication skills and track record of collaborative code reviews.\n\n"
            "Nice-to-Have Qualifications:\n"
            "- Experience with Kafka or RabbitMQ event-driven architectures.\n"
            "- Familiarity with LLM API integrations or vector search (pgvector)."
        ),
        sample_resume=(
            "Backend Software Engineer with 5.5 years building Python APIs.\n"
            "Core Stack: Python 3.11, FastAPI, Pydantic, PostgreSQL, SQLAlchemy, Redis, Docker, GitHub Actions, AWS (EC2, RDS, SQS).\n"
            "Highlights: Reduced API p95 latency by 38% via query tuning and Redis caching; led migration from Flask to FastAPI; "
            "mentored 2 junior engineers and wrote RFCs for microservices."
        ),
    ),
    SampleJD(
        id="data-analyst",
        label="Product Data Analyst",
        target_role="Product Data Analyst",
        experience_level="Mid-Level (2-4 years)",
        job_description=(
            "Title: Product Data Analyst\n"
            "Work Mode: Hybrid (Austin, TX - 3 days onsite)\n\n"
            "Overview:\n"
            "Join our Growth & Product Analytics team to turn user funnel telemetry into clear product decisions.\n\n"
            "What You Will Do:\n"
            "- Partner with PMs to define activation, retention, and cohort KPIs.\n"
            "- Build clean dbt models and self-serve dashboards in Looker or Tableau.\n"
            "- Design and evaluate A/B experiments, communicating statistical findings to non-technical stakeholders.\n"
            "- Audit event tracking schemas alongside mobile and web engineering teams.\n\n"
            "Requirements:\n"
            "- 2+ years in a product or quantitative analytics role.\n"
            "- Advanced SQL (window functions, CTEs, query optimization) and experience with Snowflake or BigQuery.\n"
            "- Proficiency with Python or R for exploratory analysis and hypothesis testing.\n"
            "- Strong storytelling and executive presentation skills.\n\n"
            "Preferred:\n"
            "- Experience with Amplitude, Mixpanel, or dbt Core."
        ),
        sample_resume=(
            "Data Analyst with 3 years in SaaS product analytics.\n"
            "Skills: SQL (BigQuery, PostgreSQL), dbt, Tableau, Python (pandas, scipy), A/B testing, Mixpanel.\n"
            "Experience: Built retention cohorts and experiment scorecards; partnered with PMs on onboarding funnel redesign."
        ),
    ),
    SampleJD(
        id="startup-redflags",
        label="Full-Stack Generalist (Spot the Red Flags)",
        target_role="Full-Stack Software Engineer",
        experience_level="Mid-Level",
        job_description=(
            "URGENT: Full-Stack Coding Rockstar / 10x Ninja Needed!\n\n"
            "We are a fast-paced stealth-mode disruptor looking for a passionate self-starter who thrives in chaos "
            "and wears every hat. We work hard and play hard — expect occasional late nights and weekend sprints "
            "to hit aggressive investor milestones.\n\n"
            "Responsibilities:\n"
            "- Build our entire web app, mobile app, AI pipeline, DevOps infrastructure, and customer support tooling from scratch.\n"
            "- Handle ad-hoc tasks directly from founders with shifting priorities.\n\n"
            "Requirements:\n"
            "- 8+ years of experience in React, Next.js, TypeScript, Python, Go, Rust, Kubernetes, Terraform, iOS Swift, and PyTorch.\n"
            "- Must be comfortable with equity-heavy compensation (salary TBD based on attitude and commitment).\n"
            "- Thick skin, zero ego, and willingness to work as a family."
        ),
        sample_resume=(
            "Full-stack developer with 3 years experience in TypeScript, React, Next.js, Node.js, and Python/FastAPI. "
            "Familiar with Docker and PostgreSQL."
        ),
    ),
]


@router.get("/health", response_model=HealthResponse)
def health_check(settings: Settings = Depends(get_settings)) -> HealthResponse:
    """Return service status and whether an API key is configured."""
    return HealthResponse(
        status="ok",
        api_configured=settings.is_api_key_configured,
        model=settings.groq_model,
    )


@router.get("/samples", response_model=list[SampleJD])
def list_samples() -> list[SampleJD]:
    """Return built-in sample job descriptions for quick UI testing."""
    return _SAMPLE_JDS


@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_job_description(
    payload: AnalyzeRequest,
    response: Response,
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
    jd_session_id: Optional[str] = Cookie(default=None),
    settings: Settings = Depends(get_settings),
    analyzer: GroqJDAnalyzerService = Depends(get_analyzer_service),
    history_store: SessionHistoryStore = Depends(get_history_store),
) -> AnalyzeResponse:
    """Analyze a job description using the configured LLM and save to session history."""
    jd_text = (payload.job_description or "").strip()
    if not jd_text:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Job description cannot be empty. Please paste a job posting to analyze.",
        )

    if len(jd_text) < settings.min_jd_length:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Job description is too short ({len(jd_text)} characters). "
                f"Please provide at least {settings.min_jd_length} characters for a meaningful analysis."
            ),
        )

    if len(jd_text) > settings.max_jd_length:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Job description exceeds the maximum length of {settings.max_jd_length:,} characters. "
                "Please trim extra boilerplate and try again."
            ),
        )

    session_id = _resolve_session_id(response, x_session_id, jd_session_id)

    try:
        result, model_used = analyzer.analyze(payload)
    except AnalyzerServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.user_message) from exc

    analysis_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    has_resume = bool(payload.resume_text and payload.resume_text.strip())

    collapsed = " ".join(jd_text.split())
    jd_preview = collapsed[:110] + ("..." if len(collapsed) > 110 else "")

    entry = HistoryEntry(
        analysis_id=analysis_id,
        created_at=created_at,
        role_title=result.role_title,
        seniority_level=result.seniority_level,
        jd_preview=jd_preview,
        job_description=jd_text,
        resume_text=payload.resume_text.strip() if has_resume and payload.resume_text else None,
        target_role=payload.target_role.strip() if payload.target_role and payload.target_role.strip() else None,
        experience_level=(
            payload.experience_level.strip()
            if payload.experience_level and payload.experience_level.strip()
            else None
        ),
        model_used=model_used,
        has_resume_match=has_resume,
        result=result,
    )
    history_store.add_entry(session_id, entry)

    return AnalyzeResponse(
        analysis_id=analysis_id,
        created_at=created_at,
        model_used=model_used,
        has_resume_match=has_resume,
        result=result,
    )


@router.get("/history", response_model=HistoryResponse)
def get_history(
    response: Response,
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
    jd_session_id: Optional[str] = Cookie(default=None),
    history_store: SessionHistoryStore = Depends(get_history_store),
) -> HistoryResponse:
    """List analysis history for the current session."""
    session_id = _resolve_session_id(response, x_session_id, jd_session_id)
    items = history_store.list_entries(session_id)
    return HistoryResponse(session_id=session_id, count=len(items), items=items)


@router.get("/history/{analysis_id}", response_model=HistoryEntry)
def get_history_item(
    analysis_id: str,
    response: Response,
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
    jd_session_id: Optional[str] = Cookie(default=None),
    history_store: SessionHistoryStore = Depends(get_history_store),
) -> HistoryEntry:
    """Retrieve a single saved analysis from the current session."""
    session_id = _resolve_session_id(response, x_session_id, jd_session_id)
    entry = history_store.get_entry(session_id, analysis_id)
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Analysis item not found in this session.",
        )
    return entry


@router.delete("/history")
def clear_history(
    response: Response,
    x_session_id: Optional[str] = Header(default=None, alias="X-Session-ID"),
    jd_session_id: Optional[str] = Cookie(default=None),
    history_store: SessionHistoryStore = Depends(get_history_store),
) -> dict[str, int]:
    """Reset/clear all analysis history for the current session."""
    session_id = _resolve_session_id(response, x_session_id, jd_session_id)
    removed = history_store.clear_session(session_id)
    return {"cleared": removed}
