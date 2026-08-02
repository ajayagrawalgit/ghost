"""Message Notification Router.

Self-contained pipeline that consumes the competition-shaped ``dataset/``
directory (12 CSVs + media) and produces the required ``output.csv`` with
columns ``message_id, action, message_type, reason, confidence,
evidence_message_ids``.

This module lives alongside Ghost's existing runtime; the two share
philosophy (LLMs extract evidence, deterministic code decides) but the
router is dataset-schema-aware while Ghost's runtime is single-message.
"""

from router.enums import MessageType, RouterAction

__all__ = ["MessageType", "RouterAction"]
