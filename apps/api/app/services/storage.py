"""Private S3-compatible object storage operations."""

from pathlib import Path

import boto3
from botocore.client import BaseClient

from app.core.config import get_settings


def _client(*, public: bool = False) -> BaseClient:
    settings = get_settings()
    endpoint = settings.s3_public_endpoint_url if public else settings.s3_endpoint_url
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key.get_secret_value(),
        aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
    )


def upload_file(local_path: Path, object_key: str) -> None:
    """Upload a worker-generated file into the configured private bucket."""

    _client().upload_file(str(local_path), get_settings().s3_bucket, object_key)


def download_file(object_key: str, local_path: Path) -> None:
    """Download a private object into a worker-only temporary location."""

    local_path.parent.mkdir(parents=True, exist_ok=True)
    _client().download_file(get_settings().s3_bucket, object_key, str(local_path))


def delete_object(object_key: str) -> None:
    """Permanently remove one object from the configured bucket."""

    _client().delete_object(Bucket=get_settings().s3_bucket, Key=object_key)


def presigned_download_url(object_key: str, filename: str, expires_seconds: int = 3600) -> str:
    """Create a short-lived browser URL for an authenticated download route."""

    safe_filename = filename.replace("\r", "").replace("\n", "").replace('"', "")
    return str(
        _client(public=True).generate_presigned_url(
            "get_object",
            Params={
                "Bucket": get_settings().s3_bucket,
                "Key": object_key,
                "ResponseContentDisposition": f'attachment; filename="{safe_filename}"',
            },
            ExpiresIn=expires_seconds,
        )
    )
