---
doc_id: ENG-004
title: "On-Call Rotation and Escalation"
authorized_groups:
  - engineering
version: "1.4"
last_updated: "2026-10-25"
---

# On-Call Rotation and Escalation

Each core platform service maintains a 24/7 primary and secondary on-call rotation using PagerDuty.

## Shift Schedule
Rotations run weekly from Tuesday 10:00 UTC to Tuesday 10:00 UTC. Engineers participate after completing onboarding and shadowing at least one full shift.

## Escalation Timing
- Primary acknowledges page within 10 minutes.
- Unacknowledged alerts escalate automatically to Secondary after 10 minutes.
- Unacknowledged Secondary alerts escalate to the Engineering Manager after 15 additional minutes.

## Recovery Time
Following any overnight SEV-1 or SEV-2 response lasting more than 2 hours, engineers should take the next morning off for recovery and coordinate handoff with their team lead.
