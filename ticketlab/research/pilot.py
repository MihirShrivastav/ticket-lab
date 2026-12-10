"""Retired V1 clean-run pilot identifier."""

PROTOCOL_ID = "target-clean-pilot-v1"
def validate_pilot(_config, _case_id: str, _max_actions: int, _mutation) -> None:
    """V1's prespecified protocol is retired for the redesigned world."""
    raise ValueError("target-clean-pilot-v1 is retired for the USD marketplace; define a V2 pilot before tagged trials")
