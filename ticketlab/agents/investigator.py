"""Adaptive proposal agent constrained by the mutation schema."""

import hashlib
import json
import logging

from ticketlab.llm import ProviderConfig, create_client
from ticketlab.research.llm_io import INVESTIGATOR_PROPOSAL_SCHEMA, parse_json_response, prompt, structured_parameters
from ticketlab.research.mutations import CATALOGUE, validate
from ticketlab.research.schemas import MutationSpec


logger = logging.getLogger("ticketlab.investigator")


def investigator_prompt_hash():
    return hashlib.sha256(prompt("investigator").encode("utf-8")).hexdigest()


class InvestigatorAgent:
    def __init__(self, config: ProviderConfig):
        self.config = config

    def propose(self, trial_feedback: list[dict]) -> dict:
        # Feedback is intentionally structured and limited; no backend mutation access.
        context = {"allowed_mutations": CATALOGUE, "previous_trials": trial_feedback[-20:]}
        with create_client(self.config) as client:
            response = client.complete(
                [{"role": "system", "content": prompt("investigator")},
                 {"role": "user", "content": json.dumps(context)}],
                structured_parameters(self.config, "investigator_proposal", INVESTIGATOR_PROPOSAL_SCHEMA),
            )
        proposal = validate(MutationSpec.model_validate(parse_json_response(response)))
        logger.info("Investigator proposed %s at %s", proposal.family, proposal.checkpoint)
        return {"proposal": proposal.model_dump(), "model": response.model,
                "usage": response.usage, "prompt_hash": investigator_prompt_hash()}
