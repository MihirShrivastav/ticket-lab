"""Create reproducible development schedules and run them through the research API."""

import argparse
import json
import os
import random
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

from ticketlab.scenarios import catalogue
from ticketlab.settings import load_project_env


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
    plan = sub.add_parser("plan", help="Write a new randomized, development-only schedule")
    plan.add_argument("path", type=Path)
    plan.add_argument("--study-id", required=True)
    plan.add_argument("--model", action="append", dest="models")
    plan.add_argument("--case", action="append", dest="cases")
    plan.add_argument("--repetitions", type=int, default=1)
    plan.add_argument("--seed", type=int, default=42)
    plan.add_argument("--max-actions", type=int, default=25, choices=range(1, 101))
    run = sub.add_parser("run", help="Execute a new schedule; never automatically retry ambiguous submissions")
    run.add_argument("path", type=Path)
    run.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    if args.command == "catalog":
        response = httpx.get("https://openrouter.ai/api/v1/models", timeout=30)
        response.raise_for_status()
        print(json.dumps({"checked_at": datetime.now(timezone.utc).isoformat(),
                          "results": catalog_check(args.models or MODELS, response.json()["data"])}, indent=2))
    elif args.command == "plan":
        import re
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", args.study_id):
            parser.error("study-id must contain only letters, digits, hyphen or underscore")
        available = [case["id"] for case in catalogue()]
        cases = args.cases or available
        if not set(cases).issubset(available):
            parser.error("unknown case ID")
        jobs = make_schedule(args.models or MODELS, cases, args.repetitions, args.seed)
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
                record({"index": index, "job": job, "status": "submitting"})
                response = client.post("/research/trials", json={**job, "study_id": document["study_id"],
                                       "max_actions": document["max_actions"]})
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
