import React, { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import {
  ArrowLeft,
  ArrowRight,
  CalendarBlank,
  CheckCircle,
  MapPin,
  Ticket,
} from "@phosphor-icons/react";
import { api } from "./api";
import { money, showDate } from "./format";
import type { Booking } from "./types";
import { Feedback, useLoad } from "./ui";

export function EventPage() {
  const { id } = useParams();
  const {
    data: event,
    loading,
    error,
  } = useLoad(() => api.event(Number(id)), `event-${id}`);
  const [selected, setSelected] = useState<number | null>(null);
  if (!event)
    return (
      <main id="main" className="container page-pad">
        <Feedback loading={loading} error={error} />
      </main>
    );
  const active =
    event.shows.find((show) => show.id === selected) || event.shows[0];
  return (
    <main id="main" className="event-page">
      <div className="container">
        <Link className="back-link" to="/">
          <ArrowLeft size={18} /> Back to events
        </Link>
        <div className="event-hero">
          <img src={event.artwork_url} alt={`${event.category} atmosphere`} />
          <div className="event-hero-copy">
            <span className="eyebrow light">
              {event.category} · {event.genre}
            </span>
            <h1>{event.title}</h1>
            <p>{event.description}</p>
            <div className="event-meta">
              <span>
                <MapPin size={18} /> {active.venue}, {active.city}
              </span>
              <span>
                <CalendarBlank size={18} /> {event.shows.length}{" "}
                {event.shows.length === 1 ? "showtime" : "showtimes"} available
              </span>
              {event.runtime_minutes && (
                <span>{event.runtime_minutes} min</span>
              )}
            </div>
          </div>
        </div>
        <div className="event-detail-grid">
          <div>
            <span className="section-kicker">Plan your visit</span>
            <h2>Choose a date and time</h2>
            <p className="support-text">
              Select a showtime to see available seats and prices.
            </p>
            <div className="showtime-list">
              {event.shows.map((show) => (
                <button
                  key={show.id}
                  className={
                    show.id === active.id ? "showtime selected" : "showtime"
                  }
                  onClick={() => setSelected(show.id)}
                >
                  <span className="showtime-date">
                    {showDate(show.starts_at, show.time_zone, {
                      hour: undefined,
                      minute: undefined,
                    })}
                  </span>
                  <span>
                    {showDate(show.starts_at, show.time_zone, {
                      weekday: undefined,
                      month: undefined,
                      day: undefined,
                    })}
                  </span>
                  <span>
                    {show.city} · {show.venue}
                  </span>
                  <strong>
                    {show.from_price_cents === null
                      ? "Sold out"
                      : `From ${money(show.from_price_cents)}`}
                  </strong>
                </button>
              ))}
            </div>
          </div>
          <aside className="event-purchase">
            <h3>Your show</h3>
            <p className="purchase-title">{event.title}</p>
            <p>
              <CalendarBlank size={17} />{" "}
              {showDate(active.starts_at, active.time_zone)}
            </p>
            <p>
              <MapPin size={17} /> {active.venue}, {active.city}
            </p>
            <div className="purchase-divider" />
            <span>Tickets from</span>
            <strong>
              {active.from_price_cents === null
                ? "Sold out"
                : money(active.from_price_cents)}
            </strong>
            <small>Per ticket, including fees</small>
            <Link
              className={`primary-button ${active.available_count === 0 ? "disabled-link" : ""}`}
              to={`/shows/${active.id}/seats`}
            >
              Choose seats <ArrowRight size={18} />
            </Link>
          </aside>
        </div>
      </div>
    </main>
  );
}

export function SeatsPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const {
    data: show,
    loading,
    error,
  } = useLoad(() => api.show(Number(id)), `show-${id}`);
  const [chosen, setChosen] = useState<number[]>([]);
  const [busy, setBusy] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const shiftedPrices =
    window.sessionStorage.getItem("ticketlab-layout") === "prices_below_fold";
  if (!show)
    return (
      <main id="main" className="container page-pad">
        <Feedback loading={loading} error={error} />
      </main>
    );
  const rows = [...new Set(show.seats.map((seat) => seat.row_label))];
  const seats = show.seats.filter((seat) => chosen.includes(seat.id));
  const total = seats.reduce(
    (sum, seat) => sum + seat.price_cents + show.fee_per_seat_cents,
    0,
  );
  const toggle = (seatId: number) =>
    setChosen((current) =>
      current.includes(seatId)
        ? current.filter((id) => id !== seatId)
        : current.length < 8
          ? [...current, seatId]
          : current,
    );
  const continueToCheckout = async () => {
    setBusy(true);
    setSubmitError("");
    try {
      const hold = await api.hold(show.id, chosen);
      navigate(`/checkout/${hold.hold_id}`);
    } catch (reason) {
      setSubmitError(String((reason as Error).message));
    } finally {
      setBusy(false);
    }
  };
  return (
    <main id="main" className="container seats-page">
      <Link className="back-link" to={`/events/${show.event_id}`}>
        <ArrowLeft size={18} /> Back to event
      </Link>
      <div className="seat-heading">
        <div>
          <span className="eyebrow">Select your seats</span>
          <h1>{show.title}</h1>
          <p>
            {showDate(show.starts_at, show.time_zone)} · {show.venue},{" "}
            {show.city}
          </p>
        </div>
        <img src={show.artwork_url} alt="" />
      </div>
      <div className="seats-layout">
        <section className="seat-panel">
          <div className="stage">{show.stage_label}</div>
          <div className="seat-map" role="group" aria-label="Seat map">
            {rows.map((row) => (
              <div className="seat-row" key={row}>
                <span className="row-label">{row}</span>
                {show.seats
                  .filter((seat) => seat.row_label === row)
                  .map((seat, index) => (
                    <button
                      key={seat.id}
                      type="button"
                      title={`${row}${seat.number}: ${money(seat.price_cents + show.fee_per_seat_cents)} including fees, ${seat.visible_status}`}
                      aria-label={`Seat ${row}${seat.number}, ${money(seat.price_cents + show.fee_per_seat_cents)}, ${seat.visible_status}`}
                      aria-pressed={chosen.includes(seat.id)}
                      disabled={seat.visible_status !== "available"}
                      className={`seat ${seat.visible_status} ${chosen.includes(seat.id) ? "chosen" : ""} ${index === show.seats.filter((s) => s.row_label === row && s.block === 1).length ? "after-aisle" : ""}`}
                      onClick={() => toggle(seat.id)}
                    >
                      {seat.number}
                    </button>
                  ))}
                <span className="row-label">{row}</span>
              </div>
            ))}
          </div>
          <div className="seat-legend">
            <span>
              <i className="legend-available" /> Available
            </span>
            <span>
              <i className="legend-chosen" /> Selected
            </span>
            <span>
              <i className="legend-unavailable" /> Unavailable or held
            </span>
          </div>
          <p className="aisle-note">
            The gap in each row is an aisle. Seats on opposite sides are not
            adjacent.
          </p>
        </section>
        <aside
          className={`selection-summary ${shiftedPrices ? "shifted-prices" : ""}`}
        >
          <h2>Your seats</h2>
          {seats.length ? (
            <>
              <div className="selected-seats">
                {seats.map((seat) => (
                  <span key={seat.id}>
                    {seat.row_label}
                    {seat.number}
                  </span>
                ))}
              </div>
              <div className="summary-line">
                <span>Tickets ({seats.length})</span>
                <span>
                  {money(
                    seats.reduce((sum, seat) => sum + seat.price_cents, 0),
                  )}
                </span>
              </div>
              <div className="summary-line">
                <span>Fees</span>
                <span>{money(show.fee_per_seat_cents * seats.length)}</span>
              </div>
              <div className="summary-line total">
                <span>Total</span>
                <strong>{money(total)}</strong>
              </div>
            </>
          ) : (
            <p className="support-text">
              Choose seats from the map to see your total.
            </p>
          )}
          <small>
            Prices shown in USD. Your seats are held for five minutes during
            checkout.
          </small>
          {submitError && (
            <p className="inline-error" role="alert">
              {submitError}
            </p>
          )}
          <button
            className="primary-button"
            disabled={!seats.length || busy}
            onClick={continueToCheckout}
          >
            {busy ? "Holding seats…" : "Continue to checkout"}{" "}
            <ArrowRight size={18} />
          </button>
        </aside>
      </div>
    </main>
  );
}

export function CheckoutPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const {
    data: hold,
    loading,
    error,
  } = useLoad(() => api.getHold(Number(id)), `hold-${id}`);
  const { data: show } = useLoad(
    () => (hold ? api.show(hold.show_id) : Promise.resolve(null)),
    `checkout-show-${hold?.show_id}`,
  );
  const [busy, setBusy] = useState(false);
  const [submitError, setSubmitError] = useState("");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  if (!hold)
    return (
      <main id="main" className="container page-pad">
        <Feedback loading={loading} error={error} />
      </main>
    );
  const cancelled = hold.status !== "active";
  const confirm = async (form: React.FormEvent) => {
    form.preventDefault();
    setBusy(true);
    setSubmitError("");
    try {
      const result = await api.confirm(hold.id);
      navigate(`/bookings?confirmed=${result.order_id}`);
    } catch (reason) {
      setSubmitError(String((reason as Error).message));
    } finally {
      setBusy(false);
    }
  };
  const goBack = async () => {
    await api.cancelHold(hold.id).catch(() => null);
    navigate(`/shows/${hold.show_id}/seats`);
  };
  return (
    <main id="main" className="container checkout-page">
      <button className="back-link" onClick={goBack}>
        <ArrowLeft size={18} /> Change seats
      </button>
      <div className="checkout-head">
        <span className="eyebrow">Nearly there</span>
        <h1>Review your booking</h1>
        <p>
          Your seats are reserved until{" "}
          {new Date(hold.expires_at).toLocaleTimeString("en-US", {
            hour: "numeric",
            minute: "2-digit",
          })}
          .
        </p>
      </div>
      <div className="checkout-layout">
        <form className="checkout-form" onSubmit={confirm}>
          <h2>Contact details</h2>
          <p>Enter your contact details to continue.</p>
          <label>
            Full name
            <input
              required
              autoComplete="name"
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Your name"
            />
          </label>
          <label>
            Email address
            <input
              required
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
            />
          </label>
          {cancelled && (
            <p className="inline-error" role="alert">
              This seat hold is {hold.status}. Choose seats again to continue.
            </p>
          )}
          {submitError && (
            <p className="inline-error" role="alert">
              {submitError}
            </p>
          )}
          <button className="primary-button" disabled={cancelled || busy}>
            {busy ? "Confirming…" : "Confirm booking"} <ArrowRight size={18} />
          </button>
        </form>
        <aside className="checkout-summary">
          <h2>Order summary</h2>
          <h3>{show?.title || "Your event"}</h3>
          {show && (
            <p>
              {showDate(show.starts_at, show.time_zone)}
              <br />
              {show.venue}, {show.city}
            </p>
          )}
          <div className="selected-seats">
            {hold.seats.map((seat) => (
              <span key={seat.id}>
                {seat.row_label}
                {seat.number}
              </span>
            ))}
          </div>
          <div className="summary-line">
            <span>Tickets</span>
            <span>{money(hold.subtotal_cents)}</span>
          </div>
          <div className="summary-line">
            <span>Fees</span>
            <span>{money(hold.fees_cents)}</span>
          </div>
          <div className="summary-line total">
            <span>Total USD</span>
            <strong>{money(hold.total_cents)}</strong>
          </div>
        </aside>
      </div>
    </main>
  );
}

export function BookingsPage() {
  const {
    data: bookings,
    loading,
    error,
  } = useLoad<Booking[]>(api.bookings, "bookings");
  const [params] = useSearchParams();
  return (
    <main id="main" className="container bookings-page">
      <span className="eyebrow">Your tickets</span>
      <h1>My bookings</h1>
      {params.get("confirmed") && (
        <div className="success-banner">
          <CheckCircle size={22} /> Booking confirmed. Your tickets are listed
          below.
        </div>
      )}
      <Feedback loading={loading} error={error} />
      {bookings &&
        (bookings.length ? (
          <div className="booking-list">
            {bookings.map((booking) => (
              <article className="booking-card" key={booking.id}>
                <img src={booking.artwork_url} alt="" />
                <div>
                  <span className="booking-confirmed">
                    <CheckCircle size={16} /> Confirmed · Order #{booking.id}
                  </span>
                  <h2>{booking.title}</h2>
                  <p>
                    {showDate(booking.starts_at, booking.time_zone)} ·{" "}
                    {booking.venue}, {booking.city}
                  </p>
                  <p>
                    Seats{" "}
                    {booking.seats
                      .map((seat) => `${seat.row_label}${seat.number}`)
                      .join(", ")}
                  </p>
                </div>
                <strong>{money(booking.total_cents)}</strong>
              </article>
            ))}
          </div>
        ) : (
          <div className="message-state">
            <Ticket size={38} />
            <h2>No bookings yet</h2>
            <p>Find a show you love and your tickets will appear here.</p>
            <Link className="primary-button" to="/">
              Explore events <ArrowRight size={18} />
            </Link>
          </div>
        ))}
    </main>
  );
}
