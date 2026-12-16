---
doc_id: ENG-002
title: "Database Backup and Recovery Policy"
authorized_groups:
  - engineering
version: "1.6"
last_updated: "2026-11-10"
---

# Database Backup and Recovery Policy

Northstar's production PostgreSQL clusters use automated snapshots and continuous write-ahead log (WAL) archiving.

## Backup Schedule and Retention
- **Full automated snapshots**: performed every 24 hours at 02:00 UTC.
- **Retention window**: daily snapshots are retained for 30 days; monthly archive snapshots are retained for 12 months.
- **Point-in-time recovery (PITR)**: continuous WAL archiving supports recovery to any second within the last 7 days.

## Recovery Objectives
- Recovery Point Objective (RPO): 5 minutes.
- Recovery Time Objective (RTO): 45 minutes for primary customer databases.

## Restore Drills
Database reliability engineers execute an automated restore verification drill into an isolated recovery account every quarter and record checksums in the compliance log.
