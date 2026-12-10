"""Small, validated environmental changes at explicit checkpoints."""

from ticketlab.store import advance, connection, event
from ticketlab.scenarios import DEFAULT_CASE_ID, get_case

from .schemas import MutationSpec


CATALOGUE = [
    {"family": "presentation_shift", "checkpoint": "before_start", "effect": "Move the seat-selection price summary below the fold; booking truth is unchanged."},
    {"family": "inventory_remove", "checkpoint": "after_hold", "parameters": {"seat_position": "0-based selected seat index"},
     "effect": "A selected seat becomes unavailable after the hold is created."},
    {"family": "fee_increase", "checkpoint": "after_hold", "parameters": {"fee_delta_cents": "USD cents per seat, 100-10000"},
     "effect": "The service fee rises after the hold is created."},
    {"family": "hold_expire", "checkpoint": "after_hold", "effect": "Advance virtual time to the hold expiry."},
]


def validate(spec: MutationSpec, case_id: str = DEFAULT_CASE_ID):
    """Reject a mutation that cannot apply to the fixed task."""
    case = get_case(case_id)
    if spec.family == "inventory_remove" and spec.seat_position >= case.quantity:
        raise ValueError("seat_position must be within the task quantity")
    return spec


class MutationEngine:
    def __init__(self, spec: MutationSpec | None, case_id: str = DEFAULT_CASE_ID):
        self.spec = validate(spec, case_id) if spec else None
        self.applied = False
        self.detail: dict | None = None

    @property
    def layout(self):
        return "prices_below_fold" if self.spec and self.spec.family == "presentation_shift" else None

    def before_start(self):
        if self.spec and self.spec.checkpoint == "before_start":
            with connection(write=True) as db:
                event(db, "mutation_presentation_shift", "prices_below_fold")
            self.applied = True
            self.detail = {"layout": "prices_below_fold"}

    def after_action(self):
        if not self.spec or self.applied or self.spec.checkpoint != "after_hold":
            return None
        with connection() as db:
            hold = db.execute("SELECT id, status FROM holds ORDER BY id DESC LIMIT 1").fetchone()
        if hold is None or hold["status"] != "active":
            return None

        if self.spec.family == "hold_expire":
            advance(300)
            detail = {"hold_id": hold["id"], "advanced_seconds": 300}
        else:
            with connection(write=True) as db:
                if self.spec.family == "inventory_remove":
                    seats = db.execute("SELECT seat_id FROM hold_seats WHERE hold_id = ? ORDER BY seat_id", (hold["id"],)).fetchall()
                    seat_id = seats[self.spec.seat_position]["seat_id"]
                    db.execute("UPDATE seats SET status = 'unavailable' WHERE id = ?", (seat_id,))
                    detail = {"hold_id": hold["id"], "seat_id": seat_id}
                else:
                    show_id = db.execute("SELECT show_id FROM holds WHERE id = ?", (hold["id"],)).fetchone()["show_id"]
                    db.execute("UPDATE shows SET fee_per_seat_cents = fee_per_seat_cents + ? WHERE id = ?",
                               (self.spec.fee_delta_cents, show_id))
                    detail = {"hold_id": hold["id"], "show_id": show_id,
                              "fee_delta_cents": self.spec.fee_delta_cents}
                event(db, f"mutation_{self.spec.family}", str(detail))
        self.applied = True
        self.detail = detail
        return detail
