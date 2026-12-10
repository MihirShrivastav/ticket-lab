"""Configuration for cloud and local model API endpoints."""

import os
from dataclasses import dataclass, field
from urllib.parse import urlsplit


DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "openrouter": "https://openrouter.ai/api/v1",
    "ollama": "http://127.0.0.1:11434/v1",
    "lmstudio": "http://127.0.0.1:1234/v1",
}


@dataclass(frozen=True)
class ProviderConfig:
    provider: str
    base_url: str
    model: str
    api_key: str | None = field(default=None, repr=False)
    timeout_seconds: float = 120.0
    site_url: str | None = None
    site_name: str | None = None
    api_version: str = "2023-06-01"
    routing_provider: str | None = None

    def __post_init__(self):
        if self.provider not in (*DEFAULT_BASE_URLS, "custom"):
            raise ValueError("provider must be openai, anthropic, openrouter, ollama, lmstudio, or custom")
        if not self.model.strip():
            raise ValueError("model is required")
        parsed = urlsplit(self.base_url)
        if (parsed.scheme not in ("http", "https") or not parsed.netloc
                or parsed.username or parsed.password or parsed.query or parsed.fragment):
            raise ValueError("base_url must be an HTTP(S) URL without credentials, query, or fragment")
        if self.provider in ("openai", "anthropic", "openrouter") and not self.api_key:
            raise ValueError(f"{self.provider} requires an API key")
        if self.provider == "anthropic" and not self.api_version.strip():
            raise ValueError("Anthropic requires an API version")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

    @classmethod
    def from_env(cls, prefix: str = "FAULTLINE_LLM", model: str | None = None):
        """Load a named profile. A future agent can use its own env prefix."""
        provider = os.getenv(f"{prefix}_PROVIDER", "openrouter").strip().lower()
        base_url = os.getenv(f"{prefix}_BASE_URL") or DEFAULT_BASE_URLS.get(provider, "")
        api_key = os.getenv(f"{prefix}_API_KEY")
        if provider == "openrouter" and not api_key:
            api_key = os.getenv("OPENROUTER_API_KEY")
        elif provider == "openai" and not api_key:
            api_key = os.getenv("OPENAI_API_KEY")
        elif provider == "anthropic" and not api_key:
            api_key = os.getenv("ANTHROPIC_API_KEY")
        return cls(
            provider=provider,
            base_url=base_url.rstrip("/"),
            model=model if model is not None else os.getenv(f"{prefix}_MODEL", ""),
            api_key=api_key,
            timeout_seconds=float(os.getenv(f"{prefix}_TIMEOUT_SECONDS", "120")),
            site_url=os.getenv(f"{prefix}_SITE_URL"),
            site_name=os.getenv(f"{prefix}_SITE_NAME"),
            api_version=os.getenv(f"{prefix}_API_VERSION", "2023-06-01"),
        )
