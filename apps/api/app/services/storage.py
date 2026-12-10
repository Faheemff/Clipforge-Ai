"""Private S3-compatible object storage operations."""

from mimetypes import guess_type
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings


def _client(*, public: bool = False) -> Any:
    settings = get_settings()
    endpoint = settings.s3_public_endpoint_url if public else settings.s3_endpoint_url
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key.get_secret_value(),
        aws_secret_access_key=settings.s3_secret_key.get_secret_value(),
        config=Config(s3={"addressing_style": "path"}),
    )


def ensure_bucket() -> None:
    """Create the configured private bucket when it does not exist yet."""

    client = _client()
    bucket = get_settings().s3_bucket
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError as error:
        code = str(error.response.get("Error", {}).get("Code", ""))
        status = int(error.response.get("ResponseMetadata", {}).get("HTTPStatusCode", 0))
        if status != 404 and code not in {"404", "NoSuchBucket", "NotFound"}:
            raise
        try:
            client.create_bucket(Bucket=bucket)
        except ClientError as create_error:
            create_code = str(create_error.response.get("Error", {}).get("Code", ""))
            if create_code != "BucketAlreadyOwnedByYou":
                raise


def upload_file(local_path: Path, object_key: str) -> None:
    """Upload a worker-generated file into the configured private bucket."""

    content_type = guess_type(local_path.name)[0] or "application/octet-stream"
    _client().upload_file(
        str(local_path),
        get_settings().s3_bucket,
        object_key,
        ExtraArgs={"ContentType": content_type},
    )


def download_file(object_key: str, local_path: Path) -> None:
    """Download a private object into a worker-only temporary location."""

    local_path.parent.mkdir(parents=True, exist_ok=True)
    _client().download_file(get_settings().s3_bucket, object_key, str(local_path))


def delete_object(object_key: str) -> None:
    """Permanently remove one object from the configured bucket."""

    _client().delete_object(Bucket=get_settings().s3_bucket, Key=object_key)


def delete_prefix(prefix: str) -> None:
    """Delete all private objects under an application-generated prefix."""

    client = _client()
    bucket = get_settings().s3_bucket
    paginator = client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        keys = [{"Key": item["Key"]} for item in page.get("Contents", [])]
        if keys:
            client.delete_objects(Bucket=bucket, Delete={"Objects": keys, "Quiet": True})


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


def storage_usage() -> dict[str, int]:
    """Return object count and byte usage for the private application bucket."""

    client = _client()
    paginator = client.get_paginator("list_objects_v2")
    count = 0
    size = 0
    for page in paginator.paginate(Bucket=get_settings().s3_bucket):
        for item in page.get("Contents", []):
            count += 1
            size += int(item.get("Size", 0))
    return {"objects": count, "bytes": size}
