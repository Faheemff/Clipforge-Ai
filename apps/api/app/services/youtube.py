"""YouTube URL policy and metadata extraction through yt-dlp."""

from __future__ import annotations

import re
from typing import Any
from urllib.parse import parse_qs, urlsplit, urlunsplit

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "www.youtu.be"}
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


class VideoSourceError(Exception):
    """A user-safe source inspection/download failure."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def canonical_youtube_url(raw_url: str) -> str:
    """Validate supported YouTube URL forms and remove unneeded query data."""

    value = raw_url.strip()
    if len(value) > 2048:
        raise ValueError("The video link is too long.")
    try:
        parsed = urlsplit(value if "://" in value else f"https://{value}")
        host = (parsed.hostname or "").lower().rstrip(".")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Enter a valid YouTube video link.") from exc
    if parsed.scheme not in {"http", "https"} or host not in YOUTUBE_HOSTS:
        raise ValueError("Only youtube.com and youtu.be video links are supported.")
    if parsed.username or parsed.password or port not in (None, 80, 443):
        raise ValueError("This YouTube link is not valid.")

    query = parse_qs(parsed.query)
    video_id = query.get("v", [None])[0] if host.endswith("youtube.com") else None
    path_parts = [part for part in parsed.path.split("/") if part]
    if video_id is None and host in {"youtu.be", "www.youtu.be"} and path_parts:
        video_id = path_parts[0]
    if video_id is None and host.endswith("youtube.com") and len(path_parts) >= 2:
        if path_parts[0] in {"shorts", "live", "embed", "v"}:
            video_id = path_parts[1]
    if not video_id or not VIDEO_ID.fullmatch(video_id):
        raise ValueError("Choose a single video from the playlist and use its watch link.")
    return urlunsplit(("https", "www.youtube.com", "/watch", f"v={video_id}", ""))


def _friendly_error(error: Exception) -> VideoSourceError:
    text = str(error).lower()
    if "age" in text and ("restricted" in text or "confirm" in text):
        return VideoSourceError(
            "age_restricted",
            "YouTube marks this video as age-restricted, so it cannot be processed here.",
        )
    if "private video" in text or "video is private" in text:
        return VideoSourceError(
            "private_video",
            "This video is private. Make sure you have access and try a permitted public or unlisted link.",
        )
    if any(term in text for term in ("not available in your country", "geo restricted", "geographic restriction")):
        return VideoSourceError("geo_blocked", "This video is unavailable in the current region.")
    if any(
        term in text
        for term in (
            "live event will begin",
            "live stream recording is not available",
            "is a live stream",
        )
    ):
        return VideoSourceError(
            "live_video",
            "Live streams are not supported. Try again after the stream has ended and is available as a video.",
        )
    if any(term in text for term in ("429", "too many requests", "rate limit")):
        return VideoSourceError(
            "rate_limited",
            "YouTube is temporarily limiting requests. Wait a few minutes and try again.",
        )
    return VideoSourceError(
        "source_unavailable",
        "We couldn't read this YouTube video. Check the link and try again later.",
    )


def inspect_video(raw_url: str) -> dict[str, Any]:
    """Fetch title, source metadata, HDR state, and available video heights."""

    url = canonical_youtube_url(raw_url)
    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
        "socket_timeout": 25,
        "retries": 1,
        "extractor_retries": 1,
    }
    try:
        with YoutubeDL(options) as downloader:
            info = downloader.extract_info(url, download=False)
    except DownloadError as exc:
        raise _friendly_error(exc) from exc
    except Exception as exc:
        raise _friendly_error(exc) from exc
    if not isinstance(info, dict):
        raise VideoSourceError("source_unavailable", "YouTube did not return video metadata for this link.")

    formats = []
    heights: set[int] = set()
    hdr = False
    for item in info.get("formats") or []:
        if not isinstance(item, dict) or not item.get("height") or item.get("vcodec") == "none":
            continue
        height = int(item["height"])
        dynamic_range = str(item.get("dynamic_range") or "SDR").upper()
        is_hdr = dynamic_range not in {"SDR", "NONE", "UNKNOWN"}
        hdr = hdr or is_hdr
        heights.add(height)
        formats.append(
            {
                "format_id": str(item.get("format_id", "")),
                "height": height,
                "width": int(item["width"]) if item.get("width") else None,
                "extension": str(item.get("ext", "unknown")),
                "fps": float(item["fps"]) if item.get("fps") else None,
                "dynamic_range": dynamic_range,
                "hdr": is_hdr,
                "has_audio": item.get("acodec") not in (None, "none"),
            }
        )
    formats.sort(key=lambda entry: (entry["height"], entry["fps"] or 0, entry["has_audio"]), reverse=True)
    return {
        "url": url,
        "video_id": info.get("id", ""),
        "title": str(info.get("title") or "Untitled video")[:500],
        "channel": str(info.get("channel") or info.get("uploader") or "Unknown channel")[:300],
        "duration_seconds": float(info.get("duration") or 0),
        "thumbnail_url": info.get("thumbnail"),
        "formats": formats,
        "available_heights": sorted(heights),
        "max_height": max(heights, default=None),
        "hdr_available": hdr,
    }
