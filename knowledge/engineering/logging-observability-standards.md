---
doc_id: ENG-010
title: "Logging and Observability Standards"
authorized_groups:
  - engineering
version: "1.4"
last_updated: "2026-10-19"
---

# Logging and Observability Standards

Every production service must emit structured JSON logs, Prometheus metrics, and OpenTelemetry distributed traces.

## Required Log Fields
- `timestamp` (ISO 8601 UTC)
- `level` (`DEBUG`, `INFO`, `WARN`, `ERROR`)
- `service`
- `request_id` and `trace_id`
- `event` (bounded event identifier)

## Redaction Policy
Never log passwords, bearer tokens, session cookies, API keys, or raw customer request bodies. Error logs should record error class and safe metadata only.
