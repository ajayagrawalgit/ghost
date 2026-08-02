"""Deterministic policy engine models."""

from pydantic import BaseModel, Field

from decision.models import RoutingDecision


class PolicyRule(BaseModel):
    """Declarative deterministic policy rule definition."""

    rule_id: str = Field(..., description="Unique policy rule ID")
    name: str = Field(..., description="Rule description name")
    condition_expression: str = Field(
        ..., description="Deterministic condition expression or rule predicate identifier"
    )
    target_decision: RoutingDecision | None = Field(default=None, description="Direct decision override if triggered")
    weight: float = Field(default=1.0, ge=0.0, le=1.0, description="Rule weight in compilation")


class PolicyResultSet(BaseModel):
    """Result of deterministic policy rule evaluation."""

    triggered_rules: list[PolicyRule] = Field(default_factory=list, description="Rules triggered by message & evidence")
    override_decision: RoutingDecision | None = Field(
        default=None, description="Hard override decision if matched (e.g. muted group channel)"
    )
    policy_hash: str = Field(..., description="SHA-256 hash of active rule configuration")
