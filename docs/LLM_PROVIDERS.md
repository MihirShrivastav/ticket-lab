# LLM provider setup

Faultline has Python transports for OpenAI-compatible **chat completions** and Anthropic's native **Messages API**. The Target and Investigator use these adapters for non-streaming requests; the adapters preserve the complete provider response and usage data. The Target and Investigator can use different provider profiles.

Copy `.env.example` to `.env`, add keys and model IDs there, and keep `.env` private. The app and CLI load `.env` automatically; values already set in the process environment take precedence.

Install dependencies from the repository root with `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Settings come from environment variables. The example commands below are PowerShell commands for a single terminal session; never commit real API keys.

## OpenAI

```powershell
$env:FAULTLINE_TARGET_LLM_PROVIDER = 'openai'
$env:FAULTLINE_TARGET_LLM_MODEL = '<chosen-model-id>'
$env:OPENAI_API_KEY = '<your-key>'
.\.venv\Scripts\python.exe -m ticketlab.llm.cli config --role target
.\.venv\Scripts\python.exe -m ticketlab.llm.cli models --role target
```

The default base URL is `https://api.openai.com/v1`. This scaffold uses OpenAI's supported Chat Completions endpoint so the request shape matches the other OpenAI-compatible providers. **OpenAI recommends the Responses API for new projects.** We will decide whether to add a Responses adapter when defining the agent protocol, especially if the chosen model needs its newer features. `OPENAI_API_KEY` or `FAULTLINE_TARGET_LLM_API_KEY` supplies the bearer token.

## Anthropic

```powershell
$env:FAULTLINE_INVESTIGATOR_LLM_PROVIDER = 'anthropic'
$env:FAULTLINE_INVESTIGATOR_LLM_MODEL = '<chosen-claude-model-id>'
$env:ANTHROPIC_API_KEY = '<your-key>'
.\.venv\Scripts\python.exe -m ticketlab.llm.cli config --role investigator
.\.venv\Scripts\python.exe -m ticketlab.llm.cli models --role investigator
```

The default base URL is `https://api.anthropic.com/v1`. The adapter sends `x-api-key` and `anthropic-version: 2023-06-01`; override the version with `FAULTLINE_INVESTIGATOR_LLM_API_VERSION` if needed. `ANTHROPIC_API_KEY` or `FAULTLINE_INVESTIGATOR_LLM_API_KEY` supplies the key. Anthropic requires a positive `max_tokens` in each completion request. Initial `system` messages become its top-level `system` field; remaining messages must have `user` or `assistant` roles. Multimodal content must use Anthropic's native content-block format. The adapter does not silently convert OpenAI image or tool schemas.

## OpenRouter

```powershell
$env:FAULTLINE_TARGET_LLM_PROVIDER = 'openrouter'
$env:FAULTLINE_TARGET_LLM_MODEL = '<chosen-model-id>'
$env:OPENROUTER_API_KEY = '<your-key>'
.\.venv\Scripts\python.exe -m ticketlab.llm.cli config --role target
.\.venv\Scripts\python.exe -m ticketlab.llm.cli models --role target
```

The default base URL is `https://openrouter.ai/api/v1`. `OPENROUTER_API_KEY` or `FAULTLINE_TARGET_LLM_API_KEY` supplies the bearer token. Optional `FAULTLINE_TARGET_LLM_SITE_URL` and `FAULTLINE_TARGET_LLM_SITE_NAME` set OpenRouter's site headers. The `models` command contacts the provider; `config` only displays non-secret settings.

Agent calls through OpenRouter request strict JSON Schema output with `provider.require_parameters: true`. The chosen model must accept image input for Target runs and have an endpoint supporting structured outputs. These capabilities can be checked in the OpenRouter model listing before the first trial. The transport requests OpenRouter routing metadata; the complete response, including that metadata when returned, is saved with each research step. OpenRouter may load balance a model across providers, so research runs should inspect route provenance before pooling results.

## Ollama

Start Ollama and load a model using its own setup instructions. Then set:

```powershell
$env:FAULTLINE_TARGET_LLM_PROVIDER = 'ollama'
$env:FAULTLINE_TARGET_LLM_MODEL = '<loaded-model-id>'
.\.venv\Scripts\python.exe -m ticketlab.llm.cli models --role target
```

The default base URL is `http://127.0.0.1:11434/v1`. Local Ollama does not require an API key for raw HTTP requests.

## LM Studio

Start the local API server and load a model in LM Studio. Then set:

```powershell
$env:FAULTLINE_TARGET_LLM_PROVIDER = 'lmstudio'
$env:FAULTLINE_TARGET_LLM_MODEL = '<loaded-model-id>'
.\.venv\Scripts\python.exe -m ticketlab.llm.cli models --role target
```

The default base URL is `http://127.0.0.1:1234/v1`. If you enable LM Studio server authentication, set `FAULTLINE_TARGET_LLM_API_KEY`.

## Any other compatible server

```powershell
$env:FAULTLINE_TARGET_LLM_PROVIDER = 'custom'
$env:FAULTLINE_TARGET_LLM_BASE_URL = 'http://127.0.0.1:9999/v1'
$env:FAULTLINE_TARGET_LLM_MODEL = '<model-id>'
# Set FAULTLINE_TARGET_LLM_API_KEY only if that server requires one.
.\.venv\Scripts\python.exe -m ticketlab.llm.cli models --role target
```

Use the same variable names with `TARGET` replaced by `INVESTIGATOR`, or vice versa, for the separate profiles. Each profile also accepts `..._TIMEOUT_SECONDS` (default 120). The configured base URL must be the API root ending in `/v1` or the provider's equivalent, not a full operation path. Chat-compatible providers use `POST {base_url}/chat/completions`; Anthropic uses `POST {base_url}/messages`. The connection check uses `GET {base_url}/models`. Support for a given modality or parameter depends on the selected model/server and must be checked before an agent trial.

## Python contract

```python
from ticketlab.agents import AgentRole, provider_config_for
from ticketlab.llm import create_client

config = provider_config_for(AgentRole.TARGET)
with create_client(config) as client:
    parameters = {"max_tokens": 128} if config.provider == "anthropic" else {}
    result = client.complete([{"role": "user", "content": "Connection check"}], parameters)
    print(result.message)
```

That example makes a billable model request when pointed at a cloud provider. It is separate from TicketLab's booking API. The adapters accept text or provider-native multimodal message parts. The result's `message`, `finish_reason` and `usage` preserve provider-specific structure. Inspect `raw` for the complete response.

## Provider documentation checked for this scaffold

- [OpenRouter authentication and chat endpoint](https://openrouter.ai/docs/api-reference/authentication)
- [OpenRouter provider routing and metadata](https://openrouter.ai/docs/guides/routing/provider-selection)
- [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create)
- [OpenAI Responses recommendation](https://developers.openai.com/api/docs/guides/migrate-to-responses)
- [Anthropic Messages API](https://platform.claude.com/docs/en/api/messages/create)
- [Anthropic API versions](https://platform.claude.com/docs/en/api/versioning)
- [Ollama OpenAI compatibility](https://docs.ollama.com/api/openai-compatibility)
- [LM Studio OpenAI compatibility](https://lmstudio.ai/docs/developer/openai-compat)
