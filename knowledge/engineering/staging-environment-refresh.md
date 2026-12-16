---
doc_id: ENG-008
title: "Staging Environment Refresh"
authorized_groups:
  - engineering
version: "1.1"
last_updated: "2026-09-30"
---

# Staging Environment Refresh

The `staging` environment mirrors production topology using reduced replica counts and fully synthetic datasets.

## Refresh Cadence
A nightly job resets staging databases from anonymized schema fixtures at 04:00 UTC. Production PII is never copied into staging or local developer environments.

## Manual Refresh
To trigger an ad-hoc staging database refresh, run the `staging-refresh` workflow in GitHub Actions with your feature branch specified. Avoid running load tests on staging without notifying `#eng-platform` first.
