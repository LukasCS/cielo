"""Take the screenshots in shots/ from the Pages page (1280x800, Chromium through Playwright).

    python -m http.server 8790 --directory site &
    python tools/shots.py http://localhost:8790/
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "shots"


def main(url: str) -> None:
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1280, "height": 800})
        page.goto(url)
        page.wait_for_selector(".cell")
        page.screenshot(path=str(OUT / "01-forecast-from-recorded-run.png"))
        page.locator("#play").scroll_into_view_if_needed()
        page.click("#play")
        page.wait_for_timeout(12000)
        page.locator("#events").evaluate("e => e.parentElement.scrollIntoView()")
        page.screenshot(path=str(OUT / "02-replay-of-the-run.png"))
        page.fill("#date", "2027-01-08")
        page.locator("#cloud").fill("5")
        page.locator("#result").evaluate("e => e.parentElement.scrollIntoView()")
        page.wait_for_timeout(300)
        page.screenshot(path=str(OUT / "03-new-moon-night-computed-in-the-tab.png"))
        page.locator("#model").evaluate("e => e.parentElement.scrollIntoView()")
        page.screenshot(path=str(OUT / "04-model-and-architecture.png"))
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.reload()
        page.wait_for_selector(".cell")
        b.close()
        if errors:
            raise SystemExit(f"page errors: {errors}")
    print(f"wrote 4 screenshots to {OUT}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8790/")
