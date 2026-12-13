from __future__ import annotations
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum,String, func,ForeignKey,Text,Index,UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .users import User
    # from .chats import *
    from .messanges import Message
    # from .broadcasts import *
    # from .auth import *

class ChatType(str, enum.Enum):
    DM = "DM"                # ЛС
    CLASS = "CLASS"          # класс/академическая группа (пометка)
    CUSTOM = "CUSTOM"        # кастомная группа


class ChatMemberRole(str, enum.Enum):
    MEMBER = "MEMBER"
    OWNER = "OWNER"
    ADMIN = "ADMIN"

class Chat(Base):
    """Все чаты в одной таблице. Академическая группа — просто type=CLASS + group_name."""
    __tablename__ = "chats"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    type: Mapped[ChatType] = mapped_column(Enum(ChatType, name="chat_type"), nullable=False, index=True)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)          # для CLASS/CUSTOM; для DM не обязателен
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    members: Mapped[list["ChatMember"]] = relationship(back_populates="chat", cascade="all, delete-orphan")
    messages: Mapped[list["Message"]] = relationship(back_populates="chat", cascade="all, delete-orphan")

    


class ChatMember(Base):
    __tablename__ = "chat_members"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role: Mapped[ChatMemberRole] = mapped_column(Enum(ChatMemberRole, name="chat_member_role"), nullable=False, default=ChatMemberRole.MEMBER)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    chat: Mapped[Chat] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="chat_memberships")

    __table_args__ = (
        UniqueConstraint("chat_id", "user_id", name="uq_chat_member"),
    )