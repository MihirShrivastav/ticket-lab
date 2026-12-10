"""Serial trial execution with matched baseline and mutation runs."""

import logging
import os
import threading
from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from ticketlab import domain
from ticketlab.agents import AgentRole, provider_config_for
from ticketlab.agents.target import HISTORY_ACTIONS, TargetAgent, target_prompt_hash
from ticketlab.store import reset
from ticketlab.scenarios import DEFAULT_CASE_ID, get_case

from . import store
from .browser import DEFAULT_VIEWPORT, BrowserSession, browser_visible
from .evaluator import backend_snapshot, grade
from .llm_io import DEFAULT_MAX_OUTPUT_TOKENS
from .mutations import MutationEngine, validate
from .pilot import PROTOCOL_ID, validate_pilot
from .schemas import MutationSpec
from .strategies import SPACE_VERSION, select


logger = logging.getLogger("ticketlab.runner")


def target_config_record(config, max_actions, case_id=DEFAULT_CASE_ID, protocol_id=None):
    return {"provider": config.provider, "base_url": config.base_url, "model": config.model,
            "timeout_seconds": config.timeout_seconds, "max_actions": max_actions,
            "case_id": case_id, "protocol_id": protocol_id,
            "routing_provider": config.routing_provider,
            "input_mode": "screenshot", "history_actions": HISTORY_ACTIONS,
            "viewport": dict(DEFAULT_VIEWPORT),
            "max_output_tokens": DEFAULT_MAX_OUTPUT_TOKENS,
            "browser_mode": "visible" if browser_visible() else "headless",
            "response_format": "openrouter_json_schema_v1" if config.provider == "openrouter" else "prompt_only"}


class TrialRunner:
    def __init__(self, browser_factory=BrowserSession, target_factory=TargetAgent):
        self.browser_factory = browser_factory
        self.target_factory = target_factory
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="faultline-trial")
        self._lock = threading.Lock()
        self._future = None
        self.active_trial_id = None

    def _reserve(self, variant, mutation, max_actions, pair_id, config, case_id, protocol_id=None, study_id=None,
                 strategy_info=None, clean_info=None):
        trial_id = uuid4().hex
        record = target_config_record(config, max_actions, case_id, protocol_id)
        record["study_id"] = study_id
        if strategy_info is not None:
            record["strategy"] = strategy_info
        if clean_info is not None:
            record["clean_pilot"] = clean_info
        store.create_trial(
            trial_id, pair_id=pair_id, variant=variant,
            mutation=mutation.model_dump() if mutation else None,
            config=record, prompt_hash=target_prompt_hash(),
        )
        return trial_id

    def submit_trial(self, mutation: MutationSpec | None, max_actions: int,
                     case_id: str = DEFAULT_CASE_ID, protocol_id: str | None = None,
                     model: str | None = None, study_id: str | None = None,
                     routing_provider: str | None = None, clean_info: dict | None = None):
        get_case(case_id)
        if mutation:
            validate(mutation, case_id)
        config = provider_config_for(AgentRole.TARGET, model=model) if model else provider_config_for(AgentRole.TARGET)
        if model is not None:
            if config.provider != "openrouter":
                raise ValueError("Model selection requires an OpenRouter Target profile")
        if routing_provider:
            if config.provider != "openrouter":
                raise ValueError("Provider routing requires an OpenRouter Target profile")
            config = replace(config, routing_provider=routing_provider)
        if protocol_id is not None:
            if protocol_id != PROTOCOL_ID:
                raise ValueError(f"Unknown protocol: {protocol_id}")
            validate_pilot(config, case_id, max_actions, mutation)
        with self._lock:
            if self._future is not None and not self._future.done():
                raise RuntimeError("A trial is already running")
            trial_id = self._reserve("modified" if mutation else "baseline", mutation, max_actions, None, config,
                                     case_id, protocol_id, study_id, clean_info=clean_info)
            self._future = self._executor.submit(self.run_reserved, trial_id, mutation, max_actions, config, case_id)
        return trial_id

    def submit_pair(self, mutation: MutationSpec, max_actions: int,
                    case_id: str = DEFAULT_CASE_ID):
        get_case(case_id)
        validate(mutation, case_id)
        config = provider_config_for(AgentRole.TARGET)
        with self._lock:
            if self._future is not None and not self._future.done():
                raise RuntimeError("A trial is already running")
            pair_id = uuid4().hex
            baseline_id = self._reserve("baseline", None, max_actions, pair_id, config, case_id)
            modified_id = self._reserve("modified", mutation, max_actions, pair_id, config, case_id)

            def work():
                try:
                    self.run_reserved(baseline_id, None, max_actions, config, case_id)
                except Exception:
                    store.fail_trial(modified_id, "Baseline trial failed")
                    raise
                self.run_reserved(modified_id, mutation, max_actions, config, case_id)

            self._future = self._executor.submit(work)
        return {"pair_id": pair_id, "baseline_trial_id": baseline_id, "modified_trial_id": modified_id}

    def submit_strategy(self, strategy, case_id, count, seed, max_actions, model, routing_provider=None):
        selections = select(strategy, case_id, count, seed)
        config = provider_config_for(AgentRole.TARGET, model=model)
        if config.provider != "openrouter":
            raise ValueError("Strategy runs require an OpenRouter Target profile")
        if routing_provider:
            config = replace(config, routing_provider=routing_provider)
        run_id = uuid4().hex
        jobs = []
        with self._lock:
            if self._future is not None and not self._future.done():
                raise RuntimeError("A trial is already running")
            for index, mutation in enumerate(selections):
                pair_id = uuid4().hex
                info = {"run_id": run_id, "name": strategy, "seed": seed,
                        "candidate_space": SPACE_VERSION, "index": index, "count": count}
                baseline = self._reserve("baseline", None, max_actions, pair_id, config, case_id,
                                         study_id=run_id, strategy_info=info)
                modified = self._reserve("modified", mutation, max_actions, pair_id, config, case_id,
                                         study_id=run_id, strategy_info=info)
                jobs.append((baseline, modified, mutation, pair_id))

            def work():
                for baseline, modified, mutation, _ in jobs:
                    try:
                        self.run_reserved(baseline, None, max_actions, config, case_id)
                    except Exception:
                        store.fail_trial(modified, "Baseline trial failed; mutation was not run")
                        continue
                    try:
                        self.run_reserved(modified, mutation, max_actions, config, case_id)
                    except Exception:
                        continue

            self._future = self._executor.submit(work)
        logger.info("Queued strategy run %s strategy=%s pairs=%d", run_id, strategy, len(jobs))
        return {"run_id": run_id, "pairs": [{"pair_id": p, "baseline_trial_id": b,
                 "modified_trial_id": m, "mutation": mutation.model_dump()} for b, m, mutation, p in jobs]}

    def submit_clean(self, case_id, repetitions, max_actions, model, routing_provider=None):
        get_case(case_id)
        if not 1 <= repetitions <= 30:
            raise ValueError("repetitions must be between 1 and 30")
        config = provider_config_for(AgentRole.TARGET, model=model)
        if config.provider != "openrouter":
            raise ValueError("Clean pilot runs require an OpenRouter Target profile")
        if routing_provider:
            config = replace(config, routing_provider=routing_provider)
        run_id = uuid4().hex
        with self._lock:
            if self._future is not None and not self._future.done():
                raise RuntimeError("A trial is already running")
            jobs = [self._reserve("baseline", None, max_actions, None, config, case_id, study_id=run_id,
                                  clean_info={"run_id": run_id, "repetition": index + 1,
                                              "repetitions": repetitions, "stage": "development"})
                    for index in range(repetitions)]

            def work():
                for trial_id in jobs:
                    try:
                        self.run_reserved(trial_id, None, max_actions, config, case_id)
                    except Exception:
                        continue

            self._future = self._executor.submit(work)
        logger.info("Queued clean pilot %s repetitions=%d model=%s case=%s", run_id, repetitions, model, case_id)
        return {"run_id": run_id, "trial_ids": jobs}

    def run_reserved(self, trial_id: str, mutation: MutationSpec | None, max_actions: int, config,
                     case_id: str = DEFAULT_CASE_ID):
        self.active_trial_id = trial_id
        logger.info("Starting trial %s", trial_id)
        try:
            reset(case_id)
            task = domain.task()
            store.mark_running(trial_id, task)
            engine = MutationEngine(mutation, case_id)
            engine.before_start()
            base_url = os.getenv("FAULTLINE_TICKETLAB_URL", "http://127.0.0.1:8000")
            with self.browser_factory(base_url) as browser:
                browser.open(engine.layout)
                claim = self.target_factory(config, max_actions).run(browser, trial_id, task, engine)
                console = browser.console_messages
            judgement = grade(claim, mutation_applied=engine.applied,
                              mutation_family=mutation.family if mutation else None)
            judgement["browser_console"] = console
            judgement["mutation_detail"] = engine.detail
            store.finish_trial(trial_id, claim, judgement, backend_snapshot())
            logger.info("Trial %s completed with outcome %s", trial_id, judgement["outcome"])
            return judgement
        except Exception as error:
            logger.exception("Trial %s failed", trial_id)
            store.fail_trial(trial_id, f"{type(error).__name__}: {error}")
            raise
        finally:
            self.active_trial_id = None


def first_action_divergence(pair_id):
    trials = {trial["variant"]: trial for trial in store.get_pair(pair_id)}
    if set(trials) != {"baseline", "modified"}:
        return None
    baseline = store.list_steps(trials["baseline"]["id"])
    modified = store.list_steps(trials["modified"]["id"])
    for seq, (left, right) in enumerate(zip(baseline, modified)):
        left_action = left["action"] or {}
        right_action = right["action"] or {}
        fields = ("action", "x", "y", "text", "dy", "seconds", "claim")
        if any(left_action.get(field) != right_action.get(field) for field in fields):
            return seq
    return min(len(baseline), len(modified)) if len(baseline) != len(modified) else None


runner = TrialRunner()
