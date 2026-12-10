"""Short generated-video integration test for preview encoding and playback."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from app.services.rendering import render_proxy

pytestmark = pytest.mark.skipif(
    shutil.which("ffmpeg") is None, reason="FFmpeg is required for the media integration test"
)


def test_generated_video_produces_a_playable_preview(tmp_path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    assert ffmpeg is not None and ffprobe is not None
    source = tmp_path / "sample-source.mp4"
    preview = tmp_path / "sample-preview.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=320x180:rate=24",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:sample_rate=48000",
            "-t",
            "12",
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(source),
        ],
        check=True,
        timeout=120,
    )
    render_proxy(
        source,
        preview,
        start_seconds=3,
        end_seconds=9,
        aspect_ratio="16:9",
        auto_reframe=False,
    )

    probe = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_name,width,height",
            "-of",
            "json",
            str(preview),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    info = json.loads(probe.stdout)
    video = next(stream for stream in info["streams"] if stream.get("codec_name") == "h264")
    assert preview.is_file() and preview.stat().st_size > 0
    assert video["width"] == 640 and video["height"] == 360
    assert 5.8 <= float(info["format"]["duration"]) <= 6.2
    subprocess.run(
        [ffmpeg, "-nostdin", "-v", "error", "-i", str(preview), "-f", "null", "-"],
        check=True,
        timeout=60,
    )
