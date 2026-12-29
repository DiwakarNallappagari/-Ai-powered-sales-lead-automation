from fastapi.testclient import TestClient

from app.integrations.claude_client import ClaudeClient


def _create_lead(client: TestClient) -> str:
    response = client.post(
        "/api/v1/leads",
        json={
            "email": "maya@northstar.example",
            "first_name": "Maya",
            "last_name": "Chen",
            "job_title": "Security Director",
            "company_name": "Northstar Security",
            "company_industry": "Cybersecurity",
            "company_description": "A synthetic software company used in tests.",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_ai_features_return_labeled_fallback_without_api_key(client: TestClient) -> None:
    lead_id = _create_lead(client)

    research = client.post(f"/api/v1/leads/{lead_id}/research", json={})
    assert research.status_code == 200
    assert research.json()["status"] == "fallback"
    assert "no external company research" in research.json()["summary"]
    assert research.json()["uncertainties"]

    drafts = client.post(f"/api/v1/leads/{lead_id}/generate-outreach", json={})
    assert drafts.status_code == 200
    assert drafts.json()["status"] == "draft"
    assert drafts.json()["context_used"]["generation_status"] == "fallback"
    assert "Maya" in drafts.json()["body"]
    assert "not automatically" not in drafts.json()["body"].lower()

    edited = client.patch(
        f"/api/v1/outreach-drafts/{drafts.json()['id']}",
        json={"subject": "Edited subject", "status": "approved"},
    )
    assert edited.status_code == 200
    assert edited.json()["subject"] == "Edited subject"
    assert edited.json()["status"] == "approved"
    assert edited.json()["approved_at"] is not None

    assert len(client.get(f"/api/v1/leads/{lead_id}/research").json()) == 1
    assert len(client.get(f"/api/v1/leads/{lead_id}/outreach").json()) == 1


def test_company_research_uses_validated_mocked_claude_response(
    client: TestClient,
    monkeypatch,
) -> None:
    lead_id = _create_lead(client)

    def fake_generate_json(
        _client: ClaudeClient,
        _prompt: str,
    ) -> tuple[dict[str, object], list[dict[str, str | None]]]:
        return (
            {
                "summary": "Research summary based on cited company information.",
                "industry": "Cybersecurity",
                "business_model": "Subscription security software",
                "employee_range": "201-500",
                "products_services": ["Security platform"],
                "potential_customer_fit": "Potential fit for teams with compliance needs.",
                "confidence_score": 82,
                "business_needs": ["Review security controls"],
                "product_opportunities": ["Explore a compliance workflow"],
                "evidence_notes": ["Company profile source"],
                "uncertainties": ["Current priorities were not provided"],
                "unknown_fields": ["Current buying intent"],
            },
            [
                {
                    "title": "Northstar company profile",
                    "url": "https://northstar.example/about",
                    "cited_text": "The company profile describes its security platform.",
                }
            ],
        )

    monkeypatch.setattr(ClaudeClient, "generate_research_json", fake_generate_json)
    response = client.post(f"/api/v1/leads/{lead_id}/research", json={})

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["business_needs"] == ["Review security controls"]
    assert response.json()["business_model"] == "Subscription security software"
    assert response.json()["sources"][0]["url"] == "https://northstar.example/about"
    assert response.json()["confidence_score"] == 82
    assert "Current buying intent" in response.json()["unknown_fields"]


def test_company_research_requires_company_context(client: TestClient) -> None:
    created = client.post(
        "/api/v1/leads",
        json={"email": "solo@personal.example", "first_name": "Solo"},
    )
    assert created.status_code == 201
    response = client.post(f"/api/v1/leads/{created.json()['id']}/research", json={})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "company_context_required"
