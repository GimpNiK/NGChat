import uuid
from dataclasses import dataclass
from models import UserRole

@dataclass(frozen=True)
class Actor:
    user_id: uuid.UUID
    role: UserRole