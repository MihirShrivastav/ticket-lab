"""Separate model profiles for the Target and Investigator roles."""

from enum import Enum

from ticketlab.llm import ProviderConfig


class AgentRole(str, Enum):
    TARGET = "target"
    INVESTIGATOR = "investigator"


def provider_config_for(role: AgentRole) -> ProviderConfig:
    """Read role-specific provider settings without defining agent behavior."""
    return ProviderConfig.from_env(f"FAULTLINE_{role.value.upper()}_LLM")
