"""Personalization engine models and report definitions."""

from pydantic import BaseModel, Field


class PersonalizationReport(BaseModel):
    """Personalization Report evaluating relationship strength, reading patterns, and relevance."""

    relationship_strength: float = Field(..., ge=0.0, le=1.0, description="Sender-recipient relationship score")
    historical_importance: float = Field(..., ge=0.0, le=1.0, description="Historical engagement score with sender")
    reading_pattern_score: float = Field(..., ge=0.0, le=1.0, description="Predicted user urgency/interest pattern")
    digest_frequency: str = Field(default="hourly", description="User preferred digest rhythm")
    personal_relevance_score: float = Field(..., ge=0.0, le=1.0, description="Computed overall personal relevance")
