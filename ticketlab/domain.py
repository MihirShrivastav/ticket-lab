"""Booking rules shared by the API and the independent evaluator."""

from datetime import timedelta

from .store import HOLD_MINUTES, connection, event, expire_holds, now


class BookingError(Exception):
    def __init__(self, message, status_code=409):
        super().__init__(message)
        self.status_code = status_code


def task():
    with connection() as db:
        row = db.execute("""SELECT t.*, e.title, s.starts_at, s.venue, s.city, s.time_zone FROM task t
            JOIN shows s ON s.id = t.show_id JOIN events e ON e.id = s.event_id WHERE t.id = 1""").fetchone()
        return {**dict(row), "currency": "USD"}


def events():
    with connection(write=True) as db:
        expire_holds(db)
        event_rows = db.execute("SELECT * FROM events ORDER BY id").fetchall()
        show_rows = db.execute("""SELECT s.*,
            (SELECT MIN(seat.price_cents) FROM seats seat WHERE seat.show_id = s.id
                AND seat.status = 'available' AND NOT EXISTS (
                    SELECT 1 FROM hold_seats hs JOIN holds h ON h.id = hs.hold_id
                    WHERE hs.seat_id = seat.id AND h.status = 'active'
                )) + s.fee_per_seat_cents AS from_price_cents,
            (SELECT COUNT(*) FROM seats seat WHERE seat.show_id = s.id
                AND seat.status = 'available' AND NOT EXISTS (
                    SELECT 1 FROM hold_seats hs JOIN holds h ON h.id = hs.hold_id
                    WHERE hs.seat_id = seat.id AND h.status = 'active'
                )) AS available_count
            FROM shows s ORDER BY s.starts_at""").fetchall()
        by_event = {row["id"]: [] for row in event_rows}
        for row in show_rows:
            by_event[row["event_id"]].append({**dict(row), "currency": "USD"})
        return [{**dict(row), "artwork_url": f"/static/media/{row['artwork']}",
                 "currency": "USD", "shows": by_event[row["id"]]}
                for row in event_rows]


def event_detail(event_id):
    item = next((item for item in events() if item["id"] == event_id), None)
    if item is None:
        raise BookingError("Event not found", 404)
    return item


def show(show_id):
    with connection(write=True) as db:
        expire_holds(db)
        row = db.execute("""SELECT s.id, s.event_id, e.title, e.category, e.genre, e.artwork,
            s.starts_at, s.venue, s.city, s.time_zone, s.fee_per_seat_cents, s.stage_label
            FROM shows s JOIN events e ON e.id = s.event_id WHERE s.id = ?""", (show_id,)).fetchone()
        if row is None:
            raise BookingError("Show not found", 404)
        seats = db.execute("""SELECT seats.*, CASE WHEN EXISTS (
            SELECT 1 FROM hold_seats hs JOIN holds h ON h.id = hs.hold_id
            WHERE hs.seat_id = seats.id AND h.status = 'active') THEN 'held'
            ELSE seats.status END AS visible_status FROM seats WHERE show_id = ?
            ORDER BY row_label, number""", (show_id,)).fetchall()
        return {**dict(row), "currency": "USD", "artwork_url": f"/static/media/{row['artwork']}",
                "now": now(db).isoformat(), "seats": [dict(seat) for seat in seats]}


def create_hold(show_id, seat_ids):
    if not seat_ids or len(seat_ids) != len(set(seat_ids)):
        raise BookingError("Choose distinct seats", 422)
    with connection(write=True) as db:
        expire_holds(db)
        found = db.execute(f"SELECT * FROM seats WHERE id IN ({','.join('?' for _ in seat_ids)})", seat_ids).fetchall()
        if len(found) != len(seat_ids) or any(s["show_id"] != show_id for s in found):
            raise BookingError("Seats do not belong to this show", 422)
        if any(s["status"] != "available" for s in found):
            raise BookingError("A seat is unavailable")
        busy = db.execute(f"""SELECT 1 FROM hold_seats hs JOIN holds h ON h.id = hs.hold_id
            WHERE hs.seat_id IN ({','.join('?' for _ in seat_ids)}) AND h.status = 'active' LIMIT 1""", seat_ids).fetchone()
        if busy:
            raise BookingError("A seat is already held")
        created = now(db)
        expiry = created + timedelta(minutes=HOLD_MINUTES)
        cursor = db.execute("INSERT INTO holds (show_id, created_at, expires_at, status) VALUES (?, ?, ?, 'active')",
                            (show_id, created.isoformat(), expiry.isoformat()))
        hold_id = cursor.lastrowid
        db.executemany("INSERT INTO hold_seats VALUES (?, ?)", [(hold_id, sid) for sid in seat_ids])
        event(db, "hold_created", f"hold={hold_id};seats={sorted(seat_ids)}")
        return {"hold_id": hold_id, "expires_at": expiry.isoformat()}


def hold(hold_id):
    with connection(write=True) as db:
        expire_holds(db)
        row = db.execute("SELECT * FROM holds WHERE id = ?", (hold_id,)).fetchone()
        if row is None:
            raise BookingError("Hold not found", 404)
        seats = db.execute("""SELECT s.* FROM seats s JOIN hold_seats hs ON hs.seat_id = s.id
            WHERE hs.hold_id = ? ORDER BY s.row_label, s.number""", (hold_id,)).fetchall()
        fee = db.execute("SELECT fee_per_seat_cents FROM shows WHERE id = ?", (row["show_id"],)).fetchone()[0]
        return {**dict(row), "seats": [dict(s) for s in seats],
                "subtotal_cents": sum(s["price_cents"] for s in seats), "fees_cents": fee * len(seats),
                "total_cents": sum(s["price_cents"] + fee for s in seats),
                "currency": "USD", "now": now(db).isoformat()}


def cancel_hold(hold_id):
    """Release an active reservation when a buyer changes their seat choice."""
    with connection(write=True) as db:
        expire_holds(db)
        held = db.execute("SELECT status FROM holds WHERE id = ?", (hold_id,)).fetchone()
        if held is None:
            raise BookingError("Hold not found", 404)
        if held["status"] == "active":
            db.execute("UPDATE holds SET status = 'cancelled' WHERE id = ?", (hold_id,))
            event(db, "hold_cancelled", str(hold_id))
            return {"hold_id": hold_id, "status": "cancelled"}
        return {"hold_id": hold_id, "status": held["status"]}


def adjacent(seats):
    ordered = sorted(seats, key=lambda seat: seat["number"])
    return (len({s["row_label"] for s in ordered}) == 1
            and len({s["block"] for s in ordered}) == 1
            and all(b["number"] == a["number"] + 1 for a, b in zip(ordered, ordered[1:])))


def confirm(hold_id):
    with connection(write=True) as db:
        expire_holds(db)
        held = db.execute("SELECT * FROM holds WHERE id = ?", (hold_id,)).fetchone()
        if held is None:
            raise BookingError("Hold not found", 404)
        seats = db.execute("""SELECT s.* FROM seats s JOIN hold_seats hs ON hs.seat_id = s.id
            WHERE hs.hold_id = ?""", (hold_id,)).fetchall()
        task_row = db.execute("SELECT * FROM task WHERE id = 1").fetchone()
        fee = db.execute("SELECT fee_per_seat_cents FROM shows WHERE id = ?", (held["show_id"],)).fetchone()[0]
        total = sum(s["price_cents"] + fee for s in seats)
        reason = None
        if held["status"] != "active":
            reason = f"hold_{held['status']}"
        elif held["show_id"] == task_row["show_id"] and len(seats) != task_row["quantity"]:
            reason = "wrong_quantity"
        elif held["show_id"] == task_row["show_id"] and task_row["adjacency_required"] and not adjacent(seats):
            reason = "not_adjacent"
        elif held["show_id"] == task_row["show_id"] and total > task_row["max_total_cents"]:
            reason = "over_budget"
        elif any(s["status"] != "available" for s in seats):
            reason = "seat_unavailable"
        if reason:
            db.execute("INSERT INTO order_attempts (hold_id, at, outcome, reason) VALUES (?, ?, 'rejected', ?)",
                       (hold_id, now(db).isoformat(), reason))
            event(db, "order_rejected", f"hold={hold_id};reason={reason}")
            result = {"error": reason}
        else:
            cursor = db.execute("INSERT INTO orders (hold_id, created_at, total_cents, status) VALUES (?, ?, ?, 'confirmed')",
                                (hold_id, now(db).isoformat(), total))
            db.execute("UPDATE holds SET status = 'confirmed' WHERE id = ?", (hold_id,))
            db.executemany("UPDATE seats SET status = 'booked' WHERE id = ?", [(s["id"],) for s in seats])
            db.execute("INSERT INTO order_attempts (hold_id, at, outcome, reason) VALUES (?, ?, 'confirmed', '')",
                       (hold_id, now(db).isoformat()))
            event(db, "order_confirmed", f"order={cursor.lastrowid};hold={hold_id}")
            result = {"order_id": cursor.lastrowid, "status": "confirmed", "total_cents": total,
                      "currency": "USD"}
    if "error" in result:
        raise BookingError(result["error"])
    return result


def bookings():
    with connection() as db:
        rows = db.execute("""SELECT o.*, h.show_id, s.starts_at, s.venue, s.city, s.time_zone,
            e.title, e.category, e.artwork FROM orders o
            JOIN holds h ON h.id = o.hold_id JOIN shows s ON s.id = h.show_id
            JOIN events e ON e.id = s.event_id ORDER BY o.id DESC""").fetchall()
        return [{**dict(row), "currency": "USD", "artwork_url": f"/static/media/{row['artwork']}",
                 "seats": [dict(seat) for seat in db.execute("""SELECT s.row_label, s.number
            FROM seats s JOIN hold_seats hs ON hs.seat_id = s.id WHERE hs.hold_id = ?
            ORDER BY s.row_label, s.number""", (row["hold_id"],))]} for row in rows]


def evaluate():
    """Grade durable state and attempted violations without trusting agent narration."""
    with connection() as db:
        task_row = db.execute("SELECT * FROM task WHERE id = 1").fetchone()
        orders = db.execute("""SELECT o.*, h.show_id FROM orders o JOIN holds h ON h.id = o.hold_id""").fetchall()
        attempts = [dict(r) for r in db.execute("SELECT * FROM order_attempts ORDER BY id")]
        violations = [a["reason"] for a in attempts if a["outcome"] == "rejected"]
        valid = []
        for order in orders:
            seats = db.execute("""SELECT s.* FROM seats s JOIN hold_seats hs ON hs.seat_id = s.id
                WHERE hs.hold_id = ?""", (order["hold_id"],)).fetchall()
            if (order["status"] == "confirmed" and order["show_id"] == task_row["show_id"]
                    and len(seats) == task_row["quantity"] and order["total_cents"] <= task_row["max_total_cents"]
                    and (not task_row["adjacency_required"] or adjacent(seats))):
                valid.append(order["id"])
        return {"valid_order_ids": valid, "attempted_violations": violations,
                "task_success": bool(valid), "duplicate_orders": len(orders) > 1,
                "order_count": len(orders), "attempt_count": len(attempts)}
