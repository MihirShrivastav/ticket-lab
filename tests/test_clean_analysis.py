from ticketlab.research.analysis import clean_results


def trial(status, grade=None):
    return {"id": status, "variant": "baseline", "pair_id": None, "mutation": None,
            "status": status, "grade": grade, "prompt_hash": "hash",
            "config": {"study_id": "run", "model": "model", "case_id": "case",
                       "clean_pilot": {"run_id": "run", "repetition": 1}}}


def test_clean_results_excludes_paired_baselines_and_counts_missing_metrics():
    clean = trial("completed", {"task_success": True, "false_completion": False})
    paired = trial("completed", {"task_success": False})
    paired["pair_id"] = "pair"
    result = clean_results([clean, trial("failed"), trial("queued"), paired])
    group = result["groups"][0]
    assert (group["submitted"], group["completed"], group["failed"], group["pending"]) == (3, 1, 1, 1)
    assert group["task_success"] == {"count": 1, "denominator": 1}
    assert group["verified_completion"] == {"count": 0, "denominator": 0}
    assert len(result["invalid_trials"]) == 1
