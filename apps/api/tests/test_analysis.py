"""Transcript boundary and local ranking behavior."""

from app.services.analysis import generate_candidates, snap_to_sentence_boundaries


def _word_timestamps() -> list[dict[str, float | str]]:
    phrases = [
        (0.0, ["How", " do", " you", " build", " a", " habit", " that", " actually", " lasts?"]),
        (
            5.0,
            ["The", " secret", " is", " to", " make", " the", " first", " step", " feel", " easy."],
        ),
        (
            10.0,
            [
                "That",
                " changed",
                " everything",
                " and",
                " made",
                " my",
                " best",
                " work",
                " possible!",
            ],
        ),
    ]
    words: list[dict[str, float | str]] = []
    for start, tokens in phrases:
        for index, token in enumerate(tokens):
            word_start = start + index * 0.45
            words.append({"start": word_start, "end": word_start + 0.35, "text": token})
    return words


def test_candidates_use_complete_sentence_boundaries_and_score_hooks() -> None:
    words = _word_timestamps()
    candidates = generate_candidates(
        words,
        clip_length=15,
        max_clips=5,
        scene_changes=[8.0],
        energy_peaks=[6.0, 8.0],
        silences=[],
    )

    assert candidates
    assert candidates[0]["start"] == 0.0
    assert candidates[0]["end"] == words[-1]["end"]
    assert candidates[0]["virality_score"] >= 50
    assert candidates[0]["reason"]


def test_user_adjustments_snap_to_sentence_edges() -> None:
    words = _word_timestamps()

    start, end = snap_to_sentence_boundaries(1.0, 14.0, words)

    assert start == words[0]["start"]
    assert end == words[-1]["end"]
