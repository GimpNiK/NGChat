# server/mailer.py
import logging

log = logging.getLogger("ngchat.mailer")


def send_login_code(email: str, code: str) -> None:
        log.warning("📧 [MAIL] %s → код: %s", email, code)
        #print(f"📧 [MAIL] {email} → код: {code}")