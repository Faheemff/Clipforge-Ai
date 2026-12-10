"""Memory-bounded audio extraction and word-level faster-whisper transcription."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from app.core.config import get_settings

CHUNK_SECONDS = 900


def _run(command: list[str], timeout: int = 3600) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    if result.returncode != 0:
        raise RuntimeError("Media conversion failed. Check that the source can be decoded by FFmpeg.")
    return result


def transcribe_video(video_path: Path, workspace: Path, language: str | None = None) -> dict[str, Any]:
    """Extract 15-minute WAV chunks and return word-timestamped transcript data."""

    pattern = workspace / "audio-%03d.wav"
    _run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(video_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            "-f",
            "segment",
            "-segment_time",
            str(CHUNK_SECONDS),
            "-reset_timestamps",
            "1",
            str(pattern),
        ]
    )
    chunks = sorted(workspace.glob("audio-*.wav"))
    if not chunks:
        raise RuntimeError("No audio track was found in this video.")

    from faster_whisper import WhisperModel

    settings = get_settings()
    model = WhisperModel(settings.whisper_model, device=settings.whisper_device, compute_type="int8")
    words: list[dict[str, Any]] = []
    detected_language = language
    for index, chunk_path in enumerate(chunks):
        segments, info = model.transcribe(
            str(chunk_path),
            language=language,
            word_timestamps=True,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        if detected_language is None:
            detected_language = str(info.language)
        offset = index * CHUNK_SECONDS
        for segment in segments:
            if segment.words:
                for word in segment.words:
                    words.append(
                        {
                            "start": round(offset + float(word.start), 3),
                            "end": round(offset + float(word.end), 3),
                            "text": str(word.word),
                        }
                    )
            elif segment.text.strip():
                words.append(
                    {
                        "start": round(offset + float(segment.start), 3),
                        "end": round(offset + float(segment.end), 3),
                        "text": str(segment.text),
                    }
                )
    return {
        "language": detected_language or "unknown",
        "words": words,
        "text": "".join(word["text"] for word in words).strip(),
        "chunk_count": len(chunks),
        "chunk_seconds": CHUNK_SECONDS,
    }
