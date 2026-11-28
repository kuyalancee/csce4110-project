"""Input validation, sanitization, and preset management for LCS Explorer."""

from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

MAX_GUI_LENGTH: int = 40
MAX_BENCHMARK_LENGTH: int = 2500

ValidationMode = Literal["gui", "benchmark"]


class ValidationError(ValueError):
    """Raised when user-supplied sequence input fails validation rules."""


@dataclass(frozen=True, slots=True)
class GUIPreset:
    """Preset sequence pair intended for interactive DP table visualization."""

    preset_id: str
    name: str
    seq_x: str
    seq_y: str
    description: str


@dataclass(frozen=True, slots=True)
class BenchmarkPreset:
    """Preset specification for generating large benchmark sequence pairs."""

    preset_id: str
    label: str
    length_x: int
    length_y: int
    seed: int
    alphabet: str


def default_presets_path() -> Path:
    """Return the repository-relative path to data/presets.json."""
    return Path(__file__).resolve().parent.parent / "data" / "presets.json"


def validate_sequence(
    seq: object,
    name: str = "Sequence",
    *,
    max_length: int = MAX_GUI_LENGTH,
    allow_empty: bool = False,
    strip_whitespace: bool = True,
    allow_internal_whitespace: bool = False,
) -> str:
    """Validate and sanitize a single input sequence.

    Time complexity: O(L) where L is len(seq).
    Space complexity: O(L) for the sanitized string copy.
    """
    if not isinstance(seq, str):
        raise ValidationError(f"{name} must be a text string.")

    cleaned = seq.strip() if strip_whitespace else seq

    if not cleaned and not allow_empty:
        raise ValidationError(f"{name} cannot be empty. Enter at least 1 character.")

    if len(cleaned) > max_length:
        raise ValidationError(
            f"{name} length ({len(cleaned)}) exceeds the maximum limit of "
            f"{max_length} characters."
        )

    for ch in cleaned:
        if ch in ("\r", "\n", "\t", "\v", "\f") or not ch.isprintable():
            raise ValidationError(
                f"{name} contains unsupported control or non-printable characters."
            )
        if not allow_internal_whitespace and ch.isspace():
            raise ValidationError(
                f"{name} must not contain spaces. Remove whitespace between characters."
            )

    return cleaned


def validate_sequence_pair(
    seq_x: object,
    seq_y: object,
    *,
    mode: ValidationMode = "gui",
    allow_empty: bool = False,
    strip_whitespace: bool = True,
    allow_internal_whitespace: bool = False,
) -> tuple[str, str]:
    """Validate both sequences using mode-appropriate length constraints.

    Time complexity: O(m + n)
    Space complexity: O(m + n)
    """
    if mode == "gui":
        max_len = MAX_GUI_LENGTH
    elif mode == "benchmark":
        max_len = MAX_BENCHMARK_LENGTH
    else:
        raise ValidationError(f"Unsupported validation mode: {mode!r}.")

    valid_x = validate_sequence(
        seq_x,
        name="Sequence X",
        max_length=max_len,
        allow_empty=allow_empty,
        strip_whitespace=strip_whitespace,
        allow_internal_whitespace=allow_internal_whitespace,
    )
    valid_y = validate_sequence(
        seq_y,
        name="Sequence Y",
        max_length=max_len,
        allow_empty=allow_empty,
        strip_whitespace=strip_whitespace,
        allow_internal_whitespace=allow_internal_whitespace,
    )
    return valid_x, valid_y


def generate_sequence(
    length: int,
    alphabet: str = "ACGT",
    seed: int | None = None,
) -> str:
    """Generate a deterministic pseudo-random sequence over the given alphabet.

    Time complexity: O(length)
    Space complexity: O(length)
    """
    if length < 0:
        raise ValidationError("Sequence length must be non-negative.")
    if length > MAX_BENCHMARK_LENGTH:
        raise ValidationError(
            f"Requested length ({length}) exceeds maximum benchmark length "
            f"({MAX_BENCHMARK_LENGTH})."
        )
    if not alphabet:
        raise ValidationError("Alphabet must contain at least one character.")

    rng = random.Random(seed)
    return "".join(rng.choice(alphabet) for _ in range(length))


def generate_benchmark_pair(
    length_x: int,
    length_y: int,
    alphabet: str = "ACGT",
    seed: int = 42,
) -> tuple[str, str]:
    """Generate a reproducible pair of sequences for complexity benchmarking.

    Time complexity: O(length_x + length_y)
    Space complexity: O(length_x + length_y)
    """
    seq_x = generate_sequence(length_x, alphabet=alphabet, seed=seed)
    seq_y = generate_sequence(length_y, alphabet=alphabet, seed=seed + 1000)
    return seq_x, seq_y


def load_presets(
    presets_path: Path | str | None = None,
) -> tuple[list[GUIPreset], list[BenchmarkPreset]]:
    """Load GUI and benchmark presets from JSON configuration.

    Time complexity: O(P) where P is total preset payload size.
    Space complexity: O(P)
    """
    path = Path(presets_path) if presets_path is not None else default_presets_path()
    if not path.exists():
        raise FileNotFoundError(f"Preset configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        raw = json.load(handle)

    gui_presets = [
        GUIPreset(
            preset_id=item["id"],
            name=item["name"],
            seq_x=item["seq_x"],
            seq_y=item["seq_y"],
            description=item.get("description", ""),
        )
        for item in raw.get("gui_presets", [])
    ]

    benchmark_presets = [
        BenchmarkPreset(
            preset_id=item["id"],
            label=item["label"],
            length_x=int(item["length_x"]),
            length_y=int(item["length_y"]),
            seed=int(item.get("seed", 42)),
            alphabet=item.get("alphabet", "ACGT"),
        )
        for item in raw.get("benchmark_presets", [])
    ]

    return gui_presets, benchmark_presets
