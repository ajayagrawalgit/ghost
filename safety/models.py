"""Safety engine models and report definitions."""

from pydantic import BaseModel, Field

from evidence.models import RiskIndicator


class SafetyReport(BaseModel):
    """Safety Report evaluating spam, scam, spoofing, fraud, links, and financial risks."""

    is_safe: bool = Field(..., description="Overall payload safety verdict")
    overall_risk_score: float = Field(..., ge=0.0, le=1.0, description="Normalized risk score 0..1")
    detected_risks: list[RiskIndicator] = Field(default_factory=list, description="List of detected risk signals")
    unsafe_links: list[str] = Field(default_factory=list, description="List of flagged malicious or unverified URLs")
    unsafe_qr_codes: list[str] = Field(default_factory=list, description="List of flagged dangerous QR payload URIs")
    spoofing_detected: bool = Field(default=False, description="Sender spoofing indicator")
    fraud_suspected: bool = Field(default=False, description="Financial or identity fraud indicator")
    financial_risk_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Financial loss risk score")
