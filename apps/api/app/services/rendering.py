"""FFmpeg proxy rendering and aspect-aware face-centered framing."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from collections.abc import Sequence
from pathlib import Path


def source_dimensions(video_path: Path) -> tuple[int, int]:
    """Read the first video stream dimensions using ffprobe."""

    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        raise RuntimeError("FFprobe is required. Install FFmpeg and run System Check again.")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("FFprobe could not read the downloaded video format.")
    streams = json.loads(result.stdout).get("streams", [])
    if not streams:
        raise RuntimeError("The downloaded source has no video stream.")
    return int(streams[0]["width"]), int(streams[0]["height"])


def source_color_metadata(video_path: Path) -> dict[str, str]:
    """Return the source transfer, primaries, and matrix required for HDR encoding."""

    ffprobe = shutil.which("ffprobe")
    if ffprobe is None:
        raise RuntimeError("FFprobe is required to check source color metadata.")
    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=color_primaries,color_transfer,color_space",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError("FFprobe could not check the downloaded video color metadata.")
    streams = json.loads(result.stdout).get("streams", [])
    if not streams:
        raise RuntimeError("The downloaded source has no video stream.")
    stream = streams[0]
    return {
        "primaries": str(stream.get("color_primaries", "unknown")),
        "transfer": str(stream.get("color_transfer", "unknown")),
        "matrix": str(stream.get("color_space", "unknown")),
    }


def _hdr_encoder_args(metadata: dict[str, str]) -> list[str]:
    """Build a 10-bit HEVC encoder command only for known BT.2020 HDR sources."""

    transfer = metadata["transfer"]
    if metadata["primaries"] != "bt2020" or transfer not in {"smpte2084", "arib-std-b67"}:
        raise RuntimeError(
            "HDR output was requested, but the downloaded format is not a supported BT.2020 PQ or HLG source. "
            "Choose SDR output or retry with an HDR source format."
        )
    matrix = metadata["matrix"] if metadata["matrix"] in {"bt2020nc", "bt2020c"} else "bt2020nc"
    x265 = f"colorprim=bt2020:transfer={transfer}:colormatrix={matrix}:repeat-headers=1"
    if transfer == "smpte2084":
        x265 += ":hdr10=1"
    return [
        "-c:v",
        "libx265",
        "-preset",
        "medium",
        "-crf",
        "22",
        "-tag:v",
        "hvc1",
        "-pix_fmt",
        "yuv420p10le",
        "-color_primaries",
        "bt2020",
        "-color_trc",
        transfer,
        "-colorspace",
        matrix,
        "-x265-params",
        x265,
    ]


def _face_center(video_path: Path, start_seconds: float, end_seconds: float) -> tuple[float, float] | None:
    """Estimate a stable face center from up to 12 frames in the selected moment."""

    try:
        import cv2
    except ImportError:
        return None
    capture = cv2.VideoCapture(str(video_path))
    if not capture.isOpened():
        return None
    width = int(capture.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT))
    if width <= 0 or height <= 0:
        capture.release()
        return None
    detector_path = (
        Path(cv2.__file__).resolve().parent / "data" / "haarcascade_frontalface_default.xml"
    )
    detector = cv2.CascadeClassifier(str(detector_path))
    if detector.empty():
        capture.release()
        return None
    centers: list[tuple[float, float, float]] = []
    sample_count = min(12, max(1, int((end_seconds - start_seconds) // 2) + 1))
    for sample in range(sample_count):
        when = start_seconds + (end_seconds - start_seconds) * sample / max(1, sample_count - 1)
        capture.set(cv2.CAP_PROP_POS_MSEC, when * 1000)
        ok, frame = capture.read()
        if not ok:
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = detector.detectMultiScale(gray, scaleFactor=1.12, minNeighbors=5, minSize=(30, 30))
        if len(faces):
            x, y, face_width, face_height = max(faces, key=lambda face: int(face[2]) * int(face[3]))
            centers.append(
                (
                    (x + face_width / 2) / width,
                    (y + face_height / 2) / height,
                    face_width * face_height,
                )
            )
    capture.release()
    if not centers:
        return None
    weight = sum(item[2] for item in centers)
    return (
        sum(item[0] * item[2] for item in centers) / weight,
        sum(item[1] * item[2] for item in centers) / weight,
    )


def _fit_dimensions(source_width: int, source_height: int, ratio: str, max_long_edge: int) -> tuple[int, int]:
    ratios = {"9:16": (9, 16), "1:1": (1, 1), "4:5": (4, 5), "16:9": (16, 9)}
    ratio_width, ratio_height = ratios[ratio]
    scale = max_long_edge / max(source_width, source_height)
    scaled_width = max(2, int(source_width * scale) // 2 * 2)
    scaled_height = max(2, int(source_height * scale) // 2 * 2)
    target_ratio = ratio_width / ratio_height
    if scaled_width / scaled_height > target_ratio:
        output_height = scaled_height
        output_width = int(output_height * target_ratio) // 2 * 2
    else:
        output_width = scaled_width
        output_height = int(output_width / target_ratio) // 2 * 2
    return max(2, output_width), max(2, output_height)


def _crop_filter(
    source_width: int,
    source_height: int,
    output_width: int,
    output_height: int,
    face_center: tuple[float, float] | None,
) -> str:
    scale = max(output_width / source_width, output_height / source_height)
    scaled_width = max(output_width, int(source_width * scale) // 2 * 2)
    scaled_height = max(output_height, int(source_height * scale) // 2 * 2)
    center_x, center_y = face_center or (0.5, 0.5)
    x = round(min(max(center_x * scaled_width - output_width / 2, 0), scaled_width - output_width))
    y = round(min(max(center_y * scaled_height - output_height / 2, 0), scaled_height - output_height))
    return f"scale={scaled_width}:{scaled_height},crop={output_width}:{output_height}:{x}:{y},fps=30"


def render_proxy(
    source_path: Path,
    output_path: Path,
    *,
    start_seconds: float,
    end_seconds: float,
    aspect_ratio: str,
    auto_reframe: bool,
) -> None:
    """Render a low-resolution MP4 preview with a stable face-centered crop."""

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("FFmpeg is required to create clip previews. Install it and retry.")
    source_width, source_height = source_dimensions(source_path)
    output_width, output_height = _fit_dimensions(source_width, source_height, aspect_ratio, 640)
    face = _face_center(source_path, start_seconds, end_seconds) if auto_reframe else None
    video_filter = _crop_filter(source_width, source_height, output_width, output_height, face)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-ss",
            f"{start_seconds:.3f}",
            "-i",
            str(source_path),
            "-t",
            f"{end_seconds - start_seconds:.3f}",
            "-vf",
            video_filter,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "30",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-movflags",
            "+faststart",
            str(output_path),
        ],
        capture_output=True,
        text=True,
        timeout=1800,
        check=False,
    )
    if result.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError("FFmpeg could not create a clip preview. Check the source and output settings.")


def _ass_time(seconds: float) -> str:
    centiseconds = max(0, round(seconds * 100))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole_seconds, fractions = divmod(remainder, 100)
    return f"{hours}:{minutes:02d}:{whole_seconds:02d}.{fractions:02d}"


def _ass_color(hex_color: str) -> str:
    clean = re.fullmatch(r"#([0-9A-Fa-f]{6})", hex_color)
    rgb = clean.group(1) if clean else "FFFFFF"
    red, green, blue = rgb[0:2], rgb[2:4], rgb[4:6]
    return f"&H00{blue.upper()}{green.upper()}{red.upper()}"


def _word_time(word: dict[str, object], key: str) -> float:
    value = word.get(key)
    if not isinstance(value, (int, float)):
        raise ValueError(f"Transcript word is missing a numeric {key} timestamp.")
    return float(value)


def _caption_lines(words: Sequence[dict[str, object]], style: str) -> list[list[dict[str, object]]]:
    groups: list[list[dict[str, object]]] = []
    current: list[dict[str, object]] = []
    for word in words:
        if current:
            previous = current[-1]
            gap = _word_time(word, "start") - _word_time(previous, "end")
            previous_text = str(previous["text"])
            if (
                gap > 0.55
                or re.search(r"[.!?]$", previous_text.strip())
                or len(current) >= (8 if style == "minimal" else 5)
            ):
                groups.append(current)
                current = []
        current.append(dict(word))
    if current:
        groups.append(current)
    return groups


def write_ass_captions(
    transcript: Sequence[dict[str, object]],
    start_seconds: float,
    end_seconds: float,
    output_path: Path,
    *,
    style: str,
    font: str,
    color: str,
    position: str,
    video_width: int,
    video_height: int,
) -> None:
    """Write an ASS file with minimal, word-highlight, or karaoke captions."""

    safe_font = re.sub(r"[^A-Za-z0-9 _-]", "", font)[:60].strip() or "DejaVu Sans"
    alignment = {"top": 8, "center": 5, "bottom": 2}.get(position, 2)
    font_size = max(22, int(min(video_width, video_height) * 0.065))
    margin = max(24, int(video_height * 0.06))
    selected = [
        word
        for word in transcript
        if isinstance(word.get("start"), (float, int))
        and isinstance(word.get("end"), (float, int))
        and start_seconds <= _word_time(word, "start") < _word_time(word, "end") <= end_seconds
    ]
    lines = [
        "[Script Info]",
        "ScriptType: v4.00+",
        f"PlayResX: {video_width}",
        f"PlayResY: {video_height}",
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: Default,{safe_font},{font_size},{_ass_color(color)},&H000000FF,&HCC000000,"
        f"&H66000000,1,0,1,3,1,{alignment},30,30,{margin},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for group in _caption_lines(selected, style):
        group_start = max(0.0, _word_time(group[0], "start") - start_seconds)
        group_end = max(group_start + 0.12, _word_time(group[-1], "end") - start_seconds)
        if style == "word_highlight":
            for word in group:
                word_start = max(0.0, _word_time(word, "start") - start_seconds)
                word_end = max(word_start + 0.12, _word_time(word, "end") - start_seconds)
                text = str(word["text"]).replace("{", "\\{").replace("}", "\\}").replace("\n", " ").strip()
                if text:
                    lines.append(f"Dialogue: 0,{_ass_time(word_start)},{_ass_time(word_end)},Default,,0,0,0,,{text}")
            continue
        if style == "karaoke":
            tokens = []
            for word in group:
                duration = max(1, round((_word_time(word, "end") - _word_time(word, "start")) * 100))
                text = str(word["text"]).replace("{", "\\{").replace("}", "\\}").replace("\n", " ").strip()
                if text:
                    tokens.append(f"{{\\k{duration}}}{text}")
            text = " ".join(tokens)
        else:
            text = " ".join(
                str(word["text"]).replace("{", "\\{").replace("}", "\\}").replace("\n", " ").strip() for word in group
            ).strip()
        if text:
            lines.append(f"Dialogue: 0,{_ass_time(group_start)},{_ass_time(group_end)},Default,,0,0,0,,{text}")
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _render_dimensions(source_width: int, source_height: int, ratio: str, quality: int) -> tuple[int, int]:
    ratios = {"9:16": (9, 16), "1:1": (1, 1), "4:5": (4, 5), "16:9": (16, 9)}
    ratio_width, ratio_height = ratios.get(ratio, (9, 16))
    scale = min(quality / source_height, 1.0)
    scaled_width = max(2, int(source_width * scale) // 2 * 2)
    scaled_height = max(2, int(source_height * scale) // 2 * 2)
    target_ratio = ratio_width / ratio_height
    if scaled_width / scaled_height > target_ratio:
        height = scaled_height
        width = int(height * target_ratio) // 2 * 2
    else:
        width = scaled_width
        height = int(width / target_ratio) // 2 * 2
    return max(2, width), max(2, height)


def _ffmpeg_filter_path(path: Path) -> str:
    return path.as_posix().replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _encoder_args(ffmpeg: str, *, allow_hardware: bool) -> tuple[list[str], str]:
    if allow_hardware:
        result = subprocess.run(
            [ffmpeg, "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        encoders = result.stdout + result.stderr
        if "h264_nvenc" in encoders:
            return ["-c:v", "h264_nvenc", "-preset", "p4", "-cq", "22", "-b:v", "0"], "nvenc"
        if "h264_vaapi" in encoders and Path("/dev/dri/renderD128").exists():
            return [
                "-vaapi_device",
                "/dev/dri/renderD128",
                "-c:v",
                "h264_vaapi",
                "-qp",
                "22",
            ], "vaapi"
    return ["-c:v", "libx264", "-preset", "medium", "-crf", "20"], "cpu"


def render_final_clip(
    source_path: Path,
    output_path: Path,
    workspace: Path,
    *,
    start_seconds: float,
    end_seconds: float,
    options: dict[str, object],
    transcript: Sequence[dict[str, object]],
) -> tuple[int, int, str]:
    """Encode a selected clip, burn captions, normalize audio, and fall back to CPU."""

    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("FFmpeg is required to render clips. Install it and run System Check again.")
    width, height = source_dimensions(source_path)
    raw_quality = options.get("output_quality") or options.get("quality", 1080)
    requested_quality = int(raw_quality) if isinstance(raw_quality, (int, float)) else 1080
    output_width, output_height = _render_dimensions(
        width, height, str(options.get("aspect_ratio", "9:16")), requested_quality
    )
    face = _face_center(source_path, start_seconds, end_seconds) if bool(options.get("auto_reframe", True)) else None
    crop = _crop_filter(width, height, output_width, output_height, face)
    blur_background = bool(options.get("background_blur", False)) and options.get("aspect_ratio") != "9:16"
    caption_filter = ""
    if bool(options.get("captions", True)):
        captions_path = workspace / f"captions-{output_path.stem}.ass"
        write_ass_captions(
            transcript,
            start_seconds,
            end_seconds,
            captions_path,
            style=str(options.get("caption_style", "word_highlight")),
            font=str(options.get("caption_font", "DejaVu Sans")),
            color=str(options.get("caption_color", "#FFFFFF")),
            position=str(options.get("caption_position", "bottom")),
            video_width=output_width,
            video_height=output_height,
        )
        caption_filter = f"subtitles='{_ffmpeg_filter_path(captions_path)}'"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if blur_background:
        foreground = f"scale={output_width}:{output_height}:force_original_aspect_ratio=decrease"
        background = (
            f"scale={output_width}:{output_height}:force_original_aspect_ratio=increase,"
            f"crop={output_width}:{output_height},boxblur=18:9"
        )
        graph = f"[0:v]split=2[bg0][fg0];[bg0]{background}[bg];[fg0]{foreground}[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2"
        if caption_filter:
            graph += f",{caption_filter}"
        graph += "[outv]"
        filter_args = ["-filter_complex", graph, "-map", "[outv]", "-map", "0:a?"]
        hardware_filter = None
    else:
        video_filter = f"{crop},{caption_filter}" if caption_filter else crop
        filter_args = ["-vf", video_filter]
        hardware_filter = video_filter

    duration = end_seconds - start_seconds
    hdr_requested = bool(options.get("hdr", False))
    hdr_metadata = source_color_metadata(source_path) if hdr_requested else None
    common = [
        ffmpeg,
        "-nostdin",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-ss",
        f"{start_seconds:.3f}",
        "-i",
        str(source_path),
        "-t",
        f"{duration:.3f}",
        *filter_args,
        "-af",
        "loudnorm=I=-14:TP=-1.5:LRA=11",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-ar",
        "48000",
        "-movflags",
        "+faststart",
    ]
    if hdr_metadata is None:
        common.extend(["-pix_fmt", "yuv420p"])
        encoder_args, encoder_name = _encoder_args(ffmpeg, allow_hardware=True)
    else:
        encoder_args = _hdr_encoder_args(hdr_metadata)
        encoder_name = "cpu-hdr"
    if encoder_name == "vaapi" and hardware_filter is not None:
        common[common.index("-vf") + 1] = f"{hardware_filter},format=nv12,hwupload"
    result = subprocess.run(
        [*common, *encoder_args, str(output_path)],
        capture_output=True,
        text=True,
        timeout=max(1800, int(duration * 60)),
        check=False,
    )
    if result.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
        if encoder_name in {"cpu", "cpu-hdr"}:
            raise RuntimeError("FFmpeg could not render the selected clip. Check the source and caption settings.")
        output_path.unlink(missing_ok=True)
        cpu_args, _ = _encoder_args(ffmpeg, allow_hardware=False)
        result = subprocess.run(
            [*common, *cpu_args, str(output_path)],
            capture_output=True,
            text=True,
            timeout=max(1800, int(duration * 60)),
            check=False,
        )
        encoder_name = "cpu-fallback"
    if result.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
        output_path.unlink(missing_ok=True)
        raise RuntimeError("FFmpeg could not render the selected clip. Check the source and caption settings.")
    return output_width, output_height, encoder_name
