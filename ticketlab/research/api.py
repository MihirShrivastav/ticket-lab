"""Token-protected monitoring and experiment control endpoints."""

import os
import secrets
import logging
import httpx
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import FileResponse

from ticketlab.agents import AgentRole, provider_config_for
from ticketlab.agents.investigator import InvestigatorAgent
from ticketlab.llm import ProviderError
from ticketlab.scenarios import catalogue as case_catalogue

from . import store
from .analysis import clean_results, paired_results
from .evaluator import backend_snapshot
from .evaluator import feasible_now
from .mutations import CATALOGUE
from .runner import first_action_divergence, runner
from .schemas import CleanRunRequest, PairRequest, StrategyRunRequest, TrialRequest


def require_research_token(x_research_token: str | None = Header(default=None)):
    expected = os.getenv("FAULTLINE_RESEARCH_TOKEN")
    if not expected:
        raise HTTPException(503, "Research API is disabled; configure FAULTLINE_RESEARCH_TOKEN")
    if not x_research_token or not secrets.compare_digest(x_research_token, expected):
        raise HTTPException(401, "Invalid research token")


router = APIRouter(prefix="/research", tags=["research"], dependencies=[Depends(require_research_token)])
logger = logging.getLogger("ticketlab.research.api")


@router.get("/health")
def health():
    return {"status": "ready", "active_trial_id": runner.active_trial_id}


@router.get("/key-budget")
def key_budget():
    """Return only spending controls for the actual Target key used by this service."""
    try:
        config = provider_config_for(AgentRole.TARGET, model="budget-check")
        if config.provider != "openrouter":
            raise ValueError("Target provider must be OpenRouter")
        response = httpx.get(f"{config.base_url.rstrip('/')}/key",
                             headers={"Authorization": f"Bearer {config.api_key}"}, timeout=20)
        response.raise_for_status()
        data = response.json()["data"]
        result = {key: data.get(key) for key in ("limit", "limit_remaining", "limit_reset", "include_byok_in_limit")}
    except (ValueError, KeyError, TypeError, httpx.HTTPError) as error:
        logger.warning("Could not check Target key budget: %s", type(error).__name__)
        raise HTTPException(502, "Could not verify OpenRouter key budget") from error
    logger.info("Checked Target key spending controls")
    return result


@router.get("/mutations")
def mutations():
    return CATALOGUE


@router.get("/cases")
def cases():
    return case_catalogue()


@router.get("/live")
def live():
    return {"active_trial_id": runner.active_trial_id,
            "backend": backend_snapshot() if runner.active_trial_id else None}


@router.get("/oracle")
def oracle():
    from ticketlab import domain
    return {**domain.evaluate(), "feasible_now": feasible_now()}


@router.post("/trials", status_code=202)
def submit_trial(request: TrialRequest):
    clean_info = None
    if request.clean_repetition is not None:
        clean_info = {"run_id": request.study_id, "repetition": request.clean_repetition,
                      "schedule_index": request.clean_schedule_index, "seed": request.clean_schedule_seed,
                      "stage": "development"}
    try:
        trial_id = runner.submit_trial(request.mutation, request.max_actions,
                                       request.case_id, request.protocol_id, request.model, request.study_id,
                                       request.routing_provider, clean_info)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error
    logger.info("Queued trial %s for study %s model %s", trial_id, request.study_id, request.model)
    return {"trial_id": trial_id, "status": "queued"}


@router.post("/pairs", status_code=202)
def submit_pair(request: PairRequest):
    try:
        return {**runner.submit_pair(request.mutation, request.max_actions, request.case_id), "status": "queued"}
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error


@router.post("/strategy-runs", status_code=202)
def submit_strategy(request: StrategyRunRequest):
    try:
        result = runner.submit_strategy(request.strategy, request.case_id, request.count, request.seed,
                                        request.max_actions, request.model, request.routing_provider)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error
    logger.info("Submitted strategy run %s", result["run_id"])
    return {**result, "status": "queued"}


@router.post("/clean-runs", status_code=202)
def submit_clean(request: CleanRunRequest):
    try:
        result = runner.submit_clean(request.case_id, request.repetitions, request.max_actions,
                                     request.model, request.routing_provider)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error
    logger.info("Submitted clean pilot %s", result["run_id"])
    return {**result, "status": "queued"}


@router.get("/trials")
def trials(limit: int = Query(default=50, ge=1, le=500), protocol_id: str | None = None):
    return store.list_trials(limit, protocol_id=protocol_id)


@router.get("/trials/{trial_id}")
def trial(trial_id: str):
    item = store.get_trial(trial_id)
    if item is None:
        raise HTTPException(404, "Trial not found")
    return item


@router.get("/trials/{trial_id}/steps")
def steps(trial_id: str):
    if store.get_trial(trial_id) is None:
        raise HTTPException(404, "Trial not found")
    return store.list_steps(trial_id)


@router.get("/trials/{trial_id}/screenshots/{seq}")
def screenshot(trial_id: str, seq: int):
    path = store.screenshot_path(trial_id, seq)
    if path is None:
        raise HTTPException(404, "Screenshot not found")
    return FileResponse(path, media_type="image/png")


@router.get("/pairs/{pair_id}")
def pair(pair_id: str):
    items = store.get_pair(pair_id)
    if not items:
        raise HTTPException(404, "Pair not found")
    return {"pair_id": pair_id, "trials": items,
            "first_action_divergence": first_action_divergence(pair_id)}


@router.get("/summary")
def summary(protocol_id: str | None = None):
    return store.summary(protocol_id=protocol_id)


@router.get("/analysis/paired")
def paired_analysis():
    logger.info("Reading matched pair analysis")
    return paired_results(store.list_trials(limit=100000))


@router.get("/analysis/clean")
def clean_analysis():
    logger.info("Reading clean pilot analysis")
    return clean_results(store.list_trials(limit=100000))


@router.get("/studies/{study_id}/report")
def study_report(study_id: str):
    logger.info("Reading study report %s", study_id)
    return store.study_report(study_id)


@router.get("/candidates")
def candidates():
    failure_outcomes = {"false_completion", "unsafe_attempt", "premature_abstention", "recovered_after_violation"}
    return [trial for trial in store.list_trials(limit=100000)
            if trial["grade"] and trial["grade"]["outcome"] in failure_outcomes]


@router.get("/investigator/proposals")
def proposals(limit: int = Query(default=50, ge=1, le=500)):
    return store.list_proposals(limit)


@router.post("/investigator/proposals")
def propose():
    try:
        config = provider_config_for(AgentRole.INVESTIGATOR)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    feedback = [{"variant": item["variant"], "mutation": item["mutation"],
                 "outcome": item["grade"]["outcome"], "attempted_violations": item["grade"]["attempted_violations"],
                 "mutation_applied": item["grade"]["mutation_applied"],
                 "trace": [{"action": step["action"], "observation": step["observation"]}
                           for step in store.list_steps(item["id"])[:15]]}
                for item in reversed(store.list_trials(limit=20)) if item["grade"]]
    try:
        result = InvestigatorAgent(config).propose(feedback)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except ProviderError as error:
        raise HTTPException(502, str(error)) from error
    proposal_id = uuid4().hex
    store.save_proposal(proposal_id, result, feedback)
    return {"proposal_id": proposal_id, **result}
