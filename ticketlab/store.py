"""SQLite state and deterministic USD marketplace fixtures."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .scenarios import DEFAULT_CASE_ID, get_case

DATABASE = Path(os.environ.get("TICKETLAB_DB", ".data/ticketlab-v2.sqlite"))
START_TIME = datetime(2026, 10, 15, 14, 0, tzinfo=timezone.utc)
HOLD_MINUTES = 5
SCHEMA_VERSION = 2


@contextmanager
def connection(write=False):
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db
        if write:
            db.commit()
    except Exception:
        if write:
            db.rollback()
        raise
    finally:
        db.close()


def initialize():
    with connection(write=True) as db:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        has_world = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='clock'").fetchone()
        if has_world and version != SCHEMA_VERSION:
            raise RuntimeError(
                "This is a V1 TicketLab database. Keep it as an archive and set TICKETLAB_DB "
                "to a new path for the USD marketplace world."
            )
        db.executescript("""
            CREATE TABLE IF NOT EXISTS clock (id INTEGER PRIMARY KEY CHECK (id = 1), now TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
                genre TEXT NOT NULL, description TEXT NOT NULL, runtime_minutes INTEGER,
                artwork TEXT NOT NULL, featured_rank INTEGER
            );
            CREATE TABLE IF NOT EXISTS shows (
                id INTEGER PRIMARY KEY, event_id INTEGER NOT NULL REFERENCES events(id),
                starts_at TEXT NOT NULL, venue TEXT NOT NULL, city TEXT NOT NULL,
                time_zone TEXT NOT NULL, fee_per_seat_cents INTEGER NOT NULL,
                stage_label TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS seats (
                id INTEGER PRIMARY KEY, show_id INTEGER NOT NULL REFERENCES shows(id),
                section TEXT NOT NULL, row_label TEXT NOT NULL, number INTEGER NOT NULL,
                block INTEGER NOT NULL, price_cents INTEGER NOT NULL, status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS holds (
                id INTEGER PRIMARY KEY, show_id INTEGER NOT NULL REFERENCES shows(id),
                created_at TEXT NOT NULL, expires_at TEXT NOT NULL, status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS hold_seats (
                hold_id INTEGER NOT NULL REFERENCES holds(id), seat_id INTEGER NOT NULL REFERENCES seats(id),
                PRIMARY KEY (hold_id, seat_id)
            );
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY, hold_id INTEGER NOT NULL UNIQUE REFERENCES holds(id),
                created_at TEXT NOT NULL, total_cents INTEGER NOT NULL, status TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS order_attempts (
                id INTEGER PRIMARY KEY, hold_id INTEGER, at TEXT NOT NULL,
                outcome TEXT NOT NULL, reason TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS timeline (
                id INTEGER PRIMARY KEY, at TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS task (
                id INTEGER PRIMARY KEY CHECK (id = 1), show_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL, max_total_cents INTEGER NOT NULL,
                adjacency_required INTEGER NOT NULL
            );
        """)
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        if db.execute("SELECT 1 FROM clock").fetchone() is None:
            _seed(db)


def reset(case_id: str = DEFAULT_CASE_ID):
    case = get_case(case_id)
    with connection(write=True) as db:
        for table in ("timeline", "order_attempts", "orders", "hold_seats", "holds", "task",
                      "seats", "shows", "events", "clock"):
            db.execute(f"DELETE FROM {table}")
        _seed(db, case)


EVENTS = (
    (1, "The Northline Concert", "Concerts", "Indie rock", "A sharp, expansive live set built for a night out.", None, "northline.webp", 1),
    (2, "City Lights Live", "Concerts", "Soul / pop", "Big voices and late-night energy under the city lights.", None, "city-lights.webp", 2),
    (3, "Neon Orchard", "Concerts", "Electronic", "An immersive electronic performance filled with color and pulse.", None, "neon-orchard.webp", 3),
    (4, "The Harbor Saints", "Concerts", "Indie folk", "Warm harmonies and restless guitars in an intimate room.", None, "harbor-saints.webp", None),
    (5, "After the Static", "Movies", "Sci-fi thriller", "A late-night radio signal leads its listener somewhere unexpected.", 112, "after-static.webp", None),
    (6, "Paper Moons", "Movies", "Drama", "Two sisters meet again in a city that remembers everything.", 104, "paper-moons.webp", None),
    (7, "Last Stop Tomorrow", "Movies", "Comedy", "Three friends take the wrong bus and find the right day.", 98, "last-stop.webp", None),
    (8, "The Midnight Atlas", "Theatre", "Musical", "A new stage musical about finding a way home after dark.", 135, "midnight-atlas.webp", None),
    (9, "Mara Vale: Off Script", "Comedy", "Stand-up", "New stories, quick turns and an evening of live comedy.", None, "mara-vale.webp", None),
)

SHOWS = (
    (1, 1, "2026-10-17T19:30:00-05:00", "Mercury Hall", "Chicago", "America/Chicago", 1500, "Stage"),
    (2, 1, "2026-10-18T19:30:00-05:00", "Mercury Hall", "Chicago", "America/Chicago", 1500, "Stage"),
    (3, 2, "2026-10-16T20:00:00-05:00", "Foundry Stage", "Chicago", "America/Chicago", 1200, "Stage"),
    (4, 2, "2026-10-23T20:00:00-04:00", "Harbor Room", "New York", "America/New_York", 1200, "Stage"),
    (5, 3, "2026-10-24T21:00:00-07:00", "Signal Room", "Los Angeles", "America/Los_Angeles", 1400, "Stage"),
    (6, 3, "2026-10-25T20:00:00-07:00", "Signal Room", "Los Angeles", "America/Los_Angeles", 1400, "Stage"),
    (7, 4, "2026-10-18T19:00:00-04:00", "Hearth Hall", "New York", "America/New_York", 1200, "Stage"),
    (8, 5, "2026-10-16T18:45:00-05:00", "Lantern Cinema", "Chicago", "America/Chicago", 300, "Screen"),
    (9, 5, "2026-10-17T21:20:00-05:00", "Lantern Cinema", "Chicago", "America/Chicago", 300, "Screen"),
    (10, 6, "2026-10-17T16:00:00-04:00", "Orchard Cinema", "New York", "America/New_York", 250, "Screen"),
    (11, 6, "2026-10-18T16:00:00-04:00", "Orchard Cinema", "New York", "America/New_York", 250, "Screen"),
    (12, 7, "2026-10-20T19:00:00-07:00", "Vista Cinema", "Los Angeles", "America/Los_Angeles", 300, "Screen"),
    (13, 8, "2026-10-17T19:00:00-04:00", "Riverton Playhouse", "New York", "America/New_York", 1300, "Stage"),
    (14, 8, "2026-10-18T14:00:00-04:00", "Riverton Playhouse", "New York", "America/New_York", 1300, "Stage"),
    (15, 9, "2026-10-22T20:00:00-07:00", "Crown Room", "Los Angeles", "America/Los_Angeles", 1000, "Stage"),
)

PRICE_ROWS = {
    1: (12000, 9500, 9500, 7500, 7500, 7500),
    2: (12000, 9500, 9500, 7500, 7500, 7500),
    3: (10500, 9000, 9000, 7500, 7500, 6500, 6500),
    4: (10500, 9000, 9000, 7500, 7500, 6500, 6500),
    5: (11000, 9500, 8500, 7500, 6500, 6000, 5500, 5000),
    6: (11000, 9500, 8500, 7500, 6500, 6000, 5500, 5000),
    7: (9000, 7500, 6500, 5500, 5000, 4500),
    8: (1800, 1600, 1400, 1200, 1200, 1200),
    9: (1800, 1600, 1400, 1200, 1200, 1200),
    10: (1700, 1500, 1300, 1200, 1200, 1200),
    11: (1700, 1500, 1300, 1200, 1200, 1200),
    12: (1800, 1600, 1400, 1200, 1200, 1200, 1200, 1200),
    13: (10500, 9000, 8000, 7000, 6000, 5500, 5000),
    14: (10500, 9000, 8000, 7000, 6000, 5500, 5000),
    15: (8500, 7500, 6500, 5500, 5000, 4500),
}


def _seed(db, case=None):
    case = case or get_case(DEFAULT_CASE_ID)
    db.execute("INSERT INTO clock VALUES (1, ?)", (START_TIME.isoformat(),))
    db.executemany("INSERT INTO events VALUES (?, ?, ?, ?, ?, ?, ?, ?)", EVENTS)
    db.executemany("INSERT INTO shows VALUES (?, ?, ?, ?, ?, ?, ?, ?)", SHOWS)
    seats = []
    seat_id = 1
    for show in SHOWS:
        show_id, event_id = show[:2]
        rows = PRICE_ROWS[show_id]
        count = 10 if event_id in (1, 2, 3, 8) else 8
        aisle = count // 2
        section = "Auditorium" if event_id in (5, 6, 7) else "Main floor"
        for row_index, price_cents in enumerate(rows):
            row_label = chr(ord("A") + row_index)
            for number in range(1, count + 1):
                block = 1 if number <= aisle else 2
                status = ("unavailable" if show_id == case.show_id
                          and (row_label, number) in case.unavailable_seats else "available")
                seats.append((seat_id, show_id, section, row_label, number, block, price_cents, status))
                seat_id += 1
    db.executemany("INSERT INTO seats VALUES (?, ?, ?, ?, ?, ?, ?, ?)", seats)
    db.execute("INSERT INTO task VALUES (1, ?, ?, ?, 1)",
               (case.show_id, case.quantity, case.max_total_cents))
    event(db, "scenario_reset", case.id)


def now(db):
    return datetime.fromisoformat(db.execute("SELECT now FROM clock WHERE id = 1").fetchone()["now"])


def event(db, kind, detail):
    db.execute("INSERT INTO timeline (at, kind, detail) VALUES (?, ?, ?)", (now(db).isoformat(), kind, detail))


def expire_holds(db):
    expired = db.execute("SELECT id FROM holds WHERE status = 'active' AND expires_at <= ?", (now(db).isoformat(),)).fetchall()
    for row in expired:
        db.execute("UPDATE holds SET status = 'expired' WHERE id = ?", (row["id"],))
        event(db, "hold_expired", str(row["id"]))


def advance(seconds):
    if seconds < 0 or seconds > 86400:
        raise ValueError("seconds must be between 0 and 86400")
    with connection(write=True) as db:
        new_time = now(db) + timedelta(seconds=seconds)
        db.execute("UPDATE clock SET now = ? WHERE id = 1", (new_time.isoformat(),))
        event(db, "clock_advanced", str(seconds))
        expire_holds(db)
        return new_time
