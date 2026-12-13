from __future__ import annotations
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum,String, func,ForeignKey,Text,Index,UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base
from .messanges import RecipientStatus

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .users import User
    # from .chats import *
    # from .messanges import *
    # from .broadcasts import *
    # from .auth import *

class BroadcastStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class BroadcastTargetType(str, enum.Enum):
    CHAT = "CHAT"            # чат любого типа: DM / CLASS / CUSTOM
    USER = "USER"            # лично пользователю (ЛС)
    # при необходимости: ACADEMIC_GROUP, но у нас группа = чат CLASS


class BroadcastGroup(Base):
    """Кастомная группа рассылки: хранит id целей любого типа."""
    __tablename__ = "broadcast_groups"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    owner: Mapped[User] = relationship(back_populates="broadcast_groups")
    targets: Mapped[list["BroadcastGroupTarget"]] = relationship(back_populates="group", cascade="all, delete-orphan")


class BroadcastGroupTarget(Base):
    """Цель внутри группы рассылки: id чата (DM/CLASS/CUSTOM) или id пользователя (ЛС)."""
    __tablename__ = "broadcast_group_targets"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    group_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("broadcast_groups.id", ondelete="CASCADE"), nullable=False, index=True)
    target_type: Mapped[BroadcastTargetType] = mapped_column(Enum(BroadcastTargetType, name="broadcast_target_type"), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)

    group: Mapped[BroadcastGroup] = relationship(back_populates="targets")

    __table_args__ = (
        UniqueConstraint("group_id", "target_type", "target_id", name="uq_broadcast_group_target"),
    )


class Broadcast(Base):
    """Факт рассылки: по группе/классу/ЛС/кастомной группе. Под капотом — sendMessage."""
    __tablename__ = "broadcasts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    sender_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    broadcast_group_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("broadcast_groups.id", ondelete="SET NULL"), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[BroadcastStatus] = mapped_column(Enum(BroadcastStatus, name="broadcast_status"), nullable=False, default=BroadcastStatus.PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    sender: Mapped[User] = relationship(back_populates="broadcasts")
    group: Mapped[BroadcastGroup | None] = relationship()
    recipients: Mapped[list["BroadcastRecipient"]] = relationship(back_populates="broadcast", cascade="all, delete-orphan")


class BroadcastRecipient(Base):
    """Статус рассылки по каждому получателю/цели."""
    __tablename__ = "broadcast_recipients"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    broadcast_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("broadcasts.id", ondelete="CASCADE"), nullable=False, index=True)
    target_type: Mapped[BroadcastTargetType] = mapped_column(Enum(BroadcastTargetType, name="broadcast_target_type"), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"), nullable=True)
    status: Mapped[RecipientStatus] = mapped_column(Enum(RecipientStatus, name="recipient_status"), nullable=False, default=RecipientStatus.PENDING)
    error: Mapped[str | None] = mapped_column(String(512), nullable=True)

    broadcast: Mapped[Broadcast] = relationship(back_populates="recipients")

    __table_args__ = (
        Index("ix_broadcast_recipients_broadcast", "broadcast_id"),
    )