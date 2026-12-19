---
doc_id: ENG-009
title: "Kubernetes Cluster Operations Runbook"
authorized_groups:
  - engineering
version: "2.2"
last_updated: "2026-11-18"
---

# Kubernetes Cluster Operations Runbook

Production clusters run managed Kubernetes across three availability zones in `us-west-2` and `eu-central-1`.

## Diagnostic Commands
- Check pod health: `kubectl get pods -n production -l app=<service>`
- Inspect recent events: `kubectl get events -n production --sort-by='.lastTimestamp'`
- View previous crash logs: `kubectl logs <pod> -n production --previous`

## Scaling Guidelines
All stateless API deployments run Horizontal Pod Autoscalers targeting 65% CPU utilization with a minimum of 3 replicas per region. Manual replica overrides must be reverted within 24 hours.
