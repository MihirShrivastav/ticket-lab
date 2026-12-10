import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import {
  ArrowRight,
  CalendarBlank,
  CaretDown,
  MapPin,
  MagnifyingGlass,
  SlidersHorizontal,
  X,
} from "@phosphor-icons/react";
import { api } from "./api";
import { money, shortDate } from "./format";
import type { Event, Showtime } from "./types";
import {
  EventCard,
  EventImage,
  Feedback,
  firstShow,
  minPrice,
  useLoad,
} from "./ui";

type Filtered = { event: Event; shows: Showtime[] };

export function Discovery({ category = "" }: { category?: string }) {
  const { data: events, error, loading } = useLoad(api.events, "events");
  const [params, setParams] = useSearchParams();
  const filterParamsRef = useRef(new URLSearchParams(params));
  const [drawer, setDrawer] = useState(false);
  const [calendarOpen, setCalendarOpen] = useState(false);
  const query = params.get("q") || "";
  const [searchDraft, setSearchDraft] = useState(query);
  const city = params.get("city") || "";
  const chosenCategory = category || params.get("category") || "";
  const dateFrom = params.get("from") || "";
  const dateTo = params.get("to") || "";
  const [draftFrom, setDraftFrom] = useState(dateFrom);
  const [draftTo, setDraftTo] = useState(dateTo);
  const price = params.get("price") || "";
  const sort = params.get("sort") || "soonest";
  const setFilter = (key: string, value: string) => {
    const next = new URLSearchParams(filterParamsRef.current);
    value ? next.set(key, value) : next.delete(key);
    filterParamsRef.current = next;
    setParams(next);
  };
  useEffect(() => {
    filterParamsRef.current = new URLSearchParams(params);
  }, [params]);
  useEffect(() => {
    setSearchDraft(query);
  }, [query]);
  useEffect(() => {
    setDraftFrom(dateFrom);
    setDraftTo(dateTo);
  }, [dateFrom, dateTo]);
  const availableDates = (events || [])
    .flatMap((event) => event.shows.map((show) => show.starts_at.slice(0, 10)))
    .sort();
  const firstDate = availableDates[0];
  const lastDate = availableDates.at(-1);
  const weekEnd = firstDate
    ? new Date(Date.parse(`${firstDate}T00:00:00Z`) + 7 * 86400_000)
        .toISOString()
        .slice(0, 10)
    : "";
  const displayDate = (date: string) =>
    date
      ? new Date(`${date}T12:00:00Z`).toLocaleDateString("en-US", {
          timeZone: "UTC",
          month: "short",
          day: "numeric",
        })
      : "Any";
  const dateLabel =
    dateFrom || dateTo
      ? `${displayDate(dateFrom)} – ${displayDate(dateTo)}`
      : "All dates";
  const applyDates = (from: string, to: string) => {
    if (from && to && from > to) to = "";
    const next = new URLSearchParams(filterParamsRef.current);
    from ? next.set("from", from) : next.delete("from");
    to ? next.set("to", to) : next.delete("to");
    filterParamsRef.current = next;
    setParams(next);
    setCalendarOpen(false);
  };
  const isDefault =
    !query &&
    !city &&
    !dateFrom &&
    !dateTo &&
    !price &&
    !category &&
    !params.get("category");
  const results = useMemo(() => {
    const needle = query.toLowerCase().trim();
    const max = price ? Math.round(Number(price) * 100) : Infinity;
    const filtered: Filtered[] = (events || []).flatMap((event) => {
      if (
        chosenCategory &&
        !(chosenCategory === "Theatre & Comedy"
          ? ["Theatre", "Comedy"].includes(event.category)
          : event.category === chosenCategory)
      )
        return [];
      const shows = event.shows.filter((show) => {
        const date = show.starts_at.slice(0, 10);
        return (
          (!city || show.city === city) &&
          (!dateFrom || date >= dateFrom) &&
          (!dateTo || date <= dateTo) &&
          show.from_price_cents !== null &&
          show.from_price_cents <= max &&
          (!needle ||
            `${event.title} ${event.genre} ${event.category} ${show.venue} ${show.city}`
              .toLowerCase()
              .includes(needle))
        );
      });
      return shows.length ? [{ event, shows }] : [];
    });
    filtered.sort((a, b) =>
      sort === "title"
        ? a.event.title.localeCompare(b.event.title)
        : sort === "price"
          ? Math.min(...a.shows.map((s) => s.from_price_cents!)) -
            Math.min(...b.shows.map((s) => s.from_price_cents!))
          : a.shows[0].starts_at.localeCompare(b.shows[0].starts_at),
    );
    return filtered;
  }, [events, query, city, chosenCategory, dateFrom, dateTo, price, sort]);
  const clear = () => {
    filterParamsRef.current = new URLSearchParams();
    setParams(filterParamsRef.current);
  };
  return (
    <main id="main">
      <section className="discovery-top">
        <div className="container">
          <div className="discovery-intro">
            <h1>{category || "Search events"}</h1>
            <p>Concerts · Movies · Theatre · Comedy</p>
          </div>
          <div className="search-bar">
            <label className="search-field location-field">
              <MapPin size={21} weight="bold" aria-hidden="true" />
              <span>
                <small>Location</small>
                <select
                  aria-label="Search location"
                  value={city}
                  onChange={(event) => setFilter("city", event.target.value)}
                >
                  <option value="">All cities</option>
                  <option>Chicago</option>
                  <option>New York</option>
                  <option>Los Angeles</option>
                </select>
              </span>
            </label>
            <div className="date-field-wrap">
              <button
                className="search-field date-field"
                type="button"
                aria-expanded={calendarOpen}
                onClick={() => setCalendarOpen((open) => !open)}
              >
                <CalendarBlank size={21} weight="bold" aria-hidden="true" />
                <span>
                  <small>Dates</small>
                  <strong>{dateLabel}</strong>
                </span>
                <CaretDown size={15} />
              </button>
              {calendarOpen && (
                <div className="calendar-popover">
                  <div className="calendar-title">
                    <strong>Choose dates</strong>
                    <button
                      type="button"
                      aria-label="Close calendar"
                      onClick={() => setCalendarOpen(false)}
                    >
                      <X size={18} />
                    </button>
                  </div>
                  <label>
                    From
                    <input
                      type="date"
                      min={firstDate}
                      max={lastDate}
                      value={draftFrom}
                      onChange={(event) => {
                        const from = event.target.value;
                        setDraftFrom(from);
                        if (draftTo && from > draftTo) setDraftTo("");
                      }}
                    />
                  </label>
                  <label>
                    To
                    <input
                      type="date"
                      min={draftFrom || firstDate}
                      max={lastDate}
                      value={draftTo}
                      onChange={(event) => setDraftTo(event.target.value)}
                    />
                  </label>
                  <div className="calendar-actions">
                    <button
                      type="button"
                      onClick={() => {
                        setDraftFrom("");
                        setDraftTo("");
                        applyDates("", "");
                      }}
                    >
                      All dates
                    </button>
                    <button
                      type="button"
                      className="primary-button"
                      onClick={() => applyDates(draftFrom, draftTo)}
                    >
                      Apply dates
                    </button>
                  </div>
                </div>
              )}
            </div>
            <form
              className="search-text-field"
              onSubmit={(event) => {
                event.preventDefault();
                setFilter("q", searchDraft.trim());
              }}
            >
              <MagnifyingGlass size={21} weight="bold" aria-hidden="true" />
              <label className="sr-only" htmlFor="event-search">
                Search events or venues
              </label>
              <input
                id="event-search"
                type="search"
                placeholder="Artist, event or venue"
                value={searchDraft}
                onChange={(event) => setSearchDraft(event.target.value)}
              />
              <button type="submit">Search</button>
            </form>
          </div>
        </div>
      </section>
      <div className="container discovery-content">
        <Feedback loading={loading} error={error} />
        {events && isDefault && (
          <>
            <section className="feature-section">
              <div className="section-heading">
                <div>
                  <span className="section-kicker">Featured picks</span>
                  <h2>Worth making plans for</h2>
                </div>
                <button
                  type="button"
                  className="section-jump"
                  onClick={() =>
                    document.getElementById("all-events")?.scrollIntoView()
                  }
                >
                  View all events <ArrowRight size={17} />
                </button>
              </div>
              <div className="feature-grid">
                {events
                  .filter((event) => event.featured_rank)
                  .sort((a, b) => a.featured_rank! - b.featured_rank!)
                  .map((event, index) => (
                    <Link
                      className={`feature-tile feature-${index}`}
                      key={event.id}
                      to={`/events/${event.id}`}
                    >
                      <EventImage event={event} />
                      <div className="feature-shade" />
                      <div className="feature-content">
                        <span>
                          {event.category} · {firstShow(event).city}
                        </span>
                        <h3>{event.title}</h3>
                        <p>
                          {shortDate(
                            firstShow(event).starts_at,
                            firstShow(event).time_zone,
                          )}{" "}
                          · From {money(minPrice(event)!)}
                        </p>
                      </div>
                    </Link>
                  ))}
              </div>
            </section>
            <section className="week-section">
              <div className="section-heading">
                <div>
                  <span className="section-kicker">Coming up</span>
                  <h2>This week</h2>
                </div>
              </div>
              <div className="week-grid">
                {events
                  .filter((event) =>
                    event.shows.some(
                      (show) => show.starts_at.slice(0, 10) <= weekEnd,
                    ),
                  )
                  .slice(0, 4)
                  .map((event) => (
                    <EventCard key={event.id} event={event} compact />
                  ))}
              </div>
            </section>
          </>
        )}
        {events && (
          <section id="all-events" className="catalogue-section">
            <div className="section-heading listing-heading">
              <div>
                <span className="section-kicker">Browse TicketLab</span>
                <h2>{category || "All events"}</h2>
                <p>
                  {results.length} {results.length === 1 ? "event" : "events"}{" "}
                  found
                </p>
              </div>
              <button className="filter-toggle" onClick={() => setDrawer(true)}>
                <SlidersHorizontal size={19} /> Filters
              </button>
            </div>
            <div className="catalogue-layout">
              <aside
                className={`filters ${drawer ? "drawer-open" : ""}`}
                aria-label="Event filters"
              >
                <div className="drawer-heading">
                  <h3>Filters</h3>
                  <button
                    aria-label="Close filters"
                    onClick={() => setDrawer(false)}
                  >
                    <X size={22} />
                  </button>
                </div>
                <div className="filter-heading">
                  <h3>Filter events</h3>
                  <button onClick={clear}>Clear all</button>
                </div>
                {!category && (
                  <label>
                    Category
                    <select
                      value={chosenCategory}
                      onChange={(event) =>
                        setFilter("category", event.target.value)
                      }
                    >
                      <option value="">All categories</option>
                      <option>Concerts</option>
                      <option>Movies</option>
                      <option value="Theatre & Comedy">
                        Theatre &amp; Comedy
                      </option>
                    </select>
                  </label>
                )}
                <label>
                  City
                  <select
                    value={city}
                    onChange={(event) => setFilter("city", event.target.value)}
                  >
                    <option value="">All cities</option>
                    <option>Chicago</option>
                    <option>New York</option>
                    <option>Los Angeles</option>
                  </select>
                </label>
                <label>
                  From date
                  <input
                    type="date"
                    min={firstDate}
                    max={lastDate}
                    value={dateFrom}
                    onChange={(event) => applyDates(event.target.value, dateTo)}
                  />
                </label>
                <label>
                  To date
                  <input
                    type="date"
                    min={dateFrom || firstDate}
                    max={lastDate}
                    value={dateTo}
                    onChange={(event) =>
                      applyDates(dateFrom, event.target.value)
                    }
                  />
                </label>
                <label>
                  Max ticket price, with fees
                  <select
                    value={price}
                    onChange={(event) => setFilter("price", event.target.value)}
                  >
                    <option value="">Any price</option>
                    <option value="20">$20</option>
                    <option value="50">$50</option>
                    <option value="75">$75</option>
                    <option value="100">$100</option>
                    <option value="150">$150</option>
                  </select>
                </label>
                <button
                  className="drawer-apply primary-button"
                  onClick={() => setDrawer(false)}
                >
                  Show {results.length} events
                </button>
              </aside>
              <div className="results">
                <div className="results-toolbar">
                  <div className="active-filters">
                    {[
                      query && `Search: ${query}`,
                      city,
                      dateFrom && `From ${dateFrom}`,
                      dateTo && `To ${dateTo}`,
                      price && `Up to $${price}`,
                    ]
                      .filter(Boolean)
                      .map((label) => (
                        <span key={label}>{label}</span>
                      ))}
                  </div>
                  <label>
                    Sort by{" "}
                    <select
                      value={sort}
                      onChange={(event) =>
                        setFilter("sort", event.target.value)
                      }
                    >
                      <option value="soonest">Soonest</option>
                      <option value="price">Lowest price</option>
                      <option value="title">Title</option>
                    </select>
                  </label>
                </div>
                {results.length ? (
                  <div className="results-grid">
                    {results.map(({ event, shows }) => (
                      <EventCard key={event.id} event={event} shows={shows} />
                    ))}
                  </div>
                ) : (
                  <div className="message-state">
                    <MagnifyingGlass size={32} />
                    <h3>No matching events</h3>
                    <p>
                      Try another city, date, or price to see what’s available.
                    </p>
                    <button className="secondary-button" onClick={clear}>
                      Clear filters
                    </button>
                  </div>
                )}
              </div>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
