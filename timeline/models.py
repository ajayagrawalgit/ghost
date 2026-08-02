"""Timeline tracer models for execution benchmarking and auditing."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class TimelineEvent(BaseModel):
    """Execution step event telemetry record."""

    event_id: str = Field(..., description="Unique event step ID")
    stage: str = Field(..., description="Pipeline stage name e.g. media_understanding, safety_engine")
    component: str = Field(..., description="Subsystem component class")
    duration_ms: float = Field(..., ge=0.0, description="Step duration in milliseconds")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Event completion timestamp",
    )
    metadata: dict[str, str] = Field(default_factory=dict, description="Step parameters or flags")


class ExecutionTimeline(BaseModel):
    """Complete execution stage timeline tracer."""

    execution_id: str = Field(..., description="Execution identifier")
    correlation_id: str = Field(..., description="Trace correlation identifier")
    events: list[TimelineEvent] = Field(default_factory=list, description="Sequence of step events")
    total_duration_ms: float = Field(default=0.0, ge=0.0, description="Total pipeline latency")
