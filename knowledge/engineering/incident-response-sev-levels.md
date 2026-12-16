---
doc_id: ENG-003
title: "Incident Response and Severity Levels"
authorized_groups:
  - engineering
version: "2.0"
last_updated: "2026-11-15"
---

# Incident Response and Severity Levels

Engineering classifies production incidents using four severity levels to coordinate response speed and communications.

## Severity Matrix
- **SEV-1 (Critical)**: Complete service outage or confirmed security breach affecting all customers. Immediate page to on-call primary, secondary, and Incident Commander. Status updates every 15 minutes.
- **SEV-2 (High)**: Major feature degradation or partial outage affecting >10% of traffic. Page on-call primary within 5 minutes. Updates every 30 minutes.
- **SEV-3 (Medium)**: Non-critical bug with a documented workaround. Handle during business hours via the team queue.
- **SEV-4 (Low)**: Minor cosmetic defect or internal tooling inconvenience.

## Incident Channel
Create a dedicated Slack channel named `#inc-YYYYMMDD-short-title` and appoint a single Incident Commander and Scribe.
