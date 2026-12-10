"""Local transcript, scene, and audio analysis for short-form suggestions."""

from __future__ import annotations

import math
import re
import subprocess
import wave
from array import array
from pathlib import Path
from typing import Any

from app.schemas.clips import ClipCandidate

_STOP_WORDS = {
    "about",
    "after",
    "again",
    "also",
    "and",
    "are",
    "because",
    "been",
    "before",
    "being",
    "but",
    "can",
    "could",
    "did",
    "does",
    "doing",
    "down",
    "during",
    "each",
    "even",
    "for",
    "from",
    "get",
    "got",
    "had",
    "has",
    "have",
    "here",
    "how",
    "into",
    "its",
    "just",
    "like",
    "make",
    "more",
    "most",
    "much",
    "not",
    "now",
    "only",
    "our",
    "out",
    "over",
    "said",
    "she",
    "some",
    "such",
    "than",
    "that",
    "the",
    "their",
    "them",
    "then",
    "there",
    "these",
    "they",
    "this",
    "those",
    "through",
    "too",
    "very",
    "was",
    "were",
    "what",
    "when",
    "where",
    "which",
    "while",
    "who",
    "will",
    "with",
    "would",
    "your",
    "you",
    "yeah",
    "yes",
    "okay",
    "well",
    "think",
    "know",
    "really",
    "thing",
    "things",
}
_HOOK_WORDS = {
    "why",
    "how",
    "secret",
    "never",
    "always",
    "realize",
    "learn",
    "mistake",
    "truth",
    "actually",
    "imagine",
    "because",
}
_IMPACT_WORDS = {
    "changed",
    "impossible",
    "amazing",
    "worst",
    "best",
    "finally",
    "surprised",
    "shocked",
    "love",
    "fear",
    "fail",
    "success",
}
_SENTENCE_END = re.compile(r"[.!?][\"')\]]*$")
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]{2,}")


def detect_scenes(video_path: Path) -> list[float]:
    """Run PySceneDetect and return scene boundary timestamps in seconds."""

    from scenedetect import SceneManager, open_video
    from scenedetect.detectors import ContentDetector

    video = open_video(str(video_path))
    manager = SceneManager()
    manager.add_detector(ContentDetector(threshold=27.0, min_scene_len=12))
    try:
        manager.detect_scenes(video, show_progress=False)
        scenes = manager.get_scene_list()
    finally:
        video.close()
    return [round(start.get_seconds(), 2) for start, _end in scenes[1:]]


def detect_audio_features(video_path: Path, workspace: Path) -> dict[str, list[Any]]:
    """Find high-energy moments and silence intervals without loading full audio."""

    import shutil

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("FFmpeg is required for audio analysis. Install it and run System Check again.")
    pattern = workspace / "feature-%03d.wav"
    extract = subprocess.run(
        [
            ffmpeg,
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
            "900",
            "-reset_timestamps",
            "1",
            str(pattern),
        ],
        capture_output=True,
        text=True,
        timeout=7200,
        check=False,
    )
    if extract.returncode != 0:
        raise RuntimeError("FFmpeg could not extract audio for analysis.")

    energy: list[tuple[float, float]] = []
    for chunk_index, chunk in enumerate(sorted(workspace.glob("feature-*.wav"))):
        with wave.open(str(chunk), "rb") as audio:
            sample_rate = audio.getframerate()
            seconds = 0
            while samples := audio.readframes(sample_rate):
                sample_values = array("h", samples)
                if not sample_values:
                    continue
                if sample_values.itemsize != 2:
                    continue
                rms = math.sqrt(sum(sample * sample for sample in sample_values) / len(sample_values))
                energy.append((chunk_index * 900 + seconds + 0.5, rms))
                seconds += 1
    values = [rms for _time, rms in energy]
    mean = sum(values) / len(values) if values else 0
    peaks = [time for time, rms in energy if rms > max(500, mean * 1.65)]

    silence = subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-i",
            str(video_path),
            "-vn",
            "-af",
            "silencedetect=noise=-35dB:d=0.6",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        timeout=7200,
        check=False,
    )
    starts = re.findall(r"silence_start: ([0-9.]+)", silence.stderr)
    ends = re.findall(r"silence_end: ([0-9.]+)", silence.stderr)
    silences = [
        {"start": float(start), "end": float(ends[index]) if index < len(ends) else float(start)}
        for index, start in enumerate(starts)
    ]
    return {"energy_peaks": peaks, "silences": silences}


def _sentences(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    current: list[dict[str, Any]] = []
    for word in words:
        text = str(word.get("text") or "")
        if not text.strip():
            continue
        if current and float(word["start"]) - float(current[-1]["end"]) > 1.25:
            result.append(_sentence(current))
            current = []
        current.append(word)
        if _SENTENCE_END.search(text.strip()):
            result.append(_sentence(current))
            current = []
    if current:
        result.append(_sentence(current))
    return result


def snap_to_sentence_boundaries(
    start_seconds: float,
    end_seconds: float,
    words: list[dict[str, Any]],
) -> tuple[float, float]:
    """Move edited clip handles to the nearest transcript sentence boundaries."""

    sentences = _sentences(words)
    if not sentences:
        return start_seconds, end_seconds
    starts = [float(sentence["start"]) for sentence in sentences]
    ends = [float(sentence["end"]) for sentence in sentences]
    start = min(starts, key=lambda boundary: abs(boundary - start_seconds))
    end = min(ends, key=lambda boundary: abs(boundary - end_seconds))
    return round(start, 3), round(end, 3)


def _sentence(words: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "start": float(words[0]["start"]),
        "end": float(words[-1]["end"]),
        "text": "".join(str(word["text"]) for word in words).strip(),
        "words": words,
    }


def _topic(text: str) -> str:
    counts: dict[str, int] = {}
    for match in _WORD.findall(text.lower()):
        if match not in _STOP_WORDS:
            counts[match] = counts.get(match, 0) + 1
    return max(counts, key=lambda token: counts[token]) if counts else "Key moment"


def _local_score(
    text: str,
    duration: float,
    target: int,
    start: float,
    end: float,
    scene_changes: list[float],
    energy_peaks: list[float],
    silences: list[dict[str, float]],
) -> tuple[int, str]:
    tokens = [token.lower() for token in _WORD.findall(text)]
    points = 35
    signals: list[str] = []
    if any(token in _HOOK_WORDS for token in tokens[:18]):
        points += 13
        signals.append("a clear curiosity hook")
    if any(token in _IMPACT_WORDS for token in tokens):
        points += 12
        signals.append("emotion or a strong claim")
    if re.search(r"\b(?:haha+|ha-ha|laugh(?:ing|ed)?)\b", text, re.IGNORECASE):
        points += 6
        signals.append("laughter in the spoken transcript")
    if "?" in text[:120]:
        points += 8
        signals.append("a question that invites attention")
    if "!" in text:
        points += 5
    if 0.75 * target <= duration <= 1.2 * target:
        points += 12
        signals.append("a concise, complete beat")
    if _SENTENCE_END.search(text.rstrip()):
        points += 8
        signals.append("a natural sentence ending")
    if any(start <= point <= end for point in scene_changes):
        points += 5
        signals.append("a visual scene change")
    if sum(start <= point <= end for point in energy_peaks) >= 2:
        points += 5
        signals.append("high-energy audio")
    if any(abs(float(silence.get("start", 0)) - start) < 0.4 for silence in silences):
        points -= 9
    if any(abs(float(silence.get("end", 0)) - end) < 0.4 for silence in silences):
        points -= 9
    score = max(0, min(100, points))
    reason = "This moment has " + (", ".join(signals[:3]) if signals else "a coherent transcript beat") + "."
    return score, reason


def generate_candidates(
    words: list[dict[str, Any]],
    *,
    clip_length: int,
    max_clips: int,
    scene_changes: list[float],
    energy_peaks: list[float],
    silences: list[dict[str, float]],
) -> list[dict[str, Any]]:
    """Create sentence-bounded candidate windows and rank with local signals."""

    sentences = _sentences(words)
    if not sentences:
        return []
    minimum = max(5.0, clip_length * 0.65)
    maximum = min(180.0, clip_length * 1.4)
    candidates: dict[tuple[float, float], dict[str, Any]] = {}
    for start_index in range(len(sentences)):
        first = sentences[start_index]
        collected: list[dict[str, Any]] = []
        for sentence in sentences[start_index:]:
            collected.append(sentence)
            start = float(collected[0]["start"])
            end = float(collected[-1]["end"])
            duration = end - start
            if duration > maximum:
                break
            if duration < minimum:
                continue
            text = " ".join(str(item["text"]) for item in collected).strip()
            if len(text.split()) < 6:
                continue
            score, reason = _local_score(text, duration, clip_length, start, end, scene_changes, energy_peaks, silences)
            candidate = ClipCandidate(
                start=round(start, 2),
                end=round(end, 2),
                virality_score=score,
                reason=reason,
                hook_line=text[:180],
                topic=_topic(text),
            ).model_dump()
            candidates[(round(start, 2), round(end, 2))] = {
                **candidate,
                "transcript": text,
                "sentence_count": len(collected),
            }
            if duration >= clip_length * 1.2:
                break
        if first["end"] - first["start"] > maximum:
            continue

    ranked = sorted(candidates.values(), key=lambda item: (item["virality_score"], -item["start"]), reverse=True)
    chosen: list[dict[str, Any]] = []
    for candidate in ranked:
        overlaps = any(
            candidate["start"] < selected["end"] - 1.0 and selected["start"] < candidate["end"] - 1.0
            for selected in chosen
        )
        if not overlaps:
            chosen.append(candidate)
        if len(chosen) >= max_clips:
            break
    return chosen
