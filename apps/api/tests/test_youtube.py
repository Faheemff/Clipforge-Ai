"""URL allow-list and supported YouTube link forms."""

import pytest

from app.services.youtube import canonical_youtube_url


@pytest.mark.parametrize(
    "source, expected",
    [
        (
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s",
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        ),
        ("https://youtu.be/dQw4w9WgXcQ?si=tracking", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
        ("youtube.com/live/dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
        ("https://youtube.com/shorts/dQw4w9WgXcQ", "https://www.youtube.com/watch?v=dQw4w9WgXcQ"),
        (
            "https://youtube.com/watch?v=dQw4w9WgXcQ&list=PL1234567890",
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        ),
    ],
)
def test_supported_links_are_canonicalized(source: str, expected: str) -> None:
    assert canonical_youtube_url(source) == expected


@pytest.mark.parametrize(
    "source",
    [
        "https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ",
        "https://example.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com/playlist?list=PL1234567890",
        "https://youtube.com/watch?v=short",
        "https://youtube.com:8443/watch?v=dQw4w9WgXcQ",
        "file:///C:/Users/video.mp4",
    ],
)
def test_unsupported_links_are_rejected(source: str) -> None:
    with pytest.raises(ValueError):
        canonical_youtube_url(source)
