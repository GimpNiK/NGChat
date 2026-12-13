from __future__ import annotations
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum,String, func 
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .chats import ChatMember
    from .messanges import Message,MessageRecipient
    from .broadcasts import Broadcast,BroadcastGroup
    from .auth import RefreshToken



class UserRole(str, enum.Enum):
    STUDENT = "STUDENT"
    TEACHER = "TEACHER"
    SUPER_TEACHER = "SUPER_TEACHER"   # деканат
    MODERATOR = "MODERATOR"
    SYSTEM = "SYSTEM"

class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    role: Mapped[UserRole] = mapped_column(Enum(UserRole, name="user_role"), nullable=False, index=True)

    # профильные поля (часть заполняется по роли, часть — nullable)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    group_name: Mapped[str | None] = mapped_column(String(64), nullable=True)   # для студента
    grade_book: Mapped[str | None] = mapped_column(String(64), nullable=True)   # зачётка
    position: Mapped[str | None] = mapped_column(String(128), nullable=True)    # должность преподавателя
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, unique=True, index=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # служебные
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    # связи
    # credentials: Mapped[list["Credential"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    chat_memberships: Mapped[list["ChatMember"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    messages: Mapped[list["Message"]] = relationship(back_populates="author", cascade="all, delete-orphan")
    message_statuses: Mapped[list["MessageRecipient"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    broadcast_groups: Mapped[list["BroadcastGroup"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    broadcasts: Mapped[list["Broadcast"]] = relationship(back_populates="sender", cascade="all, delete-orphan")
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")