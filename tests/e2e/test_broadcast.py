import pytest
from tests.e2e.conftest import login


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_broadcast_group_modal(page):
    await login(page, "teach@mail.ru")
    await page.wait_for_selector("#broadcast-groups-list", timeout=5000)

    await page.click("#new-broadcast-btn")
    await page.wait_for_selector("#broadcast-modal[style*='flex']")

    # пустое название → кастомная модалка ошибки
    await page.click("#bg-save")
    await page.wait_for_selector(".ui-dialog-overlay[style*='flex']")
    title = await page.text_content(".ui-dialog-title")
    assert "Ошибка" in title
    await page.click(".ui-dialog-ok")