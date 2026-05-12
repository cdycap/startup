import json
from types import SimpleNamespace

import pytest

from app.services import llm_client as llm_client_module
from app.services.llm_client import LLMClient, LLMClientError


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):  # noqa: ANN001
        return False

    def read(self) -> bytes:
        return json.dumps(
            {"choices": [{"message": {"content": "ok"}}]}
        ).encode("utf-8")


def test_llm_client_uses_fast_model_alias(monkeypatch: pytest.MonkeyPatch) -> None:
    captured_payload: dict[str, object] = {}
    fake_settings = SimpleNamespace(
        llm_base_url="http://llm.local/v1",
        llm_api_key="",
        llm_model="gemma4:26b",
        llm_fast_model="gemma4_2b:latest",
        allowed_llm_models={"gemma4:26b", "gemma4_2b:latest"},
        agent_timeout_seconds=120,
        llm_provider="ollama",
    )

    def fake_urlopen(request, timeout: int):  # noqa: ANN001
        captured_payload.update(json.loads(request.data.decode("utf-8")))
        assert timeout == 60
        return FakeResponse()

    monkeypatch.setattr(llm_client_module, "settings", fake_settings)
    monkeypatch.setattr(llm_client_module, "urlopen", fake_urlopen)

    result = LLMClient().complete(
        system_prompt="system",
        user_prompt="user",
        model="fast",
    )

    assert captured_payload["model"] == "gemma4_2b:latest"
    assert result.model == "gemma4_2b:latest"


def test_llm_client_rejects_unallowed_model(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_settings = SimpleNamespace(
        llm_model="gemma4:26b",
        llm_fast_model="gemma4_2b:latest",
        allowed_llm_models={"gemma4:26b", "gemma4_2b:latest"},
    )
    monkeypatch.setattr(llm_client_module, "settings", fake_settings)

    with pytest.raises(LLMClientError, match="not allowed"):
        LLMClient().complete("system", "user", model="unknown-model")
