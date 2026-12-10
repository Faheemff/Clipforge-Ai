"""Build a narrated, captioned story video using provider assets or local fallbacks."""

from __future__ import annotations

import asyncio
import base64
import json
import shutil
import subprocess
import textwrap
from pathlib import Path
from typing import Any

import httpx
from pydantic import SecretStr

from app.core.config import get_settings
from app.services.rendering import _ffmpeg_filter_path, write_ass_captions
from app.services.user_settings import get_user_secret, get_user_value


def _run(command: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    if result.returncode != 0:
        raise RuntimeError("The local video renderer could not complete this scene.")
    return result


def _secret_value(value: SecretStr | None) -> str:
    return value.get_secret_value() if value is not None else ""


async def _openai_image(prompt: str, key: str, output: Path) -> bool:
    if not key:
        return False
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=10)) as client:
            response = await client.post(
                f"{settings.openai_base_url.rstrip('/')}/images/generations",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": "gpt-image-1",
                    "prompt": prompt[:1200],
                    "size": "1024x1536",
                    "quality": "low",
                    "output_format": "png",
                    "n": 1,
                },
            )
            response.raise_for_status()
            data = response.json()
            encoded = data["data"][0]["b64_json"]
            await asyncio.to_thread(output.write_bytes, base64.b64decode(encoded, validate=True))
            return await asyncio.to_thread(lambda: output.exists() and output.stat().st_size > 0)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        return False


async def _openai_speech(text: str, key: str, output: Path) -> bool:
    if not key:
        return False
    settings = get_settings()
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=10)) as client:
            response = await client.post(
                f"{settings.openai_base_url.rstrip('/')}/audio/speech",
                headers={"Authorization": f"Bearer {key}"},
                json={
                    "model": "gpt-4o-mini-tts",
                    "voice": "alloy",
                    "input": text[:3500],
                    "response_format": "mp3",
                },
            )
            response.raise_for_status()
            await asyncio.to_thread(output.write_bytes, response.content)
            return await asyncio.to_thread(lambda: output.exists() and output.stat().st_size > 0)
    except httpx.HTTPError:
        return False


def _media_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        raise RuntimeError("FFprobe is required to assemble the generated video.")
    result = _run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        timeout=30,
    )
    duration = float(json.loads(result.stdout)["format"]["duration"])
    if duration <= 0:
        raise RuntimeError("The voiceover file has no audio duration.")
    return duration


async def render_story_video(
    owner_id: str,
    result: dict[str, Any],
    workspace: Path,
) -> dict[str, object]:
    """Render an original short with scene art, spoken narration, captions, and audio."""

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("FFmpeg is required to generate a video from the storyboard.")
    espeak = shutil.which("espeak-ng") or shutil.which("espeak")
    if not espeak:
        raise RuntimeError("Install espeak-ng in the worker image to enable local voice fallback.")
    await asyncio.to_thread(workspace.mkdir, parents=True, exist_ok=True)
    image_provider = await get_user_value(owner_id, "image_provider", get_settings().image_provider)
    tts_provider = await get_user_value(owner_id, "tts_provider", get_settings().tts_provider)
    runtime_settings = get_settings()
    env_image_key = _secret_value(runtime_settings.image_api_key)
    env_tts_key = _secret_value(runtime_settings.tts_api_key)
    image_key = await get_user_secret(owner_id, "secret:image_api_key", env_image_key)
    tts_key = await get_user_secret(owner_id, "secret:tts_api_key", env_tts_key)
    if not image_key:
        image_key = await get_user_secret(
            owner_id,
            "secret:openai_api_key",
            _secret_value(runtime_settings.openai_api_key),
        )
    if not tts_key:
        tts_key = await get_user_secret(
            owner_id,
            "secret:openai_api_key",
            _secret_value(runtime_settings.openai_api_key),
        )

    scene_files: list[Path] = []
    transcript: list[dict[str, object]] = []
    fallback_images = 0
    fallback_voice = 0
    cursor = 0.0
    scenes = result.get("scenes", [])
    for index, raw_scene in enumerate(scenes, 1):
        if not isinstance(raw_scene, dict):
            continue
        narration = str(raw_scene.get("narration", "")).strip()
        visual_prompt = str(raw_scene.get("visual_prompt", "")).strip()
        if not narration:
            continue
        image_path = workspace / f"scene-{index:02d}.png"
        image_ready = image_provider == "openai" and await _openai_image(visual_prompt, image_key, image_path)
        if not image_ready:
            fallback_images += 1

        voice_path = workspace / f"voice-{index:02d}.mp3"
        voice_ready = tts_provider == "openai" and await _openai_speech(narration, tts_key, voice_path)
        if not voice_ready:
            fallback_voice += 1
            voice_path = workspace / f"voice-{index:02d}.wav"
            await asyncio.to_thread(
                _run,
                [espeak, "-v", "en-us", "-s", "158", "-w", str(voice_path), narration[:3500]],
            )
        duration = await asyncio.to_thread(_media_duration, voice_path)
        end = cursor + duration
        transcript.append({"start": cursor, "end": end, "text": narration})
        cursor = end

        title_path = workspace / f"scene-title-{index:02d}.txt"
        title = textwrap.fill(str(raw_scene.get("visual_prompt", ""))[:130].replace("\n", " ").strip(), width=22)
        await asyncio.to_thread(title_path.write_text, title or f"Scene {index}", encoding="utf-8")
        output_path = workspace / f"scene-{index:02d}.mp4"
        color = ("0x182333", "0x252032", "0x1D2C27", "0x30251D")[index % 4]
        video_input = (
            ["-loop", "1", "-framerate", "30", "-i", str(image_path)]
            if image_ready
            else ["-f", "lavfi", "-i", f"color=c={color}:s=1080x1920:r=30:d={duration:.3f}"]
        )
        text_filter = (
            "drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:"
            f"textfile='{_ffmpeg_filter_path(title_path)}':fontcolor=white:fontsize=48:"
            "x=(w-text_w)/2:y=(h-text_h)/2:box=1:boxcolor=black@0.52:boxborderw=24"
        )
        await asyncio.to_thread(
            _run,
            [
                ffmpeg,
                "-nostdin",
                "-hide_banner",
                "-loglevel",
                "error",
                "-y",
                *video_input,
                "-i",
                str(voice_path),
                "-vf",
                text_filter,
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-t",
                f"{duration:.3f}",
                "-c:v",
                "libx264",
                "-preset",
                "ultrafast",
                "-crf",
                "25",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-pix_fmt",
                "yuv420p",
                str(output_path),
            ],
        )
        scene_files.append(output_path)

    if not scene_files:
        raise RuntimeError("The storyboard has no narrated scenes to render.")
    concat_list = workspace / "concat.txt"
    await asyncio.to_thread(
        concat_list.write_text,
        "\n".join(f"file '{path.as_posix()}'" for path in scene_files) + "\n",
        encoding="utf-8",
    )
    joined = workspace / "joined.mp4"
    await asyncio.to_thread(
        _run,
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-c",
            "copy",
            str(joined),
        ],
    )

    captions = workspace / "story-captions.ass"
    write_ass_captions(
        transcript,
        0.0,
        cursor,
        captions,
        style="minimal",
        font="DejaVu Sans",
        color="#FFFFFF",
        position="bottom",
        video_width=1080,
        video_height=1920,
    )
    caption_filter = f"subtitles='{_ffmpeg_filter_path(captions)}'"
    video = workspace / "generated-story.mp4"
    await asyncio.to_thread(
        _run,
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-i",
            str(joined),
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=110:sample_rate=48000:duration={cursor:.3f}",
            "-filter_complex",
            "[0:a]loudnorm=I=-14:TP=-1.5:LRA=11[voice];[1:a]volume=0.025[music];[voice][music]amix=inputs=2:duration=first:dropout_transition=2[audio]",
            "-vf",
            caption_filter,
            "-map",
            "0:v:0",
            "-map",
            "[audio]",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "21",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(video),
        ],
        timeout=max(1800, int(cursor * 90)),
    )
    if not video.exists() or video.stat().st_size == 0:
        raise RuntimeError("The story video render completed without a playable output file.")
    return {
        "path": str(video),
        "duration_seconds": round(cursor, 2),
        "width": 1080,
        "height": 1920,
        "image_fallback_scenes": fallback_images,
        "voice_fallback_scenes": fallback_voice,
        "captions": True,
        "music": "synthesized low-volume tone",
    }
