from typing import Any


def assert_agent_contract_response(payload: dict[str, Any]) -> None:
    required_keys = {
        "request_id",
        "agent",
        "status",
        "summary",
        "findings",
        "risks",
        "next_actions",
        "evidence",
        "confidence",
        "handoff",
    }
    assert required_keys <= payload.keys()
    assert payload["status"] in {
        "completed",
        "needs_more_input",
        "blocked",
        "needs_expert_review",
        "failed",
    }
    assert isinstance(payload["summary"], str)
    assert isinstance(payload["findings"], list)
    assert isinstance(payload["risks"], list)
    assert isinstance(payload["next_actions"], list)
    assert isinstance(payload["evidence"], list)
    assert isinstance(payload["confidence"], dict)
    assert "score" in payload["confidence"]
    assert "reason" in payload["confidence"]
