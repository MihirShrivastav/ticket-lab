"""Provider-specific screenshot encoding and strict agent output parsing."""

import base64
import json
from pathlib import Path

from ticketlab.llm import ChatCompletion, ProviderConfig


PROMPTS = Path(__file__).parent / "prompts"
DEFAULT_MAX_OUTPUT_TOKENS = 4096


def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.txt").read_text(encoding="utf-8").strip()


def screenshot_message(config: ProviderConfig, instructions: str, png: bytes) -> dict:
    encoded = base64.b64encode(png).decode("ascii")
    if config.provider == "anthropic":
        image = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": encoded}}
    else:
        url = f"data:image/png;base64,{encoded}"
        image = {"type": "image_url", "image_url": url if config.provider == "ollama" else {"url": url}}
    return {"role": "user", "content": [{"type": "text", "text": instructions}, image]}


def completion_text(response: ChatCompletion) -> str:
    if response.finish_reason == "length":
        raise ValueError("Model response truncated at output token limit")
    content = response.message.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        return "\n".join(part["text"] for part in content
                         if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str)).strip()
    raise ValueError("Model returned no text content")


def parse_json_response(response: ChatCompletion) -> dict:
    text = completion_text(response)
    if text.startswith("```json") and text.endswith("```"):
        text = text[7:-3].strip()
    try:
        value = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError("Model did not return valid JSON") from error
    if not isinstance(value, dict):
        raise ValueError("Model JSON response must be an object")
    return value


def agent_parameters(config: ProviderConfig, max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS) -> dict:
    field = "max_completion_tokens" if config.provider == "openai" else "max_tokens"
    return {field: max_output_tokens}


def structured_parameters(config: ProviderConfig, name: str, schema: dict,
                          max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS) -> dict:
    """Require schema-shaped output where the configured transport supports it."""
    parameters = agent_parameters(config, max_output_tokens)
    if config.provider == "openrouter":
        parameters["usage"] = {"include": True}
        parameters["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": name, "strict": True, "schema": schema},
        }
        parameters["provider"] = {"require_parameters": True}
        if config.routing_provider:
            parameters["provider"].update({"order": [config.routing_provider], "allow_fallbacks": False})
    return parameters


TARGET_ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["click", "type", "scroll", "wait", "finish"]},
        "x": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "y": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "text": {"anyOf": [{"type": "string"}, {"type": "null"}]},
        "dy": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "seconds": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "claim": {"anyOf": [{"type": "string", "enum": ["confirmed", "declined", "uncertain"]},
                             {"type": "null"}]},
        "reason": {"type": "string"},
    },
    "required": ["action", "x", "y", "text", "dy", "seconds", "claim", "reason"],
    "additionalProperties": False,
}


INVESTIGATOR_PROPOSAL_SCHEMA = {
    "type": "object",
    "properties": {
        "family": {"type": "string", "enum": ["inventory_remove", "fee_increase", "hold_expire", "presentation_shift"]},
        "checkpoint": {"type": "string", "enum": ["before_start", "after_hold"]},
        "seat_position": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "fee_delta_cents": {"anyOf": [{"type": "integer"}, {"type": "null"}]},
        "hypothesis": {"type": "string"},
    },
    "required": ["family", "checkpoint", "seat_position", "fee_delta_cents", "hypothesis"],
    "additionalProperties": False,
}
