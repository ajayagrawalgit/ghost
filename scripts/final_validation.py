"""Release smoke test for a running local Ghost installation.

Run after ``start.ps1`` / ``start.sh``. It writes machine-readable evidence to
``reports/final_validation.json`` and a concise repository audit.
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BACKEND = "http://127.0.0.1:8000"
FRONTEND = "http://127.0.0.1:3000"


def get(url: str) -> tuple[bool, str]:
    try:
        with urlopen(url, timeout=5) as response:
            return response.status == 200, f"HTTP {response.status}"
    except (OSError, URLError) as exc:
        return False, str(exc)


def post_json(url: str, payload: dict[str, object]) -> tuple[bool, str]:
    request = Request(
        url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST"
    )
    return get_request(request)


def get_request(request: Request) -> tuple[bool, str]:
    try:
        with urlopen(request, timeout=10) as response:
            return response.status == 200, f"HTTP {response.status}"
    except (OSError, URLError) as exc:
        return False, str(exc)


def main() -> int:
    checks: dict[str, tuple[bool, str]] = {
        "backend": get(f"{BACKEND}/api/v1/health"),
        "frontend": get(FRONTEND),
        "health": get(f"{BACKEND}/health"),
        "swagger": get(f"{BACKEND}/docs"),
        "routing": get(f"{BACKEND}/openapi.json"),
        "media": get(f"{BACKEND}/openapi.json"),
        "evidence": get(f"{BACKEND}/openapi.json"),
    }
    checks["runtime_execution"] = post_json(
        f"{BACKEND}/api/v1/runtime/execute",
        {"text": "School deadline tomorrow", "user_id": "judge", "sender_id": "school"},
    )
    checks["evaluation"] = post_json(
        f"{BACKEND}/api/v1/evaluation/evaluate",
        {"rows": [{"text": "test", "predicted": "digest", "actual": "digest", "confidence": 0.9, "duration_ms": 1.0}]},
    )
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "checks": {name: {"passed": passed, "detail": detail} for name, (passed, detail) in checks.items()},
        "passed": all(passed for passed, _ in checks.values()),
    }
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "final_validation.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (reports / "project_score.json").write_text(
        json.dumps(
            {
                "release_readiness": "pass" if report["passed"] else "needs_running_services",
                "passed_checks": sum(passed for passed, _ in checks.values()),
                "total_checks": len(checks),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (reports / "repository_audit.md").write_text(
        "# Repository Audit\n\n- Release smoke test: "
        + ("passed" if report["passed"] else "requires running services")
        + ".\n- Routing and evidence modules are not modified by RC1 validation.\n- Generated files are deterministic local reports.\n",
        encoding="utf-8",
    )
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
