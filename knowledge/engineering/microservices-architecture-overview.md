---
doc_id: ENG-005
title: "Internal Microservices Architecture"
authorized_groups:
  - engineering
version: "1.8"
last_updated: "2026-11-01"
---

# Internal Microservices Architecture

Northstar's backend platform comprises six core domain services deployed on Kubernetes:
- `identity-svc`: authentication, OAuth2 token issuance, and RBAC group resolution.
- `workspace-svc`: tenant settings, project membership, and document metadata.
- `ingest-worker`: asynchronous file parsing, chunking, and embedding generation.
- `search-api`: hybrid vector and keyword search with mandatory tenant filters.
- `billing-svc`: usage metering and invoice event emission.
- `notify-svc`: transactional email and Slack webhook delivery.

## Inter-Service Contracts
Services communicate synchronously over internal gRPC with mutual TLS (mTLS) and asynchronously via Kafka topics for domain events. Direct cross-service database reads are prohibited.
