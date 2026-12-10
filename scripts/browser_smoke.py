"""Exercise the real TicketLab browser wrapper with Playwright's bundled Chromium."""

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

from ticketlab.research.browser import BrowserSession
from ticketlab.research.schemas import TargetAction


def available_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def wait_for_server(url: str, process: subprocess.Popen) -> None:
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"TicketLab exited before startup: {process.returncode}")
        try:
            if httpx.get(url, timeout=1).status_code == 200:
                return
        except httpx.RequestError:
            pass
        time.sleep(0.2)
    raise RuntimeError("TicketLab did not start within 20 seconds")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", help="Use an installed browser channel for a local fallback check")
    parser.add_argument("--visible", action="store_true", help="Show the browser window during the smoke check")
    args = parser.parse_args()
    if args.channel:
        os.environ["FAULTLINE_BROWSER_CHANNEL"] = args.channel
    else:
        # A channel override would hide a missing Playwright-managed browser.
        os.environ.pop("FAULTLINE_BROWSER_CHANNEL", None)
    if args.visible:
        os.environ["FAULTLINE_BROWSER_VISIBLE"] = "1"
    else:
        os.environ.pop("FAULTLINE_BROWSER_VISIBLE", None)
    with tempfile.TemporaryDirectory() as directory:
        port = available_port()
        url = f"http://127.0.0.1:{port}"
        environment = {**os.environ, "TICKETLAB_DB": str(Path(directory) / "world.sqlite")}
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "ticketlab.api:app", "--host", "127.0.0.1", "--port", str(port)],
            env=environment, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
        )
        try:
            wait_for_server(url, process)
            with BrowserSession(url) as browser:
                browser.open()
                assert len(browser.screenshot()) > 1_000
                choose = browser.page.get_by_role("link", name="The Northline Concert").first
                choose.wait_for(state="visible")
                box = choose.bounding_box()
                assert box is not None
                browser.act(TargetAction(action="click", x=int(box["x"] + box["width"] / 2),
                                         y=int(box["y"] + box["height"] / 2)))
                browser.page.get_by_role("heading", name="The Northline Concert").wait_for(state="visible")
                assert len(browser.screenshot()) > 1_000
            source = f"Browser channel {args.channel}" if args.channel else "Bundled Chromium"
            mode = "visible" if args.visible else "headless"
            print(f"{source} opened TicketLab in {mode} mode, captured screenshots, and completed a browser action.")
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


if __name__ == "__main__":
    main()
