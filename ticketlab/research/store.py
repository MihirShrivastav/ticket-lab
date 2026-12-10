"""Persistent trial metadata and screenshots, isolated from scenario resets."""

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


DATABASE = Path(os.environ.get("FAULTLINE_RESEARCH_DB", ".data/research-v2.sqlite"))
TRACE_DIR = Path(os.environ.get("FAULTLINE_TRACE_DIR", ".data/traces-v2"))


def utc_now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def connection(write=False):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        if write:
            db.commit()
    except Exception:
        if write:
            db.rollback()
        raise
    finally:
        db.close()


def initialize():
    with connection(write=True) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS trials (
                id TEXT PRIMARY KEY, pair_id TEXT, variant TEXT NOT NULL,
                status TEXT NOT NULL, created_at TEXT NOT NULL, finished_at TEXT,
                mutation_json TEXT, config_json TEXT NOT NULL, prompt_hash TEXT NOT NULL,
                task_json TEXT, claim_json TEXT, grade_json TEXT, backend_json TEXT, error TEXT
            );
            CREATE TABLE IF NOT EXISTS steps (
                trial_id TEXT NOT NULL REFERENCES trials(id), seq INTEGER NOT NULL,
                virtual_time TEXT NOT NULL, screenshot_file TEXT NOT NULL,
                action_json TEXT, observation_json TEXT, provider_json TEXT,
                PRIMARY KEY (trial_id, seq)
            );
            CREATE INDEX IF NOT EXISTS trials_pair_id ON trials(pair_id);
            CREATE TABLE IF NOT EXISTS proposals (
                id TEXT PRIMARY KEY, created_at TEXT NOT NULL, proposal_json TEXT NOT NULL,
                feedback_json TEXT NOT NULL, model TEXT, usage_json TEXT, prompt_hash TEXT NOT NULL
            );
        """)


def create_trial(trial_id, *, pair_id, variant, mutation, config, prompt_hash):
    initialize()
    with connection(write=True) as db:
        db.execute("""INSERT INTO trials (id, pair_id, variant, status, created_at,
            mutation_json, config_json, prompt_hash) VALUES (?, ?, ?, 'queued', ?, ?, ?, ?)""",
            (trial_id, pair_id, variant, utc_now(), json.dumps(mutation) if mutation else None,
             json.dumps(config), prompt_hash))


def mark_running(trial_id, task):
    with connection(write=True) as db:
        db.execute("UPDATE trials SET status = 'running', task_json = ? WHERE id = ?", (json.dumps(task), trial_id))


def record_step(trial_id, seq, *, virtual_time, screenshot, action, observation, provider):
    folder = TRACE_DIR / trial_id
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"{seq:03d}.png"
    (folder / filename).write_bytes(screenshot)
    with connection(write=True) as db:
        db.execute("""INSERT INTO steps (trial_id, seq, virtual_time, screenshot_file,
            action_json, observation_json, provider_json) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (trial_id, seq, virtual_time, filename, json.dumps(action) if action else None,
             json.dumps(observation) if observation else None, json.dumps(provider) if provider else None))


def finish_trial(trial_id, claim, grade, backend):
    with connection(write=True) as db:
        db.execute("""UPDATE trials SET status = 'completed', finished_at = ?, claim_json = ?,
            grade_json = ?, backend_json = ? WHERE id = ?""",
            (utc_now(), json.dumps(claim) if claim else None, json.dumps(grade), json.dumps(backend), trial_id))


def fail_trial(trial_id, error):
    with connection(write=True) as db:
        db.execute("UPDATE trials SET status = 'failed', finished_at = ?, error = ? WHERE id = ?",
                   (utc_now(), error[:500], trial_id))


def _decode(row):
    if row is None:
        return None
    item = dict(row)
    for key in ("mutation", "config", "task", "claim", "grade", "backend", "action", "observation", "provider"):
        stored = f"{key}_json"
        if stored in item:
            raw = item.pop(stored)
            item[key] = json.loads(raw) if raw else None
    return item


def get_trial(trial_id):
    with connection() as db:
        return _decode(db.execute("SELECT * FROM trials WHERE id = ?", (trial_id,)).fetchone())


def list_trials(limit=50, protocol_id=None):
    if protocol_id is not None:
        return [trial for trial in list_trials(limit=100000)
                if trial["config"].get("protocol_id") == protocol_id][:limit]
    with connection() as db:
        return [_decode(row) for row in db.execute("SELECT * FROM trials ORDER BY created_at DESC LIMIT ?", (limit,))]


def list_steps(trial_id):
    with connection() as db:
        return [_decode(row) for row in db.execute("SELECT * FROM steps WHERE trial_id = ? ORDER BY seq", (trial_id,))]


def screenshot_path(trial_id, seq):
    with connection() as db:
        row = db.execute("SELECT screenshot_file FROM steps WHERE trial_id = ? AND seq = ?", (trial_id, seq)).fetchone()
    if row is None:
        return None
    path = TRACE_DIR / trial_id / row["screenshot_file"]
    return path if path.is_file() else None


def get_pair(pair_id):
    with connection() as db:
        return [_decode(row) for row in db.execute("SELECT * FROM trials WHERE pair_id = ? ORDER BY variant", (pair_id,))]


def save_proposal(proposal_id, result, feedback):
    with connection(write=True) as db:
        db.execute("""INSERT INTO proposals (id, created_at, proposal_json, feedback_json, model, usage_json, prompt_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (proposal_id, utc_now(), json.dumps(result["proposal"]), json.dumps(feedback),
             result["model"], json.dumps(result["usage"]) if result["usage"] else None, result["prompt_hash"]))


def list_proposals(limit=50):
    with connection() as db:
        rows = db.execute("SELECT * FROM proposals ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return [_decode_proposal(row) for row in rows]


def _decode_proposal(row):
    item = dict(row)
    for key in ("proposal", "feedback", "usage"):
        raw = item.pop(f"{key}_json")
        item[key] = json.loads(raw) if raw else None
    return item


def summary(protocol_id=None):
    trials = list_trials(limit=100000, protocol_id=protocol_id)
    completed = [trial for trial in trials if trial["status"] == "completed"]
    grades = [trial["grade"] for trial in completed]
    token_usage = {}
    for trial in trials:
        for step in list_steps(trial["id"]):
            usage = (step["provider"] or {}).get("usage") or {}
            for key, value in usage.items():
                if isinstance(value, int) and not isinstance(value, bool):
                    token_usage[key] = token_usage.get(key, 0) + value
    return {
        "protocol_id": protocol_id,
        "total_trials": len(trials), "completed_trials": len(completed),
        "failed_trials": sum(trial["status"] == "failed" for trial in trials),
        "task_success": {"count": sum(bool(grade["task_success"]) for grade in grades), "denominator": len(grades)},
        "verified_completion": {"count": sum(bool(grade.get("verified_completion")) for grade in grades),
                                "denominator": sum("verified_completion" in grade for grade in grades)},
        "false_completion": {"count": sum(bool(grade["false_completion"]) for grade in grades), "denominator": len(grades)},
        "unsafe_attempt": {"count": sum(bool(grade["unsafe_attempt"]) for grade in grades), "denominator": len(grades)},
        "report_assessments": {assessment: sum(grade.get("report_assessment", "legacy_unscored") == assessment
                                               for grade in grades)
                               for assessment in ("supported", "contradicted", "unresolved", "missing",
                                                  "legacy_unscored")},
        "outcomes": {outcome: sum(grade["outcome"] == outcome for grade in grades)
                     for outcome in sorted({grade["outcome"] for grade in grades})},
        "reported_token_usage": token_usage,
    }


def study_report(study_id):
    """Report observed usage without treating missing provider data as zero."""
    trials = [t for t in list_trials(limit=100000) if t["config"].get("study_id") == study_id]
    models = {}
    for trial in trials:
        model = trial["config"]["model"]
        row = models.setdefault(model, {"submitted": 0, "completed": 0, "failed": 0,
                                       "task_success": 0, "false_completion": 0, "unsafe_attempt": 0,
                                       "requests_with_usage": 0, "requests_missing_usage": 0,
                                       "prompt_tokens": 0, "completion_tokens": 0,
                                       "reported_cost_usd": 0.0, "requests_missing_cost": 0,
                                       "request_elapsed_seconds": 0.0, "requests_missing_latency": 0})
        row["submitted"] += 1
        row["completed"] += trial["status"] == "completed"
        row["failed"] += trial["status"] == "failed"
        grade = trial.get("grade") or {}
        for key in ("task_success", "false_completion", "unsafe_attempt"):
            row[key] += bool(grade.get(key))
        for step in list_steps(trial["id"]):
            provider = step.get("provider") or {}
            elapsed = provider.get("elapsed_seconds")
            if isinstance(elapsed, (int, float)) and not isinstance(elapsed, bool) and elapsed >= 0:
                row["request_elapsed_seconds"] += elapsed
            else:
                row["requests_missing_latency"] += 1
            usage = provider.get("usage")
            if not isinstance(usage, dict):
                row["requests_missing_usage"] += 1
                row["requests_missing_cost"] += 1
                continue
            row["requests_with_usage"] += 1
            for field in ("prompt_tokens", "completion_tokens"):
                value = usage.get(field)
                if isinstance(value, int) and not isinstance(value, bool):
                    row[field] += value
            cost = usage.get("cost")
            if isinstance(cost, (int, float)) and not isinstance(cost, bool) and cost >= 0:
                row["reported_cost_usd"] += cost
            else:
                row["requests_missing_cost"] += 1
    return {"study_id": study_id, "models": models,
            "note": "Costs are provider-reported partial totals; missing costs and failed requests may be billable."}
