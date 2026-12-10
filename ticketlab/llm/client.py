"""Minimal synchronous HTTP transport. It does not decide agent actions."""

import logging
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

import httpx

from .config import ProviderConfig

logger = logging.getLogger("ticketlab.llm")


class ProviderError(RuntimeError):
    """A provider request failed or returned a malformed response."""


@dataclass(frozen=True)
class ChatCompletion:
    model: str | None
    message: dict[str, Any]
    finish_reason: str | None
    usage: dict[str, Any] | None
    raw: dict[str, Any]


class _HttpClient:
    """Shared connection lifecycle and response handling for provider APIs."""

    def __init__(self, config: ProviderConfig, transport: httpx.BaseTransport | None = None):
        self.config = config
        self._client = httpx.Client(
            base_url=f"{config.base_url.rstrip('/')}/",
            timeout=config.timeout_seconds,
            transport=transport,
        )

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def close(self):
        self._client.close()

    def _request(self, method: str, path: str, **kwargs):
        try:
            response = self._client.request(method, path, headers=self._headers(), **kwargs)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPStatusError as error:
            logger.warning("LLM provider %s returned HTTP %s", self.config.provider, error.response.status_code)
            raise ProviderError(f"Provider returned HTTP {error.response.status_code}") from error
        except (httpx.RequestError, ValueError) as error:
            logger.warning("LLM provider %s request failed: %s", self.config.provider, type(error).__name__)
            raise ProviderError(f"Provider request failed: {type(error).__name__}") from error
        if not isinstance(data, dict):
            raise ProviderError("Provider returned a non-object JSON response")
        return data

    def list_models(self) -> list[dict[str, Any]]:
        """Fetch models for connection checks; providers may vary in metadata."""
        data = self._request("GET", "models")
        models = data.get("data")
        if not isinstance(models, list) or not all(isinstance(model, dict) for model in models):
            raise ProviderError("Provider returned an invalid model list")
        return models


class CompatibleChatClient(_HttpClient):
    """Call `/chat/completions` on an OpenAI-compatible base URL.

    Messages may contain text or provider-supported multimodal content parts.
    The adapter preserves the provider's assistant message and complete response
    so later agent code can handle tool calls and provider-specific fields.
    """

    def __init__(self, config: ProviderConfig, transport: httpx.BaseTransport | None = None):
        if config.provider == "anthropic":
            raise ValueError("Anthropic uses AnthropicMessagesClient")
        super().__init__(config, transport=transport)

    def _headers(self):
        headers = {"Accept": "application/json"}
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        if self.config.provider == "openrouter":
            headers["X-OpenRouter-Metadata"] = "enabled"
            if self.config.site_url:
                headers["HTTP-Referer"] = self.config.site_url
            if self.config.site_name:
                headers["X-OpenRouter-Title"] = self.config.site_name
        return headers

    def complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        parameters: Mapping[str, Any] | None = None,
    ) -> ChatCompletion:
        """Send one non-streaming request; no retry or agent policy is applied."""
        if not messages:
            raise ValueError("at least one message is required")
        options = dict(parameters or {})
        reserved = {"model", "messages", "stream"} & options.keys()
        if reserved:
            raise ValueError(f"parameters cannot override {', '.join(sorted(reserved))}")
        payload = {"model": self.config.model, "messages": [dict(message) for message in messages],
                   "stream": False, **options}
        logger.info("Requesting chat completion from %s model %s", self.config.provider, self.config.model)
        data = self._request("POST", "chat/completions", json=payload)
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise ProviderError("Provider returned no completion choice")
        choice = choices[0]
        message = choice.get("message")
        if not isinstance(message, dict):
            raise ProviderError("Provider returned no assistant message")
        logger.info("Chat completion received from %s", self.config.provider)
        return ChatCompletion(
            model=data.get("model"), message=message,
            finish_reason=choice.get("finish_reason"),
            usage=data.get("usage") if isinstance(data.get("usage"), dict) else None,
            raw=data,
        )


class AnthropicMessagesClient(_HttpClient):
    """Call Anthropic's native Messages API without changing content blocks."""

    def __init__(self, config: ProviderConfig, transport: httpx.BaseTransport | None = None):
        if config.provider != "anthropic":
            raise ValueError("AnthropicMessagesClient requires the anthropic provider")
        super().__init__(config, transport=transport)

    def _headers(self):
        return {
            "Accept": "application/json",
            "x-api-key": self.config.api_key,
            "anthropic-version": self.config.api_version,
        }

    def complete(
        self,
        messages: Sequence[Mapping[str, Any]],
        parameters: Mapping[str, Any] | None = None,
    ) -> ChatCompletion:
        if not messages:
            raise ValueError("at least one message is required")
        options = dict(parameters or {})
        reserved = {"model", "messages", "stream", "system"} & options.keys()
        if reserved:
            raise ValueError(f"parameters cannot override {', '.join(sorted(reserved))}")
        max_tokens = options.get("max_tokens")
        if not isinstance(max_tokens, int) or isinstance(max_tokens, bool) or max_tokens <= 0:
            raise ValueError("Anthropic requires a positive max_tokens parameter")

        system_parts = []
        conversation = []
        for message in messages:
            role = message.get("role")
            if role == "system" and not conversation:
                content = message.get("content")
                if not isinstance(content, str) or not content.strip():
                    raise ValueError("Anthropic system messages must contain nonempty text")
                system_parts.append(content)
            elif role in ("user", "assistant"):
                conversation.append(dict(message))
            else:
                raise ValueError("Anthropic messages allow system text first, then user/assistant turns")
        if not conversation:
            raise ValueError("Anthropic requires at least one user or assistant turn")

        payload = {"model": self.config.model, "messages": conversation, "stream": False, **options}
        if system_parts:
            payload["system"] = "\n\n".join(system_parts)
        logger.info("Requesting Anthropic message from model %s", self.config.model)
        data = self._request("POST", "messages", json=payload)
        content = data.get("content")
        if data.get("role") != "assistant" or not isinstance(content, list):
            raise ProviderError("Anthropic returned no assistant content")
        logger.info("Anthropic message received")
        return ChatCompletion(
            model=data.get("model"), message={"role": "assistant", "content": content},
            finish_reason=data.get("stop_reason"),
            usage=data.get("usage") if isinstance(data.get("usage"), dict) else None,
            raw=data,
        )


def create_client(config: ProviderConfig, transport: httpx.BaseTransport | None = None):
    """Choose the correct HTTP contract for the selected provider."""
    if config.provider == "anthropic":
        return AnthropicMessagesClient(config, transport=transport)
    return CompatibleChatClient(config, transport=transport)
