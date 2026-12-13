import os
import uuid
import asyncio
from datetime import timedelta
from typing import List, Optional
from contextlib import AsyncExitStack

import aioboto3
from botocore.client import Config
from botocore.exceptions import ClientError



# Глобальная сессия aioboto3 (создаётся один раз)
_session = aioboto3.Session(
    aws_access_key_id=MINIO_ACCESS_KEY,
    aws_secret_access_key=MINIO_SECRET_KEY,
    region_name="us-east-1",
)

# Конфиг для MinIO
_s3_config = Config(
    signature_version="s3v4",
    s3={"addressing_style": "path"},
)


def _client_kwargs() -> dict:
    return {
        "service_name": "s3",
        "endpoint_url": MINIO_ENDPOINT,
        "config": _s3_config,
    }


async def ensure_bucket_exists() -> None:
    """
    Проверяет существование корзины и создаёт её при необходимости.
    Вызывается при старте приложения.
    """
    async with _session.client(**_client_kwargs()) as s3:
        try:
            await s3.head_bucket(Bucket=BUCKET)
            print(f"[MinIO] Корзина '{BUCKET}' уже существует")
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchBucket"):
                await s3.create_bucket(Bucket=BUCKET)
                print(f"[MinIO] Корзина '{BUCKET}' создана")
            else:
                raise


def generate_object_key(filename: str) -> str:
    """Генерирует ключ вида ngchat/files/{uuid}"""
    ext = os.path.splitext(filename)[1].lower()
    return f"ngchat/files/{uuid.uuid4().hex}{ext}"


async def create_upload_urls(
    object_key: str,
    file_size: int,
    content_type: str,
) -> dict:
    """Возвращает presigned URL(ы) для загрузки."""
    async with _session.client(**_client_kwargs()) as s3:
        if file_size <= MULTIPART_THRESHOLD:
            url = await s3.generate_presigned_url(
                "put_object",
                Params={"Bucket": BUCKET, "Key": object_key, "ContentType": content_type},
                ExpiresIn=PRESIGN_EXPIRY,
            )
            return {
                "upload_id": None,
                "presigned_url": url,
                "parts": [],
                "expires_in": PRESIGN_EXPIRY,
            }

        resp = await s3.create_multipart_upload(
            Bucket=BUCKET, Key=object_key, ContentType=content_type
        )
        upload_id = resp["UploadId"]

        total_parts = (file_size + MULTIPART_CHUNK_SIZE - 1) // MULTIPART_CHUNK_SIZE
        parts = []

        for part_num in range(1, total_parts + 1):
            url = await s3.generate_presigned_url(
                "upload_part",
                Params={
                    "Bucket": BUCKET,
                    "Key": object_key,
                    "UploadId": upload_id,
                    "PartNumber": part_num,
                },
                ExpiresIn=PRESIGN_EXPIRY,
            )
            remaining = file_size - (part_num - 1) * MULTIPART_CHUNK_SIZE
            part_size = min(MULTIPART_CHUNK_SIZE, remaining)
            parts.append({"part_number": part_num, "url": url, "size_bytes": part_size})

        return {
            "upload_id": upload_id,
            "presigned_url": None,
            "parts": parts,
            "expires_in": PRESIGN_EXPIRY,
        }


async def complete_multipart(object_key: str, upload_id: str, parts: List[dict]) -> bool:
    async with _session.client(**_client_kwargs()) as s3:
        try:
            await s3.complete_multipart_upload(
                Bucket=BUCKET,
                Key=object_key,
                UploadId=upload_id,
                MultipartUpload={"Parts": parts},
            )
            return True
        except ClientError:
            return False


async def abort_multipart(object_key: str, upload_id: str) -> bool:
    async with _session.client(**_client_kwargs()) as s3:
        try:
            await s3.abort_multipart_upload(
                Bucket=BUCKET, Key=object_key, UploadId=upload_id
            )
            return True
        except ClientError:
            return False


async def get_download_url(object_key: str, expires_seconds: int = PRESIGN_EXPIRY) -> str:
    async with _session.client(**_client_kwargs()) as s3:
        return await s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": BUCKET, "Key": object_key},
            ExpiresIn=expires_seconds,
        )