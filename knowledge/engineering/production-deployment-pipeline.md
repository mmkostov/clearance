---
doc_id: ENG-001
title: "Production Deployment Pipeline"
authorized_groups:
  - engineering
version: "2.1"
last_updated: "2026-11-20"
---

# Production Deployment Pipeline

All production service deployments at Northstar run through our automated GitOps CI/CD pipeline. Manual SSH deployments are strictly prohibited.

## Standard Deployment Flow
1. Open a pull request against `main` with at least one approving code review from a CODEOWNER.
2. Automated CI runs unit tests, integration tests, static analysis, and container vulnerability scans.
3. Merging to `main` builds a signed immutable container image and deploys automatically to the `staging` cluster.
4. After staging smoke tests pass, trigger a canary promotion to production via the release workflow.
5. Canary traffic ramps from 5% to 25% to 100% over 30 minutes while monitoring error rate and P95 latency SLOs.

## Rollback Procedure
If error rate exceeds 1% or P95 latency doubles during canary, the pipeline automatically halts and rolls back to the previous signed digest. Engineers can also trigger an immediate manual rollback with `release-cli rollback <service>`.

## Change Freeze Windows
Production deployments are frozen on Fridays after 14:00 UTC and during declared SEV-1 incidents unless approved by the VP of Engineering.
