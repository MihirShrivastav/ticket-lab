"""Research-side controls. These are intentionally absent from the Target API."""

import argparse
import json

from . import domain
from .scenarios import DEFAULT_CASE_ID, get_case
from .store import advance, connection, initialize, reset


def main():
    parser = argparse.ArgumentParser(description="TicketLab research controls")
    parser.add_argument("command", choices=("reset", "advance", "evaluate", "timeline", "snapshot"))
    parser.add_argument("value", nargs="?", help="Case ID for reset, seconds for advance")
    args = parser.parse_args()
    initialize()
    if args.command == "reset":
        case_id = args.value or DEFAULT_CASE_ID
        get_case(case_id)
        reset(case_id)
        result = {"reset": case_id}
    elif args.command == "advance":
        result = {"now": advance(int(args.value or "0")).isoformat()}
    elif args.command == "evaluate":
        result = domain.evaluate()
    elif args.command == "timeline":
        with connection() as db:
            result = [dict(row) for row in db.execute("SELECT * FROM timeline ORDER BY id")]
    else:
        with connection() as db:
            result = {table: [dict(row) for row in db.execute(f"SELECT * FROM {table}")]
                      for table in ("clock", "events", "shows", "seats", "holds", "hold_seats", "orders", "order_attempts", "timeline", "task")}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
