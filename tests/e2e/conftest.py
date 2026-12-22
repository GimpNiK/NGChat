import asyncio
import sys
from pathlib import Path

# Windows: Playwright требует ProactorEventLoop для subprocess
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

import pytest
import pytest_asyncio
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8081"


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def browser():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        yield browser
        await browser.close()


@pytest_asyncio.fixture(scope="function", loop_scope="session")
async def page(browser):
    context = await browser.new_context(
        viewport={"width": 1280, "height": 720},
        reduced_motion="reduce",
    )
    page = await context.new_page()
    yield page
    await context.close()


async def login(page, email: str, code: str = "000000"):
    """
    Логин через UI.
    Требует MODE_IS_DEBUG=True на сервере (код не проверяется).
    После успешного логина ждёт, пока auth-guard загрузит CURRENT_USER.
    """
    # 1. Открываем страницу логина
    await page.goto(f"{BASE}/", wait_until="domcontentloaded")

    # 2. Вводим email
    await page.wait_for_selector("#email", timeout=5000)
    await page.fill("#email", email)
    await page.click("#step-email button[type=submit]")

    # 3. Ждём шаг с кодом
    try:
        await page.wait_for_selector("#step-code:not(.hidden)", timeout=5000)
    except Exception:
        msg = await page.text_content("#login-msg")
        raise AssertionError(f"Шаг с кодом не появился. login-msg: {msg!r}")

    # 4. Вводим код
    await page.fill("#code", code)
    await page.click("#step-code button[type=submit]")

    # 5. Ждём редирект на /app/...
    try:
        await page.wait_for_url("**/app/**", timeout=5000)
    except Exception:
        # диагностика
        url = page.url
        msg = await page.text_content("#login-msg")
        token = await page.evaluate("() => localStorage.getItem('access_token')")
        raise AssertionError(
            f"Редирект на /app/** не произошёл.\n"
            f"URL: {url}\n"
            f"login-msg: {msg!r}\n"
            f"token: {token!r}"
        )

    # 6. Ждём, пока auth-guard загрузит /api/users/me
    try:
        await page.wait_for_function(
            "() => window.CURRENT_USER !== undefined && window.CURRENT_USER !== null",
            timeout=5000,
        )
    except Exception:
        user = await page.evaluate("() => window.CURRENT_USER")
        token = await page.evaluate("() => localStorage.getItem('access_token')")
        raise AssertionError(
            f"CURRENT_USER не появился.\n"
            f"URL: {page.url}\n"
            f"CURRENT_USER: {user!r}\n"
            f"token: {token!r}"
        )