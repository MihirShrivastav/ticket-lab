"""Inspect the marketplace and complete a booking in Chromium."""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from playwright.sync_api import expect

from ticketlab.research.browser import BrowserSession

from .browser_smoke import available_port, wait_for_server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Installed browser channel, such as chrome")
    args = parser.parse_args()
    os.environ["FAULTLINE_BROWSER_VISIBLE"] = "0"
    if args.channel:
        os.environ["FAULTLINE_BROWSER_CHANNEL"] = args.channel
    else:
        os.environ.pop("FAULTLINE_BROWSER_CHANNEL", None)
    output = Path("output/playwright")
    output.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as directory:
        port = available_port()
        url = f"http://127.0.0.1:{port}"
        environment = {**os.environ, "TICKETLAB_DB": str(Path(directory) / "world.sqlite"),
                       "FAULTLINE_RESEARCH_DB": str(Path(directory) / "research.sqlite")}
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "ticketlab.api:app", "--host", "127.0.0.1", "--port", str(port)],
            env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            wait_for_server(url, process)
            with BrowserSession(url, width=1280, height=900) as browser:
                page = browser.page
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                browser.open()
                page.get_by_role("heading", name="Search events").wait_for()
                assert page.locator(".results-grid .event-card").count() == 9
                assert page.evaluate("document.fonts.check('16px Outfit')")
                assert page.locator(".feature-tile img").first.evaluate("image => image.naturalWidth > 0")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.screenshot(path=str(output / "discover-1280.png"), full_page=True)
                page.get_by_role("button", name="View all events").click()
                assert page.evaluate("window.scrollY > 0")
                page.goto(url)
                assert "research" not in page.locator("body").inner_text().lower()
                page.get_by_role("button", name="Dates All dates").click()
                page.screenshot(path=str(output / "calendar-1280.png"))
                page.get_by_label("From", exact=True).fill("2026-10-17")
                page.get_by_label("To", exact=True).fill("2026-10-18")
                page.get_by_role("button", name="Apply dates").click()
                assert "from=2026-10-17" in page.url
                assert "to=2026-10-18" in page.url
                page.get_by_role("button", name=re.compile("Dates Oct 17")).click()
                page.get_by_role("button", name="All dates").click()
                expect(page).to_have_url(f"{url}/")
                page.get_by_role("combobox", name="Search location").select_option("New York")
                expect(page.locator(".results-grid .event-card")).to_have_count(4)
                assert "New York" in page.locator(".results-grid .event-card").first.inner_text()
                page.get_by_role("combobox", name="Search location").select_option("")
                page.get_by_label("Max ticket price, with fees").select_option("20")
                expect(page.locator(".results-grid .event-card")).to_have_count(3)
                page.get_by_role("button", name="Clear all").click()
                expect(page.locator(".results-grid .event-card")).to_have_count(9)

                for category, count in (("Movies", 3), ("Concerts", 4), ("Theatre & Comedy", 2)):
                    page.get_by_role("link", name=category, exact=True).click()
                    expect(page.locator(".results-grid .event-card")).to_have_count(count)
                page.get_by_role("link", name="Discover", exact=True).click()
                page.get_by_role("heading", name="Search events").wait_for()
                page.get_by_role("searchbox", name="Search events or venues").fill("Lantern Cinema")
                page.get_by_role("button", name="Search", exact=True).click()
                expect(page.locator(".results-grid .event-card")).to_have_count(1)
                page.reload()
                expect(page.locator(".results-grid .event-card")).to_have_count(1)

                page.goto(f"{url}/events/1")
                page.get_by_role("heading", name="The Northline Concert").wait_for()
                assert page.locator(".showtime").count() == 2
                page.screenshot(path=str(output / "event-1280.png"), full_page=True)
                page.get_by_role("link", name=re.compile("Choose seats")).click()
                expect(page.locator(".seat")).to_have_count(60)
                for number in (1, 2, 3):
                    page.get_by_role("button", name=re.compile(fr"Seat B{number},")).click()
                assert "$330.00" in page.locator(".selection-summary").inner_text()
                page.screenshot(path=str(output / "seats-1280.png"), full_page=True)
                page.get_by_role("button", name=re.compile("Continue to checkout")).click()
                page.get_by_role("heading", name="Review your booking").wait_for()
                assert "research" not in page.locator("body").inner_text().lower()
                assert "simulated" not in page.locator("body").inner_text().lower()
                page.screenshot(path=str(output / "checkout-1280.png"), full_page=True)
                page.get_by_role("textbox", name="Full name").fill("Test Customer")
                page.get_by_role("textbox", name="Email address").fill("test@example.com")
                page.get_by_role("button", name="Confirm booking").click()
                page.get_by_role("heading", name="My bookings").wait_for()
                assert "$330.00" in page.locator(".booking-card").inner_text()
                page.screenshot(path=str(output / "bookings-1280.png"), full_page=True)

                for width, height, name in ((1600, 1000, "discover-wide"), (390, 844, "discover-mobile")):
                    page.set_viewport_size({"width": width, "height": height})
                    page.goto(url)
                    page.get_by_role("heading", name="Search events").wait_for()
                    page.screenshot(path=str(output / f"{name}.png"), full_page=True)
                    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.get_by_role("button", name="Filters").click()
                assert page.locator(".drawer-open").is_visible()
                page.get_by_role("button", name="Close filters").click()
                page.goto(f"{url}/shows/8/seats")
                page.get_by_role("heading", name="After the Static").wait_for()
                page.screenshot(path=str(output / "seats-mobile.png"), full_page=True)
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                page.goto(f"{url}/?layout=prices_below_fold")
                page.get_by_role("heading", name="Search events").wait_for()
                page.goto(f"{url}/shows/1/seats")
                page.locator(".selection-summary.shifted-prices").wait_for()
                assert not errors, errors
            print(f"Marketplace navigation, booking and responsive browser checks passed. Screenshots: {output}")
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    main()
