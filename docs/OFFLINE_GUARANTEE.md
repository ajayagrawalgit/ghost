# Offline Guarantee

Ghost does not require API keys, cloud inference, or paid services. Decision routing, replay, CSV evaluation, reports, and the dashboard run from the local repository. Ollama is detected as an optional local capability at startup; its absence is reported as a warning and never prevents the deterministic routing workflow from operating.

The health endpoint reports local dependency readiness. It does not transmit message content or telemetry off device.
