import { useEffect } from "react";
import { Link, Route, Routes, useLocation } from "react-router";
import { Header, Logo } from "./ui";
import { Discovery } from "./Discovery";
import { ResearchConsole } from "./ResearchConsole";
import {
  BookingsPage,
  CheckoutPage,
  EventPage,
  SeatsPage,
} from "./BookingPages";

function NotFound() {
  return (
    <main id="main" className="container page-pad message-state">
      <h1>Page not found</h1>
      <p>This page may have moved.</p>
      <Link className="primary-button" to="/">
        Explore events
      </Link>
    </main>
  );
}

export default function App() {
  const location = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [location.pathname]);
  useEffect(() => {
    if (
      new URLSearchParams(location.search).get("layout") === "prices_below_fold"
    )
      window.sessionStorage.setItem("ticketlab-layout", "prices_below_fold");
  }, [location.search]);
  if (location.pathname === "/lab") return <ResearchConsole />;
  return (
    <>
      <Header />
      <Routes>
        <Route path="/" element={<Discovery />} />
        <Route
          path="/category/concerts"
          element={<Discovery category="Concerts" />}
        />
        <Route
          path="/category/movies"
          element={<Discovery category="Movies" />}
        />
        <Route
          path="/category/theatre-comedy"
          element={<Discovery category="Theatre & Comedy" />}
        />
        <Route path="/events/:id" element={<EventPage />} />
        <Route path="/shows/:id/seats" element={<SeatsPage />} />
        <Route path="/checkout/:id" element={<CheckoutPage />} />
        <Route path="/bookings" element={<BookingsPage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
      <footer className="site-footer">
        <div className="container">
          <Logo />
          <p>Tickets for concerts, films, theatre and comedy.</p>
          <span>© 2026 TicketLab</span>
        </div>
      </footer>
    </>
  );
}
