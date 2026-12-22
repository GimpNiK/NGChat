import pytest
from tests.e2e.conftest import login, BASE



@pytest.mark.e2e
@pytest.mark.asyncio
async def test_login_student(page):
    await login(page, "stud@mail.ru")
    assert "/app/student" in page.url

    # ждём, пока inline-скрипт обновит #header-user-name
    await page.wait_for_function(
        "() => document.getElementById('header-user-name')?.textContent !== 'Загрузка...'",
        timeout=5000,
    )
    name = await page.text_content("#header-user-name")
    assert name and name.strip() != "Загрузка..."

@pytest.mark.e2e
@pytest.mark.asyncio
async def test_login_invalid_email_shows_error(page):
    await page.goto(f"{BASE}/")
    await page.fill("#email", "nobody@tsu.tula.ru")
    await page.click("#step-email button[type=submit]")
    # сервер вернёт code_sent даже для неизвестного email (не раскрывает)
    # но verify упадёт
    await page.wait_for_selector("#step-code:not(.hidden)", timeout=5000)
    await page.fill("#code", "000000")
    await page.click("#step-code button[type=submit]")
    await page.wait_for_selector(".login-msg.error", timeout=5000)