"""S3-compatible object storage initialization tests."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError

from app.services import storage


def _client_error(code: str, status: int) -> ClientError:
    return ClientError(
        {"Error": {"Code": code}, "ResponseMetadata": {"HTTPStatusCode": status}},
        "HeadBucket",
    )


def test_ensure_bucket_creates_a_missing_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    client = Mock()
    client.head_bucket.side_effect = _client_error("NoSuchBucket", 404)
    monkeypatch.setattr(storage, "_client", lambda: client)
    monkeypatch.setattr(storage, "get_settings", lambda: SimpleNamespace(s3_bucket="clipforge-test"))

    storage.ensure_bucket()

    client.create_bucket.assert_called_once_with(Bucket="clipforge-test")


def test_ensure_bucket_keeps_existing_bucket(monkeypatch: pytest.MonkeyPatch) -> None:
    client = Mock()
    monkeypatch.setattr(storage, "_client", lambda: client)
    monkeypatch.setattr(storage, "get_settings", lambda: SimpleNamespace(s3_bucket="clipforge-test"))

    storage.ensure_bucket()

    client.create_bucket.assert_not_called()


def test_ensure_bucket_does_not_hide_access_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    client = Mock()
    client.head_bucket.side_effect = _client_error("403", 403)
    monkeypatch.setattr(storage, "_client", lambda: client)
    monkeypatch.setattr(storage, "get_settings", lambda: SimpleNamespace(s3_bucket="clipforge-test"))

    with pytest.raises(ClientError):
        storage.ensure_bucket()
