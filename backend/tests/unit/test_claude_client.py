import httpx

from app.core.config import Settings
from app.integrations.claude_client import ClaudeClient


def test_research_request_uses_bounded_web_search_and_preserves_citations(
    monkeypatch,
) -> None:
    captured: dict[str, object] = {}
    response_data = {
        "content": [
            {"type": "server_tool_use", "name": "web_search"},
            {
                "type": "text",
                "text": '{"summary":"Cited report"}',
                "citations": [
                    {
                        "type": "web_search_result_location",
                        "url": "https://example.test/about",
                        "title": "Company about page",
                        "cited_text": "The company describes its product.",
                    }
                ],
            },
        ]
    }

    def fake_post(*_args, **kwargs):
        captured.update(kwargs)
        return httpx.Response(
            200,
            json=response_data,
            request=httpx.Request("POST", "https://api.anthropic.com/v1/messages"),
        )

    monkeypatch.setattr("app.integrations.claude_client.httpx.post", fake_post)
    client = ClaudeClient(Settings(ANTHROPIC_API_KEY="test-key"))

    content, sources = client.generate_research_json("Research this company.")

    request_payload = captured["json"]
    assert isinstance(request_payload, dict)
    assert request_payload["tools"] == [
        {"type": "web_search_20250305", "name": "web_search", "max_uses": 3}
    ]
    assert content == {"summary": "Cited report"}
    assert sources == [
        {
            "title": "Company about page",
            "url": "https://example.test/about",
            "cited_text": "The company describes its product.",
        }
    ]
