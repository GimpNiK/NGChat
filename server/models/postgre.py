from __future__ import annotations

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, DateTime, Enum, ForeignKey, Index, String, Text,
    UniqueConstraint, func, true,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import (
    DeclarativeBase, Mapped, mapped_column, relationship,
)


class Base(DeclarativeBase):
    pass


# ---------- ENUMS ----------

class UserRole(str, enum.Enum):
    STUDENT = "STUDENT"
    TEACHER = "TEACHER"
    SUPER_TEACHER = "SUPER_TEACHER"   # деканат
    MODERATOR = "MODERATOR"
    SYSTEM = "SYSTEM"


class ChatType(str, enum.Enum):
    DM = "DM"                # ЛС
    CLASS = "CLASS"          # класс/академическая группа (пометка)
    CUSTOM = "CUSTOM"        # кастомная группа


class ChatMemberRole(str, enum.Enum):
    MEMBER = "MEMBER"
    OWNER = "OWNER"
    ADMIN = "ADMIN"


class MessageStatus(str, enum.Enum):
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    READ = "READ"
    DELETED = "DELETED"


class BroadcastStatus(str, enum.Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class BroadcastTargetType(str, enum.Enum):
    CHAT = "CHAT"            # чат любого типа: DM / CLASS / CUSTOM
    USER = "USER"            # лично пользователю (ЛС)
    # при необходимости: ACADEMIC_GROUP, но у нас группа = чат CLASS


class RecipientStatus(str, enum.Enum):
    PENDING = "PENDING"
    SENT = "SENT"
    DELIVERED = "DELIVERED"
    READ = "READ"
    FAILED = "FAILED"


# ---------- USERS ----------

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
    credentials: Mapped[list["Credential"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    chat_memberships: Mapped[list["ChatMember"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    messages: Mapped[list["Message"]] = relationship(back_populates="author", cascade="all, delete-orphan")
    message_statuses: Mapped[list["MessageRecipient"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    broadcast_groups: Mapped[list["BroadcastGroup"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    broadcasts: Mapped[list["Broadcast"]] = relationship(back_populates="sender", cascade="all, delete-orphan")
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")

# ---------- CREDENTIALS ----------

class Credential(Base):
    """Одноразовые логин-пароли и/или постоянные учётные данные."""
    __tablename__ = "credentials"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    login: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)   # логин уникален
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_one_time: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    must_change_password: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    user: Mapped[User] = relationship(back_populates="credentials")


# ---------- CHATS ----------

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


# ---------- MESSAGES ----------

class Message(Base):
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    chat_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("chats.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    reply_to_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("messages.id", ondelete="SET NULL"), nullable=True)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[MessageStatus] = mapped_column(Enum(MessageStatus, name="message_status"), nullable=False, default=MessageStatus.SENT)
    is_deleted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    chat: Mapped[Chat] = relationship(back_populates="messages")
    author: Mapped[User] = relationship(back_populates="messages")
    reply_to: Mapped["Message | None"] = relationship(remote_side="Message.id")
    recipients: Mapped[list["MessageRecipient"]] = relationship(back_populates="message", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_messages_chat_created", "chat_id", "created_at"),
    )


class MessageRecipient(Base):
    """Статус сообщения по каждому получателю (для getMessageStatus и markChatRead)."""
    __tablename__ = "message_recipients"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    message_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    status: Mapped[RecipientStatus] = mapped_column(Enum(RecipientStatus, name="recipient_status"), nullable=False, default=RecipientStatus.PENDING)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())

    message: Mapped[Message] = relationship(back_populates="recipients")
    user: Mapped[User] = relationship(back_populates="message_statuses")

    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uq_message_recipient"),
    )


# ---------- BROADCASTS ----------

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