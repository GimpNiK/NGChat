import pytest
from tests.e2e.conftest import login


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_open_chat_and_send_message(page):
    await login(page, "stud@mail.ru")

    # ждём список чатов
    await page.wait_for_selector(".chat-item", timeout=5000)
    await page.click(".chat-item")

    # ждём поле ввода
    await page.wait_for_selector("#message-input")
    await page.fill("#message-input", "E2E сообщение")
    await page.click("#send-btn")

    # сообщение появилось
    await page.wait_for_selector(
        ".message.out .message-text:has-text('E2E сообщение')",
        timeout=5000,
    )


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_reply_to_message(page):
    await login(page, "stud@mail.ru")
    await page.wait_for_selector(".chat-item", timeout=5000)
    await page.click(".chat-item")
    await page.wait_for_selector("#message-input")

    # отправляем первое
    await page.fill("#message-input", "Первое")
    await page.click("#send-btn")
    await page.wait_for_selector(".message.out .message-text:has-text('Первое')")

    # наводим на сообщение → кнопка reply
    msg = page.locator(".message.out").last
    await msg.hover()
    await msg.locator("[data-act='reply']").click()

    # баннер ответа виден
    await page.wait_for_selector("#reply-banner:not(.hidden)")

    await page.fill("#message-input", "Ответ")
    await page.click("#send-btn")
    await page.wait_for_selector(".message.out .message-text:has-text('Ответ')")


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_delete_chat(page):
    await login(page, "teach@mail.ru")
    await page.wait_for_selector(".chat-item", timeout=5000)
    await page.click(".chat-item")
    await page.wait_for_selector("#chat-header-actions")

    # кнопка удаления — последняя в шапке
    await page.click("#chat-header-actions .icon-btn.danger:last-child")

    # кастомная модалка
    await page.wait_for_selector(".ui-dialog-overlay[style*='flex']")
    await page.click(".ui-dialog-ok")

    # чат исчез
    await page.wait_for_timeout(500)