import pytest
from tests.e2e.conftest import login
import uuid

@pytest.mark.e2e
@pytest.mark.asyncio
async def test_moderator_users_table(page):
    await login(page, "mod@mail.ru")
    assert "/app/moderator" in page.url

    await page.wait_for_selector("#users-list tr", timeout=5000)
    rows = await page.locator("#users-list tr").count()
    assert rows > 0


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_moderator_create_user(page):
    await login(page, "mod@mail.ru")
    await page.wait_for_selector("#users-list tr", timeout=5000)

    await page.click("#new-user-btn")
    await page.wait_for_selector("#user-modal[style*='flex']")

    unique = uuid.uuid4().hex[:8]
    email = f"e2e_{unique}@tsu.tula.ru"
    name = f"E2E Студент {unique}"

    await page.select_option("#u-role", "STUDENT")
    await page.fill("#u-full-name", name)
    await page.fill("#u-email", email)
    await page.click("#u-save")

    await page.wait_for_selector("#user-modal[style*='none']", timeout=5000)
    await page.wait_for_selector(
        f"#users-list tr:has-text('{name}')",
        timeout=5000,
    )