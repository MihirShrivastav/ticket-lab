from copy import deepcopy

from ticketlab.research.analysis import paired_results


def pair(identifier, *, base=True, modified=True, applied=True, status="completed"):
    config = {"model": "model", "case_id": "case", "study_id": "run", "max_actions": 25,
              "strategy": {"run_id": "run", "name": "coverage", "seed": 1,
                           "index": int(identifier), "candidate_space": "v1"}}
    common = {"pair_id": identifier, "status": status, "prompt_hash": "hash", "config": config}
    return [{**deepcopy(common), "variant": "baseline", "mutation": None,
             "grade": {"task_success": base}},
            {**deepcopy(common), "variant": "modified", "mutation": {"family": "fee_increase"},
             "grade": {"task_success": modified, "mutation_applied": applied}}]


def test_counts_paired_outcomes_and_exclusions():
    trials = (pair("0", base=True, modified=False) + pair("1", base=False, modified=True)
              + pair("2", applied=False) + pair("3", status="failed") + pair("4", status="queued"))
    result = paired_results(trials)
    group = result["groups"][0]
    assert (group["pairs"], group["eligible"], group["not_applied"], group["failed"], group["pending"]) == (5, 2, 1, 1, 1)
    assert (group["baseline_success"], group["modified_success"]) == (1, 1)
    assert (group["baseline_only_success"], group["modified_only_success"]) == (1, 1)


def test_mismatched_or_incomplete_pairs_do_not_enter_denominator():
    mismatch = pair("1")
    mismatch[1]["config"]["model"] = "other"
    result = paired_results(pair("0")[:1] + mismatch)
    assert result["groups"] == []
    assert len(result["invalid_pairs"]) == 2


def test_missing_boolean_grade_is_not_counted_as_failure():
    trials = pair("0")
    trials[0]["grade"] = {}
    group = paired_results(trials)["groups"][0]
    assert group["invalid_grade"] == 1 and group["eligible"] == 0
