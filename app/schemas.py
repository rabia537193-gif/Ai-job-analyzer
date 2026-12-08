"""Pydantic schemas for JD Analyzer requests, responses, and session history."""

from typing import Literal, Optional
from pydantic import BaseModel, Field


class AnalyzeRequest(BaseModel):
    """Input payload for analyzing a job description."""

    job_description: str = Field(
        default="",
        description="Full pasted text of the job description.",
    )
    resume_text: Optional[str] = Field(
        default=None,
        description="Optional candidate resume or skills summary for match scoring.",
    )
    target_role: Optional[str] = Field(
        default=None,
        description="Optional target job title for context.",
    )
    experience_level: Optional[str] = Field(
        default=None,
        description="Optional candidate experience level (e.g., Junior, Mid, Senior).",
    )


class RedFlagItem(BaseModel):
    """A potential red flag or vague requirement identified in the JD."""

    flag: str
    reason: str
    severity: Literal["low", "medium", "high"] = "medium"


class MatchAnalysis(BaseModel):
    """Candidate resume vs. job description fit evaluation."""

    match_score: int = Field(ge=0, le=100)
    match_verdict: str
    matching_skills: list[str] = Field(default_factory=list)
    skill_gaps: list[str] = Field(default_factory=list)
    tailoring_recommendations: list[str] = Field(default_factory=list)


class JDAnalysisResult(BaseModel):
    """Structured recruiter breakdown of a job description."""

    role_title: str
    seniority_level: str
    role_summary: str
    employment_details: str
    required_technical_skills: list[str] = Field(default_factory=list)
    required_soft_skills: list[str] = Field(default_factory=list)
    nice_to_have_qualifications: list[str] = Field(default_factory=list)
    key_responsibilities: list[str] = Field(default_factory=list)
    red_flags_and_vague_requirements: list[RedFlagItem] = Field(default_factory=list)
    ats_keyword_tips: list[str] = Field(default_factory=list)
    match_analysis: Optional[MatchAnalysis] = None


class AnalyzeResponse(BaseModel):
    """API response returned after a successful JD analysis."""

    analysis_id: str
    created_at: str
    model_used: str
    has_resume_match: bool
    result: JDAnalysisResult


class HistoryEntry(BaseModel):
    """Saved analysis entry within a user session."""

    analysis_id: str
    created_at: str
    role_title: str
    seniority_level: str
    jd_preview: str
    job_description: str
    resume_text: Optional[str] = None
    target_role: Optional[str] = None
    experience_level: Optional[str] = None
    model_used: str
    has_resume_match: bool
    result: JDAnalysisResult


class HistoryResponse(BaseModel):
    """Session history listing."""

    session_id: str
    count: int
    items: list[HistoryEntry]


class SampleJD(BaseModel):
    """Built-in sample job description for quick testing in the UI."""

    id: str
    label: str
    target_role: str
    experience_level: str
    job_description: str
    sample_resume: str


class HealthResponse(BaseModel):
    """Service health status without exposing secrets."""

    status: Literal["ok"]
    api_configured: bool
    model: str
