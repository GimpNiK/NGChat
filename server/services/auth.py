import uuid
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session

from models import Credential, User
from errors import NotFoundError, ForbiddenError, ValidationError
from auth_context import Actor

class AuthService:
    def __init__(self, session: Session, token_issuer, password_hasher):
        self.s = session
        self.tokens = token_issuer
        self.hasher = password_hasher

    def login(self, login: str, password: str) -> tuple[str, User]:
        cred = self.s.scalar(select(Credential).where(Credential.login == login))
        if not cred:
            raise NotFoundError("credentials not found")
        if cred.expires_at and cred.expires_at < datetime.now(timezone.utc):
            raise ForbiddenError("credentials expired")
        if cred.is_one_time and cred.used_at:
            raise ForbiddenError("one-time credentials already used")
        if not self.hasher.verify(password, cred.password_hash):
            raise ForbiddenError("invalid password")

        user = self.s.get(User, cred.user_id)
        if not user or not user.is_active:
            raise ForbiddenError("user inactive")

        if cred.is_one_time:
            cred.used_at = datetime.now(timezone.utc)

        self.s.commit()
        token = self.tokens.issue(user.id, user.role)
        return token, user

    def change_password(self, actor: Actor, old_password: str, new_password: str) -> None:
        cred = self.s.scalar(
            select(Credential).where(Credential.user_id == actor.user_id, Credential.is_one_time == False)
        )
        if not cred:
            raise NotFoundError("credentials not found")
        if not self.hasher.verify(old_password, cred.password_hash):
            raise ForbiddenError("invalid old password")
        if len(new_password) < 8:
            raise ValidationError("password too short")
        cred.password_hash = self.hasher.hash(new_password)
        cred.must_change_password = False
        self.s.commit()

    def logout(self, actor: Actor, token: str) -> None:
        self.tokens.revoke(token)