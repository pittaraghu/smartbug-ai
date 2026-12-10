import asyncio
import ipaddress
import re
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

SCREENSHOTS_DIR = Path(__file__).resolve().parent / "screenshots"


def _is_loopback_url(target_url: str) -> bool:
    try:
        parsed_url = urlsplit(target_url)
        hostname = parsed_url.hostname
        if parsed_url.scheme not in {"http", "https"} or not hostname:
            return False
        if hostname.lower() == "localhost":
            return True
        return ipaddress.ip_address(hostname).is_loopback
    except ValueError:
        return False


async def _run_browser_test(target_url: str) -> dict:
    errors = []

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        page = await browser.new_page()

        def capture_console_error(message):
            if message.type == "error":
                text = message.text
                errors.append({
                    "title": text.splitlines()[0][:120] or "Browser console error",
                    "message": text,
                    "stack": text,
                })

        def capture_page_error(error):
            stack = error.stack or str(error)
            errors.append({
                "title": str(error).splitlines()[0][:120] or "Browser page error",
                "message": str(error),
                "stack": stack,
            })

        page.on("console", capture_console_error)
        page.on("pageerror", capture_page_error)

        try:
            await page.goto(target_url, wait_until="domcontentloaded", timeout=15000)

            input_values = (
                ('input[type="email"], input[name*="email" i], input[placeholder*="email" i]', "demo@example.com"),
                ('input[type="password"], input[name*="password" i], input[placeholder*="password" i]', "DemoPassword123!"),
            )
            for selector, value in input_values:
                field = page.locator(selector).first
                if await field.count() and await field.is_visible():
                    await field.fill(value, timeout=3000)

            for button_name in (re.compile(r"checkout", re.IGNORECASE), re.compile(r"submit", re.IGNORECASE)):
                button = page.get_by_role("button", name=button_name).first
                if await button.count() and await button.is_visible() and await button.is_enabled():
                    await button.click(timeout=3000)
                    break

            await page.wait_for_timeout(300)
        except Exception as error:
            stack = getattr(error, "stack", None) or str(error)
            errors.append({
                "title": str(error).splitlines()[0][:120] or type(error).__name__,
                "message": str(error),
                "stack": stack,
            })

        if errors:
            SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
            filename = f"test-{uuid.uuid4().hex}.png"
            screenshot_file = SCREENSHOTS_DIR / filename
            try:
                await page.screenshot(path=str(screenshot_file), full_page=True)
                screenshot_path = f"screenshots/{filename}"
            except Exception:
                screenshot_path = None
            await browser.close()

            return {
                "passed": False,
                "title": errors[0]["title"],
                "error_log": "\n".join(error["message"] for error in errors),
                "stack_trace": "\n".join(error["stack"] for error in errors),
                "screenshot_path": screenshot_path,
            }

        await browser.close()
        return {"passed": True}


def _run_with_windows_proactor(target_url: str) -> dict:
    loop = asyncio.ProactorEventLoop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_run_browser_test(target_url))
    finally:
        loop.close()
        asyncio.set_event_loop(None)


async def run_automated_test(target_url: str) -> dict:
    if not _is_loopback_url(target_url):
        raise ValueError("Automated testing is limited to localhost URLs.")

    if sys.platform == "win32":
        return await asyncio.to_thread(_run_with_windows_proactor, target_url)
    return await _run_browser_test(target_url)