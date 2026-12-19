---
doc_id: ENG-014
title: "Service-to-Service Authentication"
authorized_groups:
  - engineering
version: "1.3"
last_updated: "2026-10-07"
---

# Service-to-Service Authentication

Internal services authenticate each other using short-lived X.509 certificates managed by cert-manager and enforced via mTLS at the service mesh layer.

## Authorization Policy
Transport authentication alone does not grant broad access. Every RPC endpoint validates the caller's SPIFFE service identity against an explicit allowlist of authorized callers.

## Certificate Rotation
Certificates have a 24-hour TTL and rotate automatically at 66% lifetime with zero dropped connections.
