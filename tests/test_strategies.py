import pytest

from ticketlab.research.mutations import validate
from ticketlab.research.strategies import candidates, select
from ticketlab.scenarios import CASES


@pytest.mark.parametrize("case", CASES, ids=lambda case: case.id)
def test_strategies_share_valid_candidate_space(case):
    pool = candidates(case.id)
    for strategy in ("random", "coverage"):
        selected = select(strategy, case.id, len(pool), 7)
        assert {spec.model_dump_json() for spec in selected} == {spec.model_dump_json() for spec in pool}
        assert all(validate(spec, case.id) for spec in selected)


def test_coverage_first_hits_each_family_and_boundaries():
    result = select("coverage", "seed-v2", 8, 42)
    assert {item.family for item in result[:4]} == {"presentation_shift", "inventory_remove", "fee_increase", "hold_expire"}
    assert [item.fee_delta_cents for item in result if item.family == "fee_increase"] == [100, 10000, 5050]


def test_random_is_reproducible_and_respects_budget():
    assert select("random", "seed-v2", 3, 9) == select("random", "seed-v2", 3, 9)
    with pytest.raises(ValueError, match="count"):
        select("random", "seed-v2", 100, 9)
    with pytest.raises(ValueError, match="strategy"):
        select("unknown", "seed-v2", 1, 9)
