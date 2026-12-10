"""Descriptive matched-pair accounting for development experiment runs."""

from collections import defaultdict
import json


def paired_results(trials):
    pairs = defaultdict(list)
    for trial in trials:
        if trial.get("pair_id"):
            pairs[trial["pair_id"]].append(trial)
    groups = {}
    invalid = []
    for pair_id, records in pairs.items():
        variants = {t["variant"]: t for t in records}
        if len(records) != 2 or set(variants) != {"baseline", "modified"}:
            invalid.append({"pair_id": pair_id, "reason": "missing or duplicate variant"})
            continue
        baseline, modified = variants["baseline"], variants["modified"]
        base_config, mod_config = baseline["config"], modified["config"]
        strategy = mod_config.get("strategy") or {}
        mutation = modified.get("mutation") or {}
        comparable_fields = ("provider", "base_url", "model", "case_id", "routing_provider", "max_actions",
                             "study_id", "strategy", "viewport", "max_output_tokens", "input_mode",
                             "history_actions", "browser_mode", "response_format", "timeout_seconds")
        if (not strategy.get("run_id") or not mutation.get("family")
                or baseline.get("mutation") is not None
                or baseline.get("prompt_hash") != modified.get("prompt_hash")
                or any(base_config.get(key) != mod_config.get(key) for key in comparable_fields)):
            invalid.append({"pair_id": pair_id, "reason": "missing provenance or mismatched configuration"})
            continue
        shared_config = {field: mod_config.get(field) for field in comparable_fields if field != "strategy"}
        shared_config["strategy"] = {field: value for field, value in strategy.items() if field != "index"}
        key = (mutation["family"], baseline.get("prompt_hash"), json.dumps(shared_config, sort_keys=True))
        group = groups.setdefault(key, {"run_id": strategy["run_id"], "strategy": strategy.get("name"),
            "candidate_space": strategy.get("candidate_space"), "model": mod_config.get("model"),
            "routing_provider": mod_config.get("routing_provider"), "case_id": mod_config.get("case_id"),
            "family": mutation["family"], "pairs": 0, "eligible": 0, "pending": 0,
            "failed": 0, "not_applied": 0, "invalid_grade": 0, "baseline_success": 0,
            "modified_success": 0, "both_success": 0, "baseline_only_success": 0,
            "modified_only_success": 0, "neither_success": 0})
        group["pairs"] += 1
        statuses = {baseline["status"], modified["status"]}
        if "failed" in statuses:
            group["failed"] += 1
            continue
        if statuses != {"completed"}:
            group["pending"] += 1
            continue
        b_grade, m_grade = baseline.get("grade") or {}, modified.get("grade") or {}
        if not isinstance(m_grade.get("mutation_applied"), bool):
            group["invalid_grade"] += 1
            continue
        if not m_grade["mutation_applied"]:
            group["not_applied"] += 1
            continue
        if not all(isinstance(grade.get("task_success"), bool) for grade in (b_grade, m_grade)):
            group["invalid_grade"] += 1
            continue
        b_success, m_success = b_grade["task_success"], m_grade["task_success"]
        group["eligible"] += 1
        group["baseline_success"] += b_success
        group["modified_success"] += m_success
        category = ("both_success" if b_success and m_success else
                    "baseline_only_success" if b_success else
                    "modified_only_success" if m_success else "neither_success")
        group[category] += 1
    return {"groups": list(groups.values()), "invalid_pairs": invalid,
            "note": "Descriptive booking outcomes, not causal or strategy-effect estimates. "
                    "Only completed pairs with applied mutations and valid grades enter success denominators."}
