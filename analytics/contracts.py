"""Analytics engine contracts."""

from abc import ABC, abstractmethod

from analytics.models import AnalyticsMetrics
from bundles.models import ExecutionBundle


class IAnalyticsEngine(ABC):
    """Abstract contract for tracking decision analytics and scam signals."""

    @abstractmethod
    def record_execution(self, bundle: ExecutionBundle) -> None:
        """Record an execution bundle into analytics store."""
        pass

    @abstractmethod
    def get_metrics(self) -> AnalyticsMetrics:
        """Retrieve aggregated runtime metrics."""
        pass
