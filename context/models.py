"""Context models for user, history, business, and execution context."""

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class UserProfile(BaseModel):
    """User profile and notification preference state."""

    user_id: str = Field(..., description="Unique user identifier")
    name: str = Field(..., description="User full name")
    dnd_active: bool = Field(default=False, description="Do Not Disturb state")
    priority_contacts: list[str] = Field(default_factory=list, description="IDs/emails of VIP contacts")
    digest_frequency_minutes: int = Field(default=60, description="Preferred digest interval")


class BusinessContext(BaseModel):
    """Corporate or business context state."""

    organization_id: str = Field(..., description="Organization ID")
    working_hours_active: bool = Field(default=True, description="Whether currently within work hours")
    role: str = Field(default="member", description="User role in business")
    allowed_domains: list[str] = Field(default_factory=list, description="Trusted domains")


class GroupContext(BaseModel):
    """Group chat or team channel context state."""

    group_id: str = Field(..., description="Group channel ID")
    group_name: str = Field(..., description="Channel name")
    is_muted: bool = Field(default=False, description="Whether channel is muted by user")
    user_mentioned: bool = Field(default=False, description="Whether user was explicitly tagged")


class CalendarEvent(BaseModel):
    """User calendar event state."""

    event_id: str = Field(..., description="Calendar event ID")
    title: str = Field(..., description="Event title")
    start_time: datetime = Field(..., description="Start time")
    end_time: datetime = Field(..., description="End time")
    is_busy: bool = Field(default=True, description="Blocks user attention")


class ExecutionContext(BaseModel):
    """Selective context mounted for a specific pipeline execution."""

    execution_id: str = Field(..., description="Execution identifier")
    user: UserProfile = Field(..., description="User profile context")
    business: BusinessContext | None = Field(default=None, description="Mounted business context")
    group: GroupContext | None = Field(default=None, description="Mounted group context")
    active_calendar_events: list[CalendarEvent] = Field(
        default_factory=list, description="Mounted overlapping calendar events"
    )
    mounted_object_keys: list[str] = Field(
        default_factory=list, description="List of context keys mounted for execution"
    )
    resolution_timestamp: datetime = Field(
        default_factory=lambda: datetime.now(UTC),
        description="Timestamp of context resolution",
    )
