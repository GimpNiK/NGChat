from pydantic import BaseModel, Field

class MessageCreate(BaseModel):
    chat_id: str
    text: str = Field(min_length=1)
    idempotency_key: str | None = None

class ReplyCreate(BaseModel):
    chat_id: str
    reply_to_id: str
    text: str = Field(min_length=1)

class MarkReadIn(BaseModel):
    chat_id: str
    up_to_message_id: str | None = None