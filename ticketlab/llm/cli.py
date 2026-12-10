"""Inspect provider configuration and optionally check model-list connectivity."""

import argparse
import json
import logging

from ticketlab.agents import AgentRole, provider_config_for

from .client import ProviderError, create_client


def main():
    parser = argparse.ArgumentParser(description="Faultline LLM provider checks")
    parser.add_argument("command", choices=("config", "models"))
    parser.add_argument("--role", choices=[role.value for role in AgentRole], default="target")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    try:
        config = provider_config_for(AgentRole(args.role))
        if args.command == "config":
            result = {"role": args.role, "provider": config.provider, "base_url": config.base_url,
                      "model": config.model, "api_key_configured": bool(config.api_key),
                      "timeout_seconds": config.timeout_seconds}
            if config.provider == "anthropic":
                result["api_version"] = config.api_version
        else:
            with create_client(config) as client:
                result = {"role": args.role, "models": [model.get("id") for model in client.list_models()]}
    except (ValueError, ProviderError) as error:
        parser.exit(1, f"Configuration or provider check failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
