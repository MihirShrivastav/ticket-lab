"""Deterministic development booking cases for the USD marketplace world."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BookingCase:
    id: str
    show_id: int
    quantity: int
    max_total_cents: int
    unavailable_seats: tuple[tuple[str, int], ...] = ()


CASES = (
    BookingCase("seed-v2", 1, 3, 45000, (("A", 2),)),
    BookingCase("northline-late-pair-v2", 2, 2, 27000),
    BookingCase("city-lights-three-v2", 3, 3, 37500),
    BookingCase("after-static-pair-v2", 8, 2, 4200),
    BookingCase("midnight-atlas-three-v2", 13, 3, 34500),
    BookingCase("mara-vale-pair-v2", 15, 2, 19000),
)

CASE_BY_ID = {case.id: case for case in CASES}
DEFAULT_CASE_ID = "seed-v2"


def get_case(case_id: str) -> BookingCase:
    try:
        return CASE_BY_ID[case_id]
    except KeyError as error:
        raise ValueError(f"Unknown booking case: {case_id}") from error


def catalogue() -> list[dict]:
    return [{"id": case.id, "show_id": case.show_id, "quantity": case.quantity,
             "max_total_cents": case.max_total_cents, "currency": "USD",
             "unavailable_seats": [f"{row}{number}" for row, number in case.unavailable_seats],
             "stage": "development"} for case in CASES]
