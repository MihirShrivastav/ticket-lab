import { useEffect, useState } from "react";
import {
  Link,
  NavLink,
  useLocation,
  useNavigate,
  useSearchParams,
} from "react-router";
import { ArrowRight, CaretDown, MapPin, Ticket } from "@phosphor-icons/react";
import { money, shortDate } from "./format";
import type { Event, Showtime } from "./types";

export function useLoad<T>(loader: () => Promise<T>, key: string) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    loader()
      .then((value) => {
        if (active) setData(value);
      })
      .catch((reason) => {
        if (active) setError(String(reason.message || reason));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [key]); // The route key is the reload boundary.
  return { data, error, loading, setData };
}

export function Logo() {
  return (
    <Link to="/" className="brand" aria-label="TicketLab home">
      <img src="/static/media/ticketlab-mark.svg" alt="" />
      <span>TicketLab</span>
    </Link>
  );
}

export function Header() {
  const [params] = useSearchParams();
  const city = params.get("city") || "";
  const navigate = useNavigate();
  const location = useLocation();
  const changeCity = (value: string) => {
    const next = new URLSearchParams(location.search);
    value ? next.set("city", value) : next.delete("city");
    navigate(`/${next.size ? `?${next}` : ""}`);
  };
  return (
    <>
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="site-header">
        <div className="header-inner">
          <Logo />
          <nav className="main-nav" aria-label="Main navigation">
            <NavLink to="/" end>
              Discover
            </NavLink>
            <NavLink to="/category/concerts">Concerts</NavLink>
            <NavLink to="/category/movies">Movies</NavLink>
            <NavLink to="/category/theatre-comedy">
              Theatre &amp; Comedy
            </NavLink>
          </nav>
          <div className="header-actions">
            <label className="city-select">
              <MapPin size={19} weight="bold" aria-hidden="true" />
              <span className="sr-only">Choose city</span>
              <select
                value={city}
                onChange={(event) => changeCity(event.target.value)}
              >
                <option value="">All cities</option>
                <option>Chicago</option>
                <option>New York</option>
                <option>Los Angeles</option>
              </select>
              <CaretDown size={14} />
            </label>
            <Link className="bookings-link" to="/bookings">
              <Ticket size={19} weight="bold" />
              <span>My bookings</span>
            </Link>
          </div>
        </div>
      </header>
    </>
  );
}

export function Feedback({
  loading,
  error,
  retry,
}: {
  loading: boolean;
  error: string;
  retry?: () => void;
}) {
  if (loading)
    return (
      <div className="skeleton-layout" aria-label="Loading events">
        <div className="skeleton wide" />
        <div className="skeleton" />
        <div className="skeleton" />
      </div>
    );
  if (error)
    return (
      <div className="message-state">
        <h2>We could not load this page</h2>
        <p>{error}</p>
        {retry && (
          <button className="primary-button" onClick={retry}>
            Try again
          </button>
        )}
      </div>
    );
  return null;
}

export function EventImage({
  event,
  className = "",
}: {
  event: Event;
  className?: string;
}) {
  return (
    <img
      className={className}
      src={event.artwork_url}
      alt={`${event.category} atmosphere for ${event.title}`}
    />
  );
}

export function minPrice(event: Event, shows = event.shows) {
  const prices = shows
    .map((show) => show.from_price_cents)
    .filter((price): price is number => price !== null);
  return prices.length ? Math.min(...prices) : null;
}

export function firstShow(event: Event) {
  return event.shows[0];
}

export function EventCard({
  event,
  compact = false,
  shows = event.shows,
}: {
  event: Event;
  compact?: boolean;
  shows?: Showtime[];
}) {
  const show = shows[0];
  const price = minPrice(event, shows);
  return (
    <Link
      to={`/events/${event.id}`}
      className={`event-card ${compact ? "compact-card" : ""}`}
    >
      <div className="card-image">
        <EventImage event={event} />
        <span className="image-label">{event.category}</span>
      </div>
      <div className="card-copy">
        <div className="card-date">
          {shortDate(show.starts_at, show.time_zone)} · {show.city}
        </div>
        <h3>{event.title}</h3>
        <p>
          {event.genre} · {show.venue}
        </p>
        <div className="card-bottom">
          <span>{price === null ? "Sold out" : `From ${money(price)}`}</span>
          <ArrowRight size={18} weight="bold" />
        </div>
      </div>
    </Link>
  );
}
