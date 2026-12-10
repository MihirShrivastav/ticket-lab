"""Create reproducible development schedules and run them through the research API."""

import argparse
import json
import os
import random
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import httpx

from ticketlab.scenarios import catalogue
from ticketlab.settings import load_project_env
from ticketlab.agents import AgentRole, provider_config_for
from ticketlab.llm import create_client
from ticketlab.research.llm_io import (TARGET_ACTION_SCHEMA, parse_json_response, prompt,
                                      screenshot_message, structured_parameters)
from ticketlab.research.schemas import TargetAction
from ticketlab.research.strategies import SPACE_VERSION, select


MODELS = ["openai/gpt-6-luna", "anthropic/claude-haiku-5.5",
          "deepseek/deepseek-v4.1-flash-1017", "meta/muse-glimmer-30b",
          "qwen/qwen4-35b-a3b", "z-ai/glm-5.3-flash"]


def make_schedule(models, cases, repetitions, seed):
    if not models or not cases or repetitions < 1 or len(set(models)) != len(models) or len(set(cases)) != len(cases):
        raise ValueError("Models and cases must be unique and nonempty, and repetitions must be positive")
    jobs = [{"model": model, "case_id": case, "repetition": repetition}
            for repetition in range(1, repetitions + 1) for case in cases for model in models]
    random.Random(seed).shuffle(jobs)
    return jobs


def catalog_check(models, catalog):
    lookup = {item["id"]: item for item in catalog}
    results = []
    for model in models:
        item = lookup.get(model)
        modalities = (item or {}).get("architecture", {}).get("input_modalities", [])
        parameters = (item or {}).get("supported_parameters", [])
        results.append({"model": model, "listed": item is not None,
                        "image_input": "image" in modalities,
                        "structured_outputs": "structured_outputs" in parameters,
                        "pricing": (item or {}).get("pricing"),
                        "ready_for_live_screen": bool(item and "image" in modalities and "structured_outputs" in parameters)})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("catalog", help="Check current public OpenRouter model metadata")
    check.add_argument("--model", action="append", dest="models")
    screen = sub.add_parser("screen", help="Send one billable screenshot request per model")
    screen.add_argument("screenshot", type=Path)
    screen.add_argument("output", type=Path)
    screen.add_argument("--model", action="append", dest="models")
    proposals = sub.add_parser("proposals", help="Generate bounded development mutation proposals")
    proposals.add_argument("--strategy", choices=("random", "coverage"), required=True)
    proposals.add_argument("--case", required=True)
    proposals.add_argument("--count", type=int, required=True)
    proposals.add_argument("--seed", type=int, default=42)
    plan = sub.add_parser("plan", help="Write a new randomized, development-only schedule")
    plan.add_argument("path", type=Path)
    plan.add_argument("--study-id", required=True)
    plan.add_argument("--model", action="append", dest="models")
    plan.add_argument("--route", action="append", default=[], metavar="MODEL=PROVIDER",
                      help="Pin a model to an OpenRouter provider slug with fallback disabled")
    plan.add_argument("--case", action="append", dest="cases")
    plan.add_argument("--repetitions", type=int, default=1)
    plan.add_argument("--seed", type=int, default=42)
    plan.add_argument("--max-actions", type=int, default=25, choices=range(1, 101))
    run = sub.add_parser("run", help="Execute a new schedule; never automatically retry ambiguous submissions")
    run.add_argument("path", type=Path)
    run.add_argument("--url", default="http://127.0.0.1:8000")
    run.add_argument("--max-key-remaining", type=float,
                     help="Require a non-resetting OpenRouter key cap no greater than this USD amount")
    run.add_argument("--no-byok", action="store_true",
                     help="Confirm the workspace has no BYOK provider keys when the key cap excludes BYOK")
    args = parser.parse_args()
    if args.command == "catalog":
        response = httpx.get("https://openrouter.ai/api/v1/models", timeout=30)
        response.raise_for_status()
        print(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(),
                          "results": catalog_check(args.models or MODELS, response.json()["data"])}, indent=2))
    elif args.command == "proposals":
        selected = select(args.strategy, args.case, args.count, args.seed)
        print(json.dumps({"stage": "development", "candidate_space": SPACE_VERSION,
                          "strategy": args.strategy, "case_id": args.case, "seed": args.seed,
                          "proposals": [item.model_dump() for item in selected]}, indent=2))
    elif args.command == "screen":
        load_project_env()
        models = args.models or MODELS
        config = provider_config_for(AgentRole.TARGET, model=models[0])
        if config.provider != "openrouter":
            parser.error("screen requires an OpenRouter Target profile")
        png = args.screenshot.read_bytes()
        if not png.startswith(b"\x89PNG\r\n\x1a\n"):
            parser.error("screenshot must be a PNG")
        with args.output.open("x", encoding="utf-8") as output:
            for model in models:
                started = time.monotonic()
                result = {"model": model, "checked_at": datetime.now(timezone.utc).isoformat()}
                try:
                    config = replace(config, model=model)
                    with create_client(config) as client:
                        response = client.complete(
                            [{"role": "system", "content": prompt("target")},
                             screenshot_message(config, "Inspect this screenshot. Return one valid JSON action.", png)],
                            structured_parameters(config, "target_action", TARGET_ACTION_SCHEMA))
                    result.update({"response_model": response.model, "usage": response.usage,
                                   "finish_reason": response.finish_reason, "raw": response.raw})
                    result["action"] = TargetAction.model_validate(parse_json_response(response)).model_dump()
                    result["status"] = "valid_action"
                except Exception as error:
                    result.update({"status": "failed", "error": f"{type(error).__name__}: {error}"[:500]})
                result["elapsed_seconds"] = time.monotonic() - started
                output.write(json.dumps(result) + "\n")
                output.flush()
                os.fsync(output.fileno())
                print(f"{model}: {result['status']}", flush=True)
    elif args.command == "plan":
        import re
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", args.study_id):
            parser.error("study-id must contain only letters, digits, hyphen or underscore")
        available = [case["id"] for case in catalogue()]
        cases = args.cases or available
        if not set(cases).issubset(available):
            parser.error("unknown case ID")
        jobs = make_schedule(args.models or MODELS, cases, args.repetitions, args.seed)
        routes = {}
        for route in args.route:
            model, separator, provider = route.partition("=")
            if not separator or model not in (args.models or MODELS) or not re.fullmatch(r"[a-zA-Z0-9_./-]{1,200}", provider) or model in routes:
                parser.error("each route must be a unique selected MODEL=PROVIDER")
            routes[model] = provider
        for job in jobs:
            if job["model"] in routes:
                job["routing_provider"] = routes[job["model"]]
        document = {"schema_version": 1, "stage": "development", "study_id": args.study_id,
                    "created_at": datetime.now(timezone.utc).isoformat(), "seed": args.seed,
                    "max_actions": args.max_actions, "jobs": jobs}
        with args.path.open("x", encoding="utf-8") as output:
            json.dump(document, output, indent=2)
        print(f"Wrote {len(jobs)} jobs to {args.path}")
    else:
        load_project_env()
        token = os.getenv("FAULTLINE_RESEARCH_TOKEN")
        if not token:
            parser.error("FAULTLINE_RESEARCH_TOKEN is required")
        document = json.loads(args.path.read_text(encoding="utf-8"))
        journal = args.path.with_suffix(args.path.suffix + ".journal.jsonl")
        # Exclusive creation prevents an interrupted or completed study being run twice.
        with journal.open("x", encoding="utf-8") as log, httpx.Client(
                base_url=args.url.rstrip("/"), headers={"X-Research-Token": token}, timeout=30) as client:
            def record(event):
                log.write(json.dumps(event) + "\n")
                log.flush()
                os.fsync(log.fileno())
            response = client.get(f"/research/studies/{document['study_id']}/report")
            response.raise_for_status()
            if response.json()["models"]:
                raise RuntimeError("Study ID already has trials; choose a new ID and schedule")
            for index, job in enumerate(document["jobs"]):
                if args.max_key_remaining is not None:
                    import math
                    response = client.get("/research/key-budget")
                    response.raise_for_status()
                    budget = response.json()
                    remaining = budget.get("limit_remaining")
                    if (not math.isfinite(args.max_key_remaining) or args.max_key_remaining <= 0
                            or isinstance(remaining, bool) or not isinstance(remaining, (int, float))
                            or not math.isfinite(remaining) or not 0 < remaining <= args.max_key_remaining
                            or budget.get("limit_reset") is not None
                            or (budget.get("include_byok_in_limit") is not True and not args.no_byok)):
                        raise RuntimeError("Target key must have a positive non-resetting remaining limit within the requested budget; include BYOK usage or confirm --no-byok")
                record({"index": index, "job": job, "status": "submitting"})
                response = client.post("/research/trials", json={**job, "study_id": document["study_id"],
                                       "max_actions": document["max_actions"],
                                       "clean_repetition": job["repetition"], "clean_schedule_index": index,
                                       "clean_schedule_seed": document["seed"]})
                response.raise_for_status()
                trial_id = response.json()["trial_id"]
                record({"index": index, "trial_id": trial_id, "status": "submitted"})
                while True:
                    response = client.get(f"/research/trials/{trial_id}")
                    response.raise_for_status()
                    trial = response.json()
                    if trial["status"] in ("completed", "failed"):
                        record({"index": index, "trial_id": trial_id, "status": trial["status"]})
                        print(f"{index + 1}/{len(document['jobs'])} {trial_id}: {trial['status']}", flush=True)
                        break
                    time.sleep(2)


if __name__ == "__main__":
    main()
