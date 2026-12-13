from __future__ import annotations
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum,String, func,ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .users import User
    # from .chats import *
    # from .messanges import *
    # from .broadcasts import *
    # from .auth import *


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")

# ---------- CREDENTIALS ----------

# class Credential(Base):
#     """Одноразовые логин-пароли и/или постоянные учётные данные."""
#     __tablename__ = "credentials"

#     id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
#     user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
#     login: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)   # логин уникален
#     password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
#     is_one_time: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
#     must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
#     used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
#     expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
#     created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

#     user: Mapped[User] = relationship(back_populates="credentials")