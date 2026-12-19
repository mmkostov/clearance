"""Citation verification node combining deterministic checks and semantic verification."""

import time
from typing import Any

from langchain_core.messages import AIMessage

from app.graph.deps import GraphDependencies
from app.graph.state import AgentState
from app.security.policy import can_access_groups


def make_verify_node(deps: GraphDependencies) -> Any:
    """Create the citation verifier node bound to runtime dependencies."""

    async def verify_node(state: AgentState) -> dict[str, Any]:
        started = time.perf_counter()
        user_groups = state.get("user_groups") or []
        chunks = state.get("retrieved_chunks") or []
        answer = (state.get("generated_answer") or "").strip()
        claims = state.get("claims") or []

        chunk_map: dict[str, dict[str, Any]] = {c["chunk_id"]: c for c in chunks}

        # Deterministic check 0: answer and claims must exist.
        if not answer or not claims:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return {
                "verification_passed": False,
                "verification_reason": "Answer or structured claims list is empty.",
                "citations": [],
                "trace": [
                    {
                        "node": "Verifier",
                        "summary": "failed (missing claims)",
                        "duration_ms": elapsed_ms,
                    }
                ],
            }

        referenced_ids: list[str] = []
        claims_with_evidence: list[dict[str, Any]] = []

        for claim in claims:
            statement = str(claim.get("statement", "")).strip()
            chunk_ids = [str(cid) for cid in (claim.get("chunk_ids") or [])]

            # Deterministic check 3: every substantive claim must have evidence.
            if not statement or not chunk_ids:
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                return {
                    "verification_passed": False,
                    "verification_reason": "One or more factual claims lack supporting citations.",
                    "citations": [],
                    "trace": [
                        {
                            "node": "Verifier",
                            "summary": "failed (uncited claim)",
                            "duration_ms": elapsed_ms,
                        }
                    ],
                }

            evidence_texts: list[str] = []
            for cid in chunk_ids:
                # Deterministic check 1: citation must reference a retrieved chunk.
                chunk = chunk_map.get(cid)
                if chunk is None:
                    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                    return {
                        "verification_passed": False,
                        "verification_reason": f"Citation references unretrieved chunk {cid}.",
                        "citations": [],
                        "trace": [
                            {
                                "node": "Verifier",
                                "summary": f"failed (unknown citation {cid})",
                                "duration_ms": elapsed_ms,
                            }
                        ],
                    }

                # Deterministic check 2: cited chunk must be authorized for caller.
                if not can_access_groups(user_groups, chunk.get("authorized_groups")):
                    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                    return {
                        "verification_passed": False,
                        "verification_reason": f"Citation references unauthorized chunk {cid}.",
                        "citations": [],
                        "trace": [
                            {
                                "node": "Verifier",
                                "summary": "failed (unauthorized citation)",
                                "duration_ms": elapsed_ms,
                            }
                        ],
                    }

                evidence_texts.append(f"[{cid}] {chunk['content']}")
                if cid not in referenced_ids:
                    referenced_ids.append(cid)

            claims_with_evidence.append(
                {
                    "statement": statement,
                    "evidence": evidence_texts,
                }
            )

        # Semantic check 4: independent LLM verification that evidence supports claims.
        semantic_result = await deps.llm.verify_claims(
            query=state.get("original_query", ""),
            answer=answer,
            claims_with_evidence=claims_with_evidence,
        )
        decision = semantic_result.data
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

        if not decision.all_supported:
            return {
                "verification_passed": False,
                "verification_reason": decision.reason,
                "citations": [],
                "token_usage": semantic_result.to_usage_dict(),
                "trace": [
                    {
                        "node": "Verifier",
                        "summary": "failed (claim not supported by evidence)",
                        "duration_ms": elapsed_ms,
                    }
                ],
            }

        citations: list[dict[str, Any]] = []
        for idx, cid in enumerate(referenced_ids, start=1):
            c = chunk_map[cid]
            citations.append(
                {
                    "index": idx,
                    "doc_id": c["doc_id"],
                    "chunk_id": c["chunk_id"],
                    "title": c["title"],
                    "authorized_groups": c["authorized_groups"],
                    "version": c["version"],
                    "last_updated": c["last_updated"],
                    "excerpt": c["content"],
                }
            )

        return {
            "verification_passed": True,
            "verification_reason": decision.reason,
            "citations": citations,
            "final_answer": answer,
            "final_status": "answered",
            "messages": [AIMessage(content=answer)],
            "token_usage": semantic_result.to_usage_dict(),
            "trace": [
                {
                    "node": "Verifier",
                    "summary": f"citations validated ({len(citations)} sources)",
                    "duration_ms": elapsed_ms,
                }
            ],
        }

    return verify_node
