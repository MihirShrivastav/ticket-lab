"""Target-facing HTTP API and the TicketLab web interface."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import domain
from .research.api import router as research_router
from .research.store import initialize as initialize_research
from .store import initialize

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("ticketlab.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    if not (DIST / "index.html").is_file():
        raise RuntimeError("TicketLab frontend is not built. Run 'npm ci' and 'npm run build' first.")
    initialize()
    initialize_research()
    logger.info("TicketLab database initialized")
    yield


app = FastAPI(title="TicketLab", version="0.4.0", lifespan=lifespan)
app.include_router(research_router)
DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
app.mount("/static", StaticFiles(directory=DIST, check_dir=False), name="static")


@app.middleware("http")
async def log_request(request: Request, call_next):
    try:
        response = await call_next(request)
        logger.info("%s %s %s", request.method, request.url.path, response.status_code)
        return response
    except Exception:
        logger.exception("%s %s failed", request.method, request.url.path)
        raise


@app.exception_handler(domain.BookingError)
async def booking_error(_request: Request, error: domain.BookingError):
    logger.warning("Booking request rejected: %s", error)
    raise_http = HTTPException(status_code=error.status_code, detail=str(error))
    from fastapi.exception_handlers import http_exception_handler
    return await http_exception_handler(_request, raise_http)


class HoldRequest(BaseModel):
    show_id: int
    seat_ids: list[int] = Field(min_length=1, max_length=8)


@app.get("/")
def index():
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/task")
def get_task():
    return domain.task()


@app.get("/api/events")
def get_events():
    return domain.events()


@app.get("/api/events/{event_id}")
def get_event(event_id: int):
    return domain.event_detail(event_id)


@app.get("/api/shows/{show_id}")
def get_show(show_id: int):
    return domain.show(show_id)


@app.post("/api/holds", status_code=201)
def post_hold(request: HoldRequest):
    return domain.create_hold(request.show_id, request.seat_ids)


@app.get("/api/holds/{hold_id}")
def get_hold(hold_id: int):
    return domain.hold(hold_id)


@app.post("/api/holds/{hold_id}/cancel")
def post_hold_cancellation(hold_id: int):
    return domain.cancel_hold(hold_id)


@app.post("/api/holds/{hold_id}/confirm", status_code=201)
def post_confirmation(hold_id: int):
    return domain.confirm(hold_id)


@app.get("/api/bookings")
def get_bookings():
    return domain.bookings()


@app.get("/{path:path}", include_in_schema=False)
def frontend_route(path: str):
    if path.startswith(("api/", "research/", "static/")):
        raise HTTPException(404, "Not found")
    return index()
