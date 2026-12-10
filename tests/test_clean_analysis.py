from ticketlab.research.analysis import clean_results
from ticketlab.research.schemas import TrialRequest
import pytest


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


def test_scheduled_clean_metadata_requires_full_provenance():
    with pytest.raises(ValueError):
        TrialRequest(study_id="pilot", clean_repetition=1)
    request = TrialRequest(study_id="pilot", clean_repetition=1, clean_schedule_index=0,
                           clean_schedule_seed=42)
    assert request.clean_schedule_index == 0
