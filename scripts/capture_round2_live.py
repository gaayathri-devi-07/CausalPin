"""Capture public judge-visible screens for the Round 2 presentation and video."""

from pathlib import Path

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "demo"
BASE = "https://causalpin.vercel.app"


def capture(page, name: str, url: str, wait: int = 1800) -> None:
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    if "case-" in name:
        page.get_by_text("Synthetic operational data.", exact=False).first.wait_for(timeout=30000)
    page.wait_for_timeout(wait)
    page.screenshot(path=str(OUT / name), full_page=False)
    print(name, page.url, page.title())


with sync_playwright() as playwright:
    chrome = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
    launch_args = {"executable_path": str(chrome)} if chrome.exists() else {}
    browser = playwright.chromium.launch(headless=True, args=["--disable-gpu"], **launch_args)
    context = browser.new_context(viewport={"width": 1440, "height": 810}, device_scale_factor=1)
    page = context.new_page()
    capture(page, "round2-live-landing.png", BASE)
    capture(page, "round2-live-entry.png", BASE + "/login")
    for attempt in range(3):
        page.get_by_role("button", name="Explore as a judge").click()
        try:
            page.wait_for_url("**/dashboard**", wait_until="domcontentloaded", timeout=25000)
            break
        except Exception:
            print("judge entry retry", attempt + 1, page.locator("body").inner_text()[-350:])
            page.reload(wait_until="domcontentloaded")
    else:
        raise RuntimeError("Judge entry unavailable after three attempts")
    page.wait_for_timeout(3000)
    page.screenshot(path=str(OUT / "round2-live-dashboard.png"), full_page=False)
    print("dashboard", page.url)
    links = page.locator('a[href*="/investigations/"]')
    print("case links", links.count())
    hrefs = [links.nth(i).get_attribute("href") for i in range(min(links.count(), 12))]
    print("hrefs", hrefs)
    case_numbers = {
        "partial-telemetry": 1,
        "coldchain-gap": 2,
        "carrier-quota": 3,
        "schema-drift": 4,
    }
    seen = set()
    for href in dict.fromkeys(hrefs):
        if not href:
            continue
        page.goto(BASE + href, wait_until="domcontentloaded", timeout=60000)
        try:
            page.get_by_text("Synthetic operational data.", exact=False).first.wait_for(timeout=15000)
        except Exception:
            continue  # The optional practice replay is not part of this dataset.
        body = page.locator("body").inner_text().lower()
        case = next((key for key in case_numbers if f"investigation / {key}" in body), None)
        if case is None:
            continue
        page.wait_for_timeout(600)
        number = case_numbers[case]
        page.screenshot(path=str(OUT / f"round2-live-case-{number}.png"), full_page=False)
        print("case", case, page.url)
        seen.add(case)
        if case == "schema-drift":
            page.evaluate("window.scrollTo(0, 650)")
            page.wait_for_timeout(400)
            page.screenshot(path=str(OUT / "round2-live-case-4-section-1.png"))
        if len(seen) == len(case_numbers):
            break
    browser.close()
