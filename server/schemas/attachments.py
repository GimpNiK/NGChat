from pydantic import BaseModel, Field
from typing import Optional



class UploadInitRequest(BaseModel):
    filename: str
    file_size: int = Field(..., gt=0, description="Размер файла в байтах")
    content_type: str = "application/octet-stream"


class UploadPart(BaseModel):
    part_number: int
    url: str
    size_bytes: int


class UploadInitResponse(BaseModel):
    upload_id: Optional[str] = None
    object_key: str
    presigned_url: Optional[str] = None
    parts: list[UploadPart] = []
    expires_in: int = 900


class UploadCompleteRequest(BaseModel):
    upload_id: str
    object_key: str
    parts: list[dict] = Field(..., description="[{'PartNumber': 1, 'ETag': '...'}]")