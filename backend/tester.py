import asyncio
import ipaddress
import re
import sys
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from playwright.async_api import async_playwright

SCREENSHOTS_DIR = Path(__file__).resolve().parent / "screenshots"


async def _is_visible(locator) -> bool:
    return await locator.count() > 0 and await locator.is_visible()


async def _find_visible_button(container, name_pattern: re.Pattern) -> object | None:
    button = container.get_by_role("button", name=name_pattern).first
    if await _is_visible(button) and await button.is_enabled():
        return button

    submit = container.locator("button[type='submit'], input[type='submit']").first
    if await _is_visible(submit) and await submit.is_enabled():
        return submit

    return None


async def _find_visible_form(
    page,
    direct_selectors: tuple[str, ...],
    button_pattern: re.Pattern,
    field_selectors: tuple[tuple[str, ...], ...],
) -> object | None:
    candidates = []
    for selector in direct_selectors:
        candidates.extend(await page.locator(selector).all())
    candidates.extend(await page.locator("form").all())

    for candidate in candidates:
        if not await _is_visible(candidate):
            continue

        fields_visible = True
        for selectors in field_selectors:
            field_visible = False
            for selector in selectors:
                field = candidate.locator(selector).first
                if await _is_visible(field):
                    field_visible = True
                    break
            if not field_visible:
                fields_visible = False
                break

        if fields_visible and await _find_visible_button(candidate, button_pattern):
            return candidate

    return None


async def _fill_visible_field(container, selectors: tuple[str, ...], value: str) -> bool:
    for selector in selectors:
        field = container.locator(selector).first
        if await _is_visible(field):
            await field.fill(value, timeout=3000)
            return True
    return False


async def _submit_form(
    page,
    direct_selectors: tuple[str, ...],
    button_pattern: re.Pattern,
    field_values: tuple[tuple[tuple[str, ...], str], ...],
) -> bool:
    field_selectors = tuple(selectors for selectors, _ in field_values)
    form = await _find_visible_form(
        page,
        direct_selectors,
        button_pattern,
        field_selectors,
    )
    if form is None:
        return False

    for selectors, value in field_values:
        if not await _fill_visible_field(form, selectors, value):
            return False

    button = await _find_visible_button(form, button_pattern)
    if button is None:
        return False

    await button.click(timeout=3000)
    return True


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

            registration_fields = (
                (
                    'input[name*="name" i], input[placeholder*="name" i], input[type="text"]',
                ),
                (
                    'input[type="email"], input[name*="email" i], input[placeholder*="email" i]',
                ),
                (
                    'input[type="password"], input[name*="password" i], input[placeholder*="password" i]',
                ),
            )
            await _submit_form(
                page,
                ("#registerForm", "#register-form"),
                re.compile(r"register|create account|sign up", re.IGNORECASE),
                tuple(zip(registration_fields, ("Test User", "test@example.com", "Test@123"))),
            )

            login_fields = (
                (
                    'input[type="email"], input[name*="email" i], input[placeholder*="email" i]',
                ),
                (
                    'input[type="password"], input[name*="password" i], input[placeholder*="password" i]',
                ),
            )
            if await _submit_form(
                page,
                ("#loginForm", "#login-form"),
                re.compile(r"login|log in|sign in|signin", re.IGNORECASE),
                tuple(zip(login_fields, ("test@example.com", "Test@123"))),
            ):
                await page.wait_for_timeout(500)

            for button_name in (
                re.compile(r"checkout", re.IGNORECASE),
                re.compile(r"book 1 room", re.IGNORECASE),
                re.compile(r"book", re.IGNORECASE),
                re.compile(r"submit", re.IGNORECASE),
                re.compile(r"pay", re.IGNORECASE),
            ):
                button = page.get_by_role("button", name=button_name).first
                if await _is_visible(button) and await button.is_enabled():
                    await button.click(timeout=3000)

            await page.wait_for_timeout(300)
        except Exception as error:
            stack = getattr(error, "stack", None) or str(error)
            errors.append({
                "title": str(error).splitlines()[0][:120] or type(error).__name__,
                "message": str(error),
                "stack": stack,
            })

        SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"test-{uuid.uuid4().hex}.png"
        screenshot_file = SCREENSHOTS_DIR / filename
        try:
            await page.screenshot(path=str(screenshot_file), full_page=True)
            screenshot_path = f"screenshots/{filename}"
        except Exception:
            screenshot_path = None

        if errors:
            await browser.close()

            return {
                "passed": False,
                "title": errors[0]["title"],
                "error_log": "\n".join(error["message"] for error in errors),
                "stack_trace": "\n".join(error["stack"] for error in errors),
                "screenshot_path": screenshot_path,
            }

        await browser.close()
        return {"passed": True, "screenshot_path": screenshot_path}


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