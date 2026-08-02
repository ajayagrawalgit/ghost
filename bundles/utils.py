"""Checksum and hash utilities for Execution Bundles."""

import hashlib
import json
from typing import Any


def compute_bundle_checksum(bundle_dict: dict[str, Any]) -> str:
    """Compute deterministic SHA-256 hash of bundle dictionary."""
    # Exclude checksum key itself if present
    data = {k: v for k, v in bundle_dict.items() if k != "checksum"}
    json_bytes = json.dumps(data, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(json_bytes).hexdigest()
