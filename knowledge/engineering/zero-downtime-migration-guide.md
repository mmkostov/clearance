---
doc_id: ENG-011
title: "Zero-Downtime Database Migration Guide"
authorized_groups:
  - engineering
version: "1.3"
last_updated: "2026-09-22"
---

# Zero-Downtime Database Migration Guide

Use the expand-and-contract pattern for all schema changes on live production tables.

## Phases
1. **Expand**: Add nullable columns or new tables without breaking existing application code.
2. **Dual-Write / Backfill**: Deploy code that writes to both old and new schemas, then backfill historical rows in bounded batches.
3. **Read Switch**: Switch reads to the new column behind a feature flag and verify consistency.
4. **Contract**: After at least one release cycle, drop the deprecated column or constraint in a separate migration.

Avoid long-running exclusive table locks (`ACCESS EXCLUSIVE`) during peak traffic hours.
