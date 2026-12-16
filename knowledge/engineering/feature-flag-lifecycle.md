---
doc_id: ENG-012
title: "Feature Flag Lifecycle"
authorized_groups:
  - engineering
version: "1.0"
last_updated: "2026-08-29"
---

# Feature Flag Lifecycle

Feature flags decouple code deployment from feature release and allow rapid rollback without redeployment.

## Flag Categories
- **Release flags**: temporary flags controlling progressive rollouts; must be removed within 30 days of reaching 100% traffic.
- **Operational kill switches**: permanent circuit breakers for disabling expensive or degraded subsystems.
- **Experiment flags**: A/B test controls owned by Product Analytics.

Always define a safe default fallback state (typically `false`) in case the flag evaluation service is unreachable.
