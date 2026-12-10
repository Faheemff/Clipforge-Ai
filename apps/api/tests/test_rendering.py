"""Subtitle formatting tests that do not require an FFmpeg installation."""

from pathlib import Path

from app.services.rendering import _hdr_encoder_args, write_ass_captions


def test_karaoke_captions_write_timed_ass_events(tmp_path: Path) -> None:
    output = tmp_path / "captions.ass"
    words: list[dict[str, object]] = [
        {"start": 2.0, "end": 2.4, "text": "Try"},
        {"start": 2.5, "end": 3.0, "text": "this."},
    ]

    write_ass_captions(
        words,
        2.0,
        3.0,
        output,
        style="karaoke",
        font="DejaVu Sans",
        color="#AABBCC",
        position="bottom",
        video_width=1080,
        video_height=1920,
    )

    text = output.read_text(encoding="utf-8")
    assert "&H00CCBBAA" in text
    assert "{\\k40}Try" in text
    assert "{\\k50}this." in text


def test_hdr_encoder_preserves_pq_and_uses_ten_bit_hevc() -> None:
    args = _hdr_encoder_args({"primaries": "bt2020", "transfer": "smpte2084", "matrix": "bt2020nc"})

    assert args[args.index("-c:v") + 1] == "libx265"
    assert args[args.index("-pix_fmt") + 1] == "yuv420p10le"
    assert args[args.index("-color_trc") + 1] == "smpte2084"
    assert "hdr10=1" in args[args.index("-x265-params") + 1]


def test_hdr_render_rejects_an_sdr_download() -> None:
    import pytest

    with pytest.raises(RuntimeError, match="not a supported BT.2020"):
        _hdr_encoder_args({"primaries": "bt709", "transfer": "bt709", "matrix": "bt709"})
