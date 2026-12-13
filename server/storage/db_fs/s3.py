import os
import uuid

import aioboto3
from botocore.client import Config
from botocore.exceptions import ClientError

from contextlib import asynccontextmanager
from config import settings

_s3_session = aioboto3.Session(
    aws_access_key_id=settings.S3_LOGIN,
    aws_secret_access_key=settings.S3_PASSWORD,
    region_name="us-east-1",
)

_s3_config = Config(
    signature_version="s3v4",
    s3={"addressing_style": "path"},
)


def _client_kwargs() -> dict:
    return {
        "service_name": "s3",
        "endpoint_url": settings.S3_URL,   # было S3_URL
        "config": _s3_config,
    }


@asynccontextmanager
async def get_s3_client():
    async with _s3_session.client(**_client_kwargs()) as s3:
        yield s3


async def create_db_s3() -> None:
    """Создаёт бакет, если его нет. Вызывать при старте приложения."""
    async with get_file_storage() as s3:
        try:
            await s3.head_bucket(Bucket=settings.S3_DATABASE)
            print(f"[S3] Bucket '{settings.S3_DATABASE}' exists")
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if code in ("404", "NoSuchBucket"):
                await s3.create_bucket(Bucket=settings.S3_DATABASE)
                print(f"[S3] Bucket '{settings.S3_DATABASE}' created")
            else:
                raise


def generate_object_key(filename: str) -> str:
    """Генерирует ключ вида ngchat/files/{uuid}"""
    ext = os.path.splitext(filename)[1].lower()
    return f"ngchat/files/{uuid.uuid4().hex}{ext}"