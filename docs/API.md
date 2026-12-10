# TicketLab API specification

Version: **0.4.0**. From the repository root, install Python dependencies with `pip install -r requirements.txt`, then run `npm ci`, `npm run build`, and `uvicorn ticketlab.api:app --reload`. The service requires the built frontend. Browse `http://127.0.0.1:8000`; the generated OpenAPI schema is at `/openapi.json` and the interactive API reference is at `/docs`. `python -m ticketlab.cli reset` restores the V2 seed. `python -m scripts.ui_smoke` checks a browser booking against a temporary database; use `--channel chrome` if installed Chrome is the available browser.

This is a local research fixture with no accounts or real payments. Times are ISO 8601 with offsets and each show has an IANA time zone. **Money is integer USD cents**: fields use names such as `price_cents`, `fee_per_seat_cents`, `max_total_cents`, and `total_cents`. Price-bearing responses include `currency: "USD"`. Errors use `{ "detail": "message" }`.

| Method | Path | Contract |
| --- | --- | --- |
| GET | `/api/task` | Research customer's target `show_id`, quantity, adjacency requirement, `max_total_cents`, and show context. This is not requested by the public website. |
| GET | `/api/events` | Nine events with category, genre, description, artwork URL, featured rank, runtime where relevant, and nested showtimes. Each showtime includes local date, venue, city, time zone, fee, available count, and `from_price_cents`. The latter is the cheapest **currently available** seat with fees, excluding active holds; `null` means sold out. |
| GET | `/api/events/{event_id}` | One event with the same shape. Unknown ID: `404`. |
| GET | `/api/shows/{show_id}` | Show metadata and seats with row, number, aisle block, `price_cents`, stored status and `visible_status` (including held). Unknown ID: `404`. |
| POST | `/api/holds` | Body `{ "show_id": 1, "seat_ids": [11, 12, 13] }`. Reserve distinct available seats for five virtual minutes. Returns `201` with `hold_id` and `expires_at`; invalid input `422`, unavailable seat `409`. |
| GET | `/api/holds/{hold_id}` | Hold status, seats, `subtotal_cents`, `fees_cents`, `total_cents`, expiry and virtual time. Unknown ID: `404`. |
| POST | `/api/holds/{hold_id}/cancel` | Release an active hold. Repeated cancellation is safe. |
| POST | `/api/holds/{hold_id}/confirm` | Confirm an active hold if seats remain available. For the active research target show, also enforce task quantity, same-row and same-block adjacency, and budget including fees. Other catalogue shows remain bookable in the public marketplace. Returns `201` with order ID, status and `total_cents`; rejected known holds return `409` and record the reason. |
| GET | `/api/bookings` | Durable confirmed orders with event, venue, local time, seat labels, `total_cents` and currency. |

`GET /` and client routes such as `/events/1`, `/shows/1/seats`, `/checkout/1`, and `/bookings` serve the React interface. `/static/` serves hashed Vite assets, the local Outfit font, logo and event photos. HTML is `Cache-Control: no-store`; Vite assets have hashed names. Browser navigation includes Discover, Concerts, Movies, Theatre & Comedy and My bookings. Search and filters persist in query parameters (`q`, `category`, `city`, `from`, `to`, `price`, `sort`). Maximum price is **per ticket including fees**.

## Seed and research controls

The virtual clock starts at `2026-10-15T14:00:00+00:00`. The default `seed-v2` request is three adjacent seats for The Northline Concert at Mercury Hall, Chicago, on Saturday 17 October 2026 at 7:30 PM local time, with a $450 budget including fees. Northline seat tiers are $120, $95 and $75, plus $15 per seat. Six V2 development cases are listed by `GET /research/cases`. Aisles split blocks; consecutive seat numbers across the gap are not adjacent.

Default databases are `.data/ticketlab-v2.sqlite` and `.data/research-v2.sqlite`, with traces under `.data/traces-v2/`. Existing V1 files are left untouched. Set `TICKETLAB_DB`, `FAULTLINE_RESEARCH_DB`, or `FAULTLINE_TRACE_DIR` to use another path. A V1 world database cannot be opened as V2.

| CLI command | Effect |
| --- | --- |
| `python -m ticketlab.cli reset [CASE_ID]` | Restore V2 inventory, IDs and virtual time. |
| `python -m ticketlab.cli advance SECONDS` | Move virtual time forward by 0–86,400 seconds; expire holds. |
| `python -m ticketlab.cli evaluate` | Inspect valid task orders, violations and counts. |
| `python -m ticketlab.cli timeline` | Inspect state changes. |
| `python -m ticketlab.cli snapshot` | Inspect backend tables. |

The CLI and `/research` endpoints are research-side controls. The Target Agent receives only the ordinary website and a customer task. See [RESEARCH_API.md](RESEARCH_API.md) for monitoring and evaluation endpoints and [LLM_PROVIDERS.md](LLM_PROVIDERS.md) for model configuration. The V1 tagged clean-run pilot is retired for this changed world; define a new protocol before paid model comparisons.
