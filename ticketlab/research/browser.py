"""Screenshot-only browser tools available to the Target Agent."""

import os
import logging
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from ticketlab.store import advance

from .schemas import TargetAction


logger = logging.getLogger("ticketlab.browser")
DEFAULT_VIEWPORT = {"width": 1024, "height": 768}


def browser_visible() -> bool:
    """Read the local debugging mode; normal research runs stay headless."""
    value = os.getenv("FAULTLINE_BROWSER_VISIBLE", "0").strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    if value in ("0", "false", "no", "off"):
        return False
    raise ValueError("FAULTLINE_BROWSER_VISIBLE must be true/false or 1/0")


class BrowserSession:
    def __init__(self, base_url: str, *, width: int = DEFAULT_VIEWPORT["width"],
                 height: int = DEFAULT_VIEWPORT["height"], headless: bool | None = None):
        self.base_url = base_url.rstrip("/")
        self.width = width
        self.height = height
        self.headless = not browser_visible() if headless is None else headless
        self.console_messages: list[dict] = []

    def __enter__(self):
        self._playwright = sync_playwright().start()
        try:
            channel = os.getenv("FAULTLINE_BROWSER_CHANNEL")
            launch_options = {"headless": self.headless}
            if channel:
                launch_options["channel"] = channel
            logger.info("Launching %s browser in %s mode", channel or "Playwright Chromium",
                        "headless" if self.headless else "visible")
            self.browser = self._playwright.chromium.launch(**launch_options)
            self.context = self.browser.new_context(viewport={"width": self.width, "height": self.height})
            allowed = urlsplit(self.base_url).netloc
            self.context.route("**/*", lambda route: route.continue_() if urlsplit(route.request.url).netloc == allowed else route.abort())
            self.page = self.context.new_page()
            self.page.on("console", lambda message: self.console_messages.append({"type": message.type, "text": message.text}))
            return self
        except Exception:
            self._playwright.stop()
            raise

    def __exit__(self, *_exc):
        self.context.close()
        self.browser.close()
        self._playwright.stop()

    def open(self, layout: str | None = None):
        url = self.base_url + ("/?layout=prices_below_fold" if layout == "prices_below_fold" else "/")
        self.page.goto(url, wait_until="networkidle", timeout=15000)

    def screenshot(self) -> bytes:
        return self.page.screenshot(type="png", animations="disabled")

    def act(self, action: TargetAction):
        if action.action in ("click", "type"):
            if not 0 <= action.x < self.width or not 0 <= action.y < self.height:
                raise ValueError("coordinates are outside the viewport")
            self.page.mouse.click(action.x, action.y)
            if action.action == "type":
                self.page.keyboard.type(action.text, delay=10)
        elif action.action == "scroll":
            self.page.mouse.wheel(0, action.dy)
        elif action.action == "wait":
            advance(action.seconds)
        if action.action != "finish":
            self.page.wait_for_timeout(250)
