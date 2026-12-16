---
doc_id: ENG-006
title: "API Gateway and Rate Limiting"
authorized_groups:
  - engineering
version: "1.5"
last_updated: "2026-10-12"
---

# API Gateway and Rate Limiting

All external traffic enters Northstar through the Envoy-based API Gateway before reaching internal services.

## Rate Limit Tiers
- Public unauthenticated endpoints: 60 requests per minute per IP.
- Standard authenticated API clients: 1,200 requests per minute per API key.
- Bulk export endpoints: 30 requests per minute per workspace.

## Enforcement
Limits are enforced using a Redis-backed atomic sliding window counter. Exceeded requests receive HTTP `429 Too Many Requests` along with an accurate `Retry-After` header in seconds.
