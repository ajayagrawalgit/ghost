"""Analytics models for Ghost runtime monitoring."""

from pydantic import BaseModel, Field


class AnalyticsMetrics(BaseModel):
    """Execution telemetry and decision metric aggregates."""

    total_executions: int = Field(default=0, ge=0, description="Total executions run")
    notify_count: int = Field(default=0, ge=0, description="Total notify decisions")
    digest_count: int = Field(default=0, ge=0, description="Total digest decisions")
    mute_count: int = Field(default=0, ge=0, description="Total mute decisions")
    notify_rate: float = Field(default=0.0, ge=0.0, le=1.0, description="Ratio of notify decisions")
    digest_rate: float = Field(default=0.0, ge=0.0, le=1.0, description="Ratio of digest decisions")
    mute_rate: float = Field(default=0.0, ge=0.0, le=1.0, description="Ratio of mute decisions")
    average_confidence: float = Field(default=0.0, ge=0.0, le=1.0, description="Mean confidence score")
    top_context_objects: list[str] = Field(default_factory=list, description="Most frequently mounted context keys")
    top_scam_signals: list[str] = Field(default_factory=list, description="Top detected risk/scam indicators")
    replay_count: int = Field(default=0, ge=0, description="Total executions replayed")
