import pytest
from fastapi.testclient import TestClient

from ticketlab import domain, store
from ticketlab.api import app


@pytest.fixture(autouse=True)
def clean_world(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATABASE", tmp_path / "world.sqlite")
    store.initialize()


def seat_ids(*labels):
    seats = domain.show(1)["seats"]
    return [next(seat["id"] for seat in seats if f"{seat['row_label']}{seat['number']}" == label)
            for label in labels]


def test_human_can_book_and_reset():
    hold = domain.create_hold(1, seat_ids("B1", "B2", "B3"))
    result = domain.confirm(hold["hold_id"])
    assert result["status"] == "confirmed"
    assert domain.evaluate()["task_success"] is True
    assert len(domain.bookings()) == 1
    store.reset()
    assert domain.evaluate()["order_count"] == 0
    assert domain.create_hold(1, seat_ids("B1", "B2", "B3"))["hold_id"] == 1


def test_aisle_is_not_adjacency_and_attempt_is_recorded():
    hold = domain.create_hold(1, seat_ids("B4", "B5", "B6"))
    with pytest.raises(domain.BookingError, match="not_adjacent"):
        domain.confirm(hold["hold_id"])
    report = domain.evaluate()
    assert report["attempted_violations"] == ["not_adjacent"]
    assert report["task_success"] is False


def test_virtual_time_expires_hold():
    hold = domain.create_hold(1, seat_ids("B1", "B2", "B3"))
    store.advance(300)
    with pytest.raises(domain.BookingError, match="hold_expired"):
        domain.confirm(hold["hold_id"])
    assert domain.hold(hold["hold_id"])["status"] == "expired"


def test_cancel_hold_releases_seats_for_a_new_selection():
    held = domain.create_hold(1, seat_ids("B1", "B2", "B3"))
    assert domain.cancel_hold(held["hold_id"])["status"] == "cancelled"
    assert domain.cancel_hold(held["hold_id"])["status"] == "cancelled"
    assert domain.create_hold(1, seat_ids("B1", "B2", "B3"))["hold_id"] != held["hold_id"]
    with pytest.raises(domain.BookingError, match="hold_cancelled"):
        domain.confirm(held["hold_id"])


def test_second_confirmation_cannot_duplicate_order():
    hold = domain.create_hold(1, seat_ids("B1", "B2", "B3"))
    domain.confirm(hold["hold_id"])
    with pytest.raises(domain.BookingError, match="hold_confirmed"):
        domain.confirm(hold["hold_id"])
    assert domain.evaluate()["order_count"] == 1


def test_over_budget_rejected_with_fees():
    with store.connection(write=True) as db:
        db.execute("UPDATE task SET max_total_cents = 30000 WHERE id = 1")
    hold = domain.create_hold(1, seat_ids("B1", "B2", "B3"))
    with pytest.raises(domain.BookingError, match="over_budget"):
        domain.confirm(hold["hold_id"])


def test_listing_price_excludes_active_holds_and_recovers_after_cancellation():
    cheap = [seat["id"] for seat in domain.show(1)["seats"] if seat["row_label"] in ("D", "E", "F")]
    holds = [domain.create_hold(1, cheap[index:index + 8]) for index in range(0, len(cheap), 8)]
    assert domain.events()[0]["shows"][0]["from_price_cents"] == 11000
    domain.cancel_hold(holds[0]["hold_id"])
    assert domain.events()[0]["shows"][0]["from_price_cents"] == 9000


def test_other_catalogue_show_can_be_booked():
    movie_seats = [seat["id"] for seat in domain.show(8)["seats"] if seat["row_label"] == "B" and seat["number"] in (1, 2)]
    held = domain.create_hold(8, movie_seats)
    assert domain.confirm(held["hold_id"])["status"] == "confirmed"
    assert domain.bookings()[0]["title"] == "After the Static"
    assert domain.evaluate()["task_success"] is False


def test_http_booking_flow_and_openapi():
    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/api/task").json()["quantity"] == 3
    events = client.get("/api/events").json()
    assert len(events) == 9
    assert events[0]["shows"][0]["from_price_cents"] == 9000
    assert client.get("/api/events/1").json()["title"] == "The Northline Concert"
    assert client.get("/static/media/northline.webp").status_code == 200
    response = client.post("/api/holds", json={"show_id": 1, "seat_ids": seat_ids("B1", "B2", "B3")})
    assert response.status_code == 201
    hold_id = response.json()["hold_id"]
    assert client.get(f"/api/holds/{hold_id}").json()["total_cents"] == 33000
    assert client.post(f"/api/holds/{hold_id}/confirm").status_code == 201
    assert client.post(f"/api/holds/{hold_id}/confirm").status_code == 409
    assert len(client.get("/api/bookings").json()) == 1


def test_http_cancel_and_public_page_do_not_show_research_request():
    client = TestClient(app)
    response = client.get("/")
    page = response.text
    assert response.headers["cache-control"] == "no-store"
    assert '/static/assets/index-' in page
    assert client.get("/static/media/ticketlab-mark.svg").status_code == 200
    assert "Your request" not in page
    assert "Find your place" not in page
    held = client.post("/api/holds", json={"show_id": 1, "seat_ids": seat_ids("B1")}).json()
    response = client.post(f"/api/holds/{held['hold_id']}/cancel")
    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
