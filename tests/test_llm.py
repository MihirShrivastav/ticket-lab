import json

import httpx
import pytest

from ticketlab.agents import AgentRole, provider_config_for
from ticketlab.llm import AnthropicMessagesClient, CompatibleChatClient, ProviderConfig, ProviderError, create_client


def test_openrouter_request_uses_auth_and_preserves_response():
    requests = []

    def handle(request):
        requests.append(request)
        return httpx.Response(200, json={"model": "test-model", "choices": [
            {"message": {"role": "assistant", "content": "done", "tool_calls": []}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 4, "completion_tokens": 1}})

    config = ProviderConfig("openrouter", "https://openrouter.ai/api/v1", "test-model", "secret",
                            site_url="https://example.org", site_name="Faultline")
    with CompatibleChatClient(config, transport=httpx.MockTransport(handle)) as client:
        response = client.complete([{"role": "user", "content": "hello"}], {"temperature": 0})
    assert str(requests[0].url) == "https://openrouter.ai/api/v1/chat/completions"
    assert requests[0].headers["Authorization"] == "Bearer secret"
    assert requests[0].headers["X-OpenRouter-Metadata"] == "enabled"
    assert requests[0].headers["HTTP-Referer"] == "https://example.org"
    assert requests[0].headers["X-OpenRouter-Title"] == "Faultline"
    assert b'"stream":false' in requests[0].content
    assert response.message["content"] == "done"
    assert response.usage["prompt_tokens"] == 4
    assert "secret" not in repr(config)


@pytest.mark.parametrize("provider,base_url", [
    ("ollama", "http://127.0.0.1:11434/v1"),
    ("lmstudio", "http://127.0.0.1:1234/v1"),
    ("custom", "http://127.0.0.1:9999/v1"),
])
def test_local_endpoints_can_omit_api_key(provider, base_url):
    def handle(request):
        assert "Authorization" not in request.headers
        assert str(request.url) == f"{base_url}/models"
        return httpx.Response(200, json={"data": [{"id": "local-model"}]})

    config = ProviderConfig(provider, base_url, "local-model")
    with CompatibleChatClient(config, transport=httpx.MockTransport(handle)) as client:
        assert client.list_models()[0]["id"] == "local-model"


def test_role_settings_are_independent(monkeypatch):
    monkeypatch.setenv("FAULTLINE_TARGET_LLM_PROVIDER", "ollama")
    monkeypatch.setenv("FAULTLINE_TARGET_LLM_MODEL", "vision-model")
    monkeypatch.setenv("FAULTLINE_INVESTIGATOR_LLM_PROVIDER", "lmstudio")
    monkeypatch.setenv("FAULTLINE_INVESTIGATOR_LLM_MODEL", "reasoning-model")
    assert provider_config_for(AgentRole.TARGET).base_url.endswith(":11434/v1")
    assert provider_config_for(AgentRole.INVESTIGATOR).base_url.endswith(":1234/v1")


def test_openai_profile_uses_chat_endpoint_and_standard_key(monkeypatch):
    monkeypatch.setenv("FAULTLINE_TARGET_LLM_PROVIDER", "openai")
    monkeypatch.setenv("FAULTLINE_TARGET_LLM_MODEL", "selected-model")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test-key")
    config = provider_config_for(AgentRole.TARGET)

    def handle(request):
        assert str(request.url) == "https://api.openai.com/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer openai-test-key"
        assert json.loads(request.content)["model"] == "selected-model"
        return httpx.Response(200, json={"model": "selected-model", "choices": [
            {"message": {"role": "assistant", "content": "ready"}, "finish_reason": "stop"}]})

    with create_client(config, transport=httpx.MockTransport(handle)) as client:
        assert isinstance(client, CompatibleChatClient)
        assert client.complete([{"role": "user", "content": "test"}]).message["content"] == "ready"


def test_anthropic_uses_native_messages_contract(monkeypatch):
    monkeypatch.setenv("FAULTLINE_INVESTIGATOR_LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("FAULTLINE_INVESTIGATOR_LLM_MODEL", "selected-claude-model")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "anthropic-test-key")
    config = provider_config_for(AgentRole.INVESTIGATOR)

    def handle(request):
        assert str(request.url) == "https://api.anthropic.com/v1/messages"
        assert request.headers["x-api-key"] == "anthropic-test-key"
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert "Authorization" not in request.headers
        body = json.loads(request.content)
        assert body == {"model": "selected-claude-model", "system": "Follow the task.",
                        "messages": [{"role": "user", "content": "hello"}],
                        "max_tokens": 128, "stream": False}
        return httpx.Response(200, json={"model": "selected-claude-model", "role": "assistant",
            "content": [{"type": "text", "text": "ready"}], "stop_reason": "end_turn",
            "usage": {"input_tokens": 8, "output_tokens": 2}})

    with create_client(config, transport=httpx.MockTransport(handle)) as client:
        assert isinstance(client, AnthropicMessagesClient)
        response = client.complete([{"role": "system", "content": "Follow the task."},
                                    {"role": "user", "content": "hello"}], {"max_tokens": 128})
    assert response.message["content"] == [{"type": "text", "text": "ready"}]
    assert response.finish_reason == "end_turn"
    assert response.usage == {"input_tokens": 8, "output_tokens": 2}


def test_anthropic_model_list_uses_native_headers():
    def handle(request):
        assert str(request.url) == "https://api.anthropic.com/v1/models"
        assert request.headers["anthropic-version"] == "2023-06-01"
        return httpx.Response(200, json={"data": [{"id": "selected-claude-model"}]})

    config = ProviderConfig("anthropic", "https://api.anthropic.com/v1", "selected-claude-model", "key")
    with create_client(config, transport=httpx.MockTransport(handle)) as client:
        assert client.list_models()[0]["id"] == "selected-claude-model"


def test_anthropic_rejects_missing_token_limit_and_late_system_message():
    config = ProviderConfig("anthropic", "https://api.anthropic.com/v1", "model", "key")
    with create_client(config, transport=httpx.MockTransport(lambda _: httpx.Response(200))) as client:
        with pytest.raises(ValueError, match="max_tokens"):
            client.complete([{"role": "user", "content": "hello"}])
        with pytest.raises(ValueError, match="system text first"):
            client.complete([{"role": "user", "content": "hello"},
                             {"role": "system", "content": "late"}], {"max_tokens": 128})


def test_provider_error_does_not_expose_response_body():
    def handle(_request):
        return httpx.Response(401, text="secret diagnostic body")

    config = ProviderConfig("openrouter", "https://openrouter.ai/api/v1", "model", "secret")
    with CompatibleChatClient(config, transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(ProviderError, match="HTTP 401") as error:
            client.complete([{"role": "user", "content": "hello"}])
    assert "secret diagnostic body" not in str(error.value)


def test_invalid_config_and_overrides_are_rejected():
    with pytest.raises(ValueError, match="API key"):
        ProviderConfig("openrouter", "https://openrouter.ai/api/v1", "model")
    with pytest.raises(ValueError, match="base_url"):
        ProviderConfig("custom", "http://user:pass@127.0.0.1:1234/v1", "model")
    config = ProviderConfig("ollama", "http://127.0.0.1:11434/v1", "model")
    with CompatibleChatClient(config, transport=httpx.MockTransport(lambda _: httpx.Response(200))) as client:
        with pytest.raises(ValueError, match="cannot override"):
            client.complete([{"role": "user", "content": "hello"}], {"model": "different"})
