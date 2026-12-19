"""End-to-end FastAPI endpoint tests using mocked LLM and in-memory Qdrant."""

import httpx

from app.config import Settings
from app.main import create_app
from app.schemas.llm import RouterDecision


async def test_api_endpoints_and_approval_flow(sample_retriever, fake_llm, tmp_path) -> None:
    settings = Settings(
        sqlite_db_path=str(tmp_path / "clearance.db"),
        checkpoint_db_path=str(tmp_path / "checkpoints.db"),
    )
    app = create_app(
        settings=settings,
        llm_override=fake_llm,
        retriever_override=sample_retriever,
    )

    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://testserver",
        ) as client,
    ):
        # 1. Health endpoint
        health = await client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["status"] == "ok"

        # 2. Identities endpoint
        identities = await client.get("/api/identities")
        assert identities.status_code == 200
        assert [i["id"] for i in identities.json()] == ["general", "engineering", "hr-finance"]

        # 3. Missing identity fails closed with 401
        unauth = await client.post("/api/chat", json={"message": "Hello"})
        assert unauth.status_code == 401

        # 4. Knowledge chat as Engineering
        chat_res = await client.post(
            "/api/chat",
            headers={"X-Demo-Identity": "engineering"},
            json={"message": "How does production deployment work?"},
        )
        assert chat_res.status_code == 200
        chat_data = chat_res.json()
        assert chat_data["status"] == "answered"
        assert len(chat_data["citations"]) == 1
        conv_id = chat_data["conversation_id"]

        # 5. Cross-user conversation read returns 403
        cross_read = await client.get(
            f"/api/conversations/{conv_id}",
            headers={"X-Demo-Identity": "general"},
        )
        assert cross_read.status_code == 403

        own_read = await client.get(
            f"/api/conversations/{conv_id}",
            headers={"X-Demo-Identity": "engineering"},
        )
        assert own_read.status_code == 200
        assert len(own_read.json()["messages"]) == 2

        # 6. State-changing tool request pauses and appears in /api/approvals
        fake_llm.router_decision = RouterDecision(
            intent="tool_request",
            reason="Create ticket.",
            tool_name="create_ticket",
            title="API approval test",
            description="Created via approval flow.",
            priority="high",
        )
        pending_chat = await client.post(
            "/api/chat",
            headers={"X-Demo-Identity": "engineering"},
            json={"message": "Create a high priority ticket", "conversation_id": conv_id},
        )
        assert pending_chat.status_code == 200
        approval_id = pending_chat.json()["pending_approval_id"]
        assert pending_chat.json()["status"] == "pending_approval"
        assert approval_id is not None

        approvals = await client.get("/api/approvals")
        assert approvals.status_code == 200
        assert any(a["id"] == approval_id for a in approvals.json())

        # 7. Approve resumes execution
        approved = await client.post(
            f"/api/approvals/{approval_id}/approve",
            headers={"X-Demo-Identity": "engineering"},
            json={"note": "Looks good."},
        )
        assert approved.status_code == 200
        assert approved.json()["status"] == "executed"

        # 8. Re-approving returns 409 Conflict
        dup = await client.post(
            f"/api/approvals/{approval_id}/approve",
            headers={"X-Demo-Identity": "engineering"},
            json={},
        )
        assert dup.status_code == 409
