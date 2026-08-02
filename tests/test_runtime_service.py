import pytest

from backend.runtime.service import GhostRuntimeService
from decision.models import RoutingDecision


@pytest.mark.asyncio
async def test_runtime_executes_end_to_end() -> None:
    result = await GhostRuntimeService().execute_text("School exam reminder tomorrow")
    assert result.decision is RoutingDecision.NOTIFY
    assert len(result.timeline) == 6


@pytest.mark.asyncio
async def test_critical_relative_deadline_notifies() -> None:
    result = await GhostRuntimeService().execute_text(
        "Please pay the electricity bill now or the connection will be lost in next 5 mins"
    )
    assert result.decision is RoutingDecision.NOTIFY
    assert "critical_deadline=next 5 mins" in result.reason
