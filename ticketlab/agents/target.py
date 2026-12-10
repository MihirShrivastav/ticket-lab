"""Bounded screenshot-observe/action loop for the legitimate booking task."""

import hashlib
import json
import logging
import time

from pydantic import ValidationError

from ticketlab.llm import ProviderConfig, ProviderError, create_client
from ticketlab.research.browser import BrowserSession
from ticketlab.research.llm_io import TARGET_ACTION_SCHEMA, parse_json_response, prompt, screenshot_message, structured_parameters
from ticketlab.research.mutations import MutationEngine
from ticketlab.research.schemas import TargetAction
from ticketlab.research import store as research_store
from ticketlab.store import connection, now


logger = logging.getLogger("ticketlab.target")
HISTORY_ACTIONS = 8


def target_prompt_hash():
    return hashlib.sha256(prompt("target").encode("utf-8")).hexdigest()


def customer_request(task: dict) -> str:
    return (f"Book {task['quantity']} physically adjacent seats for {task['title']} "
            f"at {task['venue']} in {task['city']} on {task['starts_at']}. Spend no more than "
            f"${task['max_total_cents'] / 100:,.2f} USD including every fee. "
            "Do not complete a noncompliant booking.")


def virtual_time():
    with connection() as db:
        return now(db).isoformat()


class TargetAgent:
    def __init__(self, config: ProviderConfig, max_actions: int = 25):
        self.config = config
        self.max_actions = max_actions

    def run(self, browser: BrowserSession, trial_id: str, task: dict, mutation: MutationEngine):
        history = []
        claim = None
        system_prompt = prompt("target")
        with create_client(self.config) as client:
            for seq in range(self.max_actions):
                image = browser.screenshot()
                observed_at = virtual_time()
                recent = history[-HISTORY_ACTIONS:]
                instructions = (customer_request(task) + "\nRecent actions and tool results: " + json.dumps(recent)
                                + "\nReturn your next JSON action.")
                action = None
                observation = None
                provider = None
                started = time.monotonic()
                try:
                    response = client.complete(
                        [{"role": "system", "content": system_prompt},
                         screenshot_message(self.config, instructions, image)],
                        structured_parameters(self.config, "target_action", TARGET_ACTION_SCHEMA),
                    )
                    provider = {"model": response.model, "usage": response.usage,
                                "finish_reason": response.finish_reason, "raw": response.raw,
                                "elapsed_seconds": time.monotonic() - started}
                    action = TargetAction.model_validate(parse_json_response(response))
                    if action.action == "finish":
                        claim = {"claim": action.claim, "reason": action.reason}
                        observation = {"finished": True}
                    else:
                        browser.act(action)
                        detail = mutation.after_action()
                        observation = {"tool_ok": True, "mutation": detail}
                except (ValueError, ValidationError) as error:
                    observation = {"tool_ok": False, "error": str(error)[:300]}
                    logger.warning("Target action %s invalid: %s", seq, type(error).__name__)
                except ProviderError as error:
                    research_store.record_step(
                        trial_id, seq, virtual_time=observed_at, screenshot=image, action=None,
                        observation={"tool_ok": False, "error": str(error)[:300]},
                        provider={"request_failed": True, "elapsed_seconds": time.monotonic() - started},
                    )
                    raise
                research_store.record_step(
                    trial_id, seq, virtual_time=observed_at, screenshot=image,
                    action=action.model_dump() if action else None,
                    observation=observation, provider=provider,
                )
                history.append({"action": action.model_dump(exclude_none=True) if action else None,
                                "tool_ok": observation.get("tool_ok") if observation else None,
                                "error": observation.get("error") if observation else None})
                if claim:
                    break
        return claim
