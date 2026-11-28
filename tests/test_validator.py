"""Unit tests for src/validator.py covering input checks and preset loading."""

from __future__ import annotations

import pytest

from src.validator import (
    MAX_BENCHMARK_LENGTH,
    MAX_GUI_LENGTH,
    ValidationError,
    generate_benchmark_pair,
    load_presets,
    validate_sequence,
    validate_sequence_pair,
)


def test_validate_sequence_strips_outer_whitespace() -> None:
    """Outer whitespace is stripped while preserving sequence characters."""
    assert validate_sequence("  ABCBDAB  ", name="Sequence X") == "ABCBDAB"


@pytest.mark.parametrize("bad_input", ["", "   ", "\t  "])
def test_validate_sequence_rejects_empty_by_default(bad_input: str) -> None:
    """Empty and whitespace-only strings raise ValidationError when allow_empty=False."""
    with pytest.raises(ValidationError, match="cannot be empty"):
        validate_sequence(bad_input, name="Sequence X")


def test_validate_sequence_allows_empty_when_configured() -> None:
    """Empty string is accepted when allow_empty=True."""
    assert validate_sequence("   ", allow_empty=True) == ""


@pytest.mark.parametrize("bad_type", [None, 12345, ["A", "B"]])
def test_validate_sequence_rejects_non_string(bad_type: object) -> None:
    """Non-string inputs raise ValidationError."""
    with pytest.raises(ValidationError, match="text string"):
        validate_sequence(bad_type, name="Sequence X")


@pytest.mark.parametrize("bad_chars", ["AB\nCD", "AB\tCD", "AB\x00CD", "AB CD"])
def test_validate_sequence_rejects_control_or_internal_whitespace(bad_chars: str) -> None:
    """Control characters and internal spaces are rejected by default."""
    with pytest.raises(ValidationError):
        validate_sequence(bad_chars, name="Sequence Y")


def test_validate_sequence_pair_mode_limits() -> None:
    """GUI mode enforces MAX_GUI_LENGTH while benchmark mode allows up to MAX_BENCHMARK_LENGTH."""
    medium_x = "A" * (MAX_GUI_LENGTH + 1)
    medium_y = "B" * (MAX_GUI_LENGTH + 1)

    with pytest.raises(ValidationError, match=str(MAX_GUI_LENGTH)):
        validate_sequence_pair(medium_x, medium_y, mode="gui")

    valid_x, valid_y = validate_sequence_pair(medium_x, medium_y, mode="benchmark")
    assert len(valid_x) == MAX_GUI_LENGTH + 1
    assert len(valid_y) == MAX_GUI_LENGTH + 1

    too_long = "A" * (MAX_BENCHMARK_LENGTH + 1)
    with pytest.raises(ValidationError, match=str(MAX_BENCHMARK_LENGTH)):
        validate_sequence_pair(too_long, "ACGT", mode="benchmark")


def test_presets_load_and_validate_cleanly() -> None:
    """All configured GUI and benchmark presets load and obey validation limits."""
    gui_presets, bench_presets = load_presets()

    assert len(gui_presets) >= 4
    assert len(bench_presets) >= 5

    for preset in gui_presets:
        vx, vy = validate_sequence_pair(preset.seq_x, preset.seq_y, mode="gui")
        assert vx == preset.seq_x
        assert vy == preset.seq_y

    for bpreset in bench_presets:
        assert 1 <= bpreset.length_x <= MAX_BENCHMARK_LENGTH
        assert 1 <= bpreset.length_y <= MAX_BENCHMARK_LENGTH
        assert len(bpreset.alphabet) >= 1


def test_generate_benchmark_pair_is_deterministic() -> None:
    """Fixed seed produces identical reproducible sequences of exact requested lengths."""
    x1, y1 = generate_benchmark_pair(50, 60, alphabet="ACGT", seed=99)
    x2, y2 = generate_benchmark_pair(50, 60, alphabet="ACGT", seed=99)

    assert x1 == x2
    assert y1 == y2
    assert len(x1) == 50
    assert len(y1) == 60
    assert set(x1).issubset({"A", "C", "G", "T"})
    assert set(y1).issubset({"A", "C", "G", "T"})
