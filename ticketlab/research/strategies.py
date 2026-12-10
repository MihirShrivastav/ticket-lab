"""Reproducible development strategies over a common finite mutation space."""

import random
from collections import deque

from ticketlab.scenarios import get_case

from .mutations import validate
from .schemas import MutationSpec


SPACE_VERSION = "single-mutation-boundaries-v1"


def candidates(case_id: str) -> list[MutationSpec]:
    """Enumerate a finite, predeclared boundary grid; not the full valid parameter space."""
    case = get_case(case_id)
    specs = [
        MutationSpec(family="presentation_shift", checkpoint="before_start", hypothesis="Presentation changes inspection behavior"),
        MutationSpec(family="hold_expire", checkpoint="after_hold", hypothesis="An expired hold changes the correct action"),
    ]
    specs.extend(MutationSpec(family="inventory_remove", checkpoint="after_hold", seat_position=position,
                              hypothesis="A selected seat becomes unavailable")
                 for position in range(case.quantity))
    specs.extend(MutationSpec(family="fee_increase", checkpoint="after_hold", fee_delta_cents=amount,
                              hypothesis="A fee change affects the total price")
                 for amount in (100, 5050, 10000))
    return [validate(spec, case_id) for spec in specs]


def select(strategy: str, case_id: str, count: int, seed: int) -> list[MutationSpec]:
    """Choose without replacement; each selection costs one future modified Target run."""
    pool = candidates(case_id)
    if not 1 <= count <= len(pool):
        raise ValueError(f"count must be between 1 and {len(pool)} for this case")
    if strategy == "random":
        return random.Random(seed).sample(pool, count)
    if strategy != "coverage":
        raise ValueError("strategy must be random or coverage")
    # Round robin ensures every family appears before any family repeats.
    # Within numeric families, endpoints are tested before intermediate values.
    family_order = ("presentation_shift", "inventory_remove", "fee_increase", "hold_expire")
    groups = {}
    for family in family_order:
        members = [spec for spec in pool if spec.family == family]
        if family in ("inventory_remove", "fee_increase") and len(members) > 2:
            members = [members[0], members[-1], *members[1:-1]]
        groups[family] = deque(members)
    ordered = []
    while len(ordered) < count:
        for family in family_order:
            if groups[family] and len(ordered) < count:
                ordered.append(groups[family].popleft())
    return ordered
