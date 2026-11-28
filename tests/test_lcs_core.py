"""Unit tests for src/lcs_core.py covering textbook cases, edge cases, and invariants."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from src.lcs_core import compute_lcs


def _is_subsequence(candidate: str, sequence: str) -> bool:
    """Return True if candidate is a subsequence of sequence."""
    it = iter(sequence)
    return all(ch in it for ch in candidate)


def test_clrs_textbook_example() -> None:
    """Verify classic CLRS input ABCBDAB vs BDCABA produces length 4 and all 3 LCS."""
    seq_x = "ABCBDAB"
    seq_y = "BDCABA"
    result = compute_lcs(seq_x, seq_y)

    assert result.lcs_length == 4
    assert result.lcs_string in {"BCBA", "BCAB", "BDAB"}
    assert set(result.all_lcs) == {"BCBA", "BCAB", "BDAB"}
    assert not result.all_lcs_truncated

    assert result.metrics.cells_computed == len(seq_x) * len(seq_y)
    assert result.metrics.char_comparisons == len(seq_x) * len(seq_y)
    assert (
        result.metrics.matches_count + result.metrics.mismatches_count
        == result.metrics.cells_computed
    )


@pytest.mark.parametrize(
    ("seq_x", "seq_y", "expected_len", "expected_lcs_set"),
    [
        ("AGGTAB", "GXTXAYB", 4, {"GTAB"}),
        ("XMJYAUZ", "MZJAWXU", 4, {"MJAU"}),
        ("ALGORITHM", "ALGORITHM", 9, {"ALGORITHM"}),
        ("ABCDEF", "UVWXYZ", 0, {""}),
        ("A", "A", 1, {"A"}),
        ("A", "B", 0, {""}),
    ],
)
def test_known_examples_and_edge_cases(
    seq_x: str,
    seq_y: str,
    expected_len: int,
    expected_lcs_set: set[str],
) -> None:
    """Verify correctness across textbook, identical, disjoint, and single-char inputs."""
    result = compute_lcs(seq_x, seq_y)

    assert result.lcs_length == expected_len
    assert result.lcs_string in expected_lcs_set
    assert set(result.all_lcs) == expected_lcs_set
    assert len(result.lcs_string) == expected_len
    assert _is_subsequence(result.lcs_string, seq_x)
    assert _is_subsequence(result.lcs_string, seq_y)

    assert result.metrics.cells_computed == len(seq_x) * len(seq_y)
    assert result.metrics.char_comparisons == len(seq_x) * len(seq_y)


@pytest.mark.parametrize(
    ("seq_x", "seq_y"),
    [
        ("", ""),
        ("ABCBDAB", ""),
        ("", "BDCABA"),
    ],
)
def test_empty_string_edges(seq_x: str, seq_y: str) -> None:
    """Verify empty inputs produce 0-initialized tables and zero counters."""
    result = compute_lcs(seq_x, seq_y)

    assert result.lcs_length == 0
    assert result.lcs_string == ""
    assert result.all_lcs == [""]
    assert result.metrics.cells_computed == 0
    assert result.metrics.char_comparisons == 0
    assert len(result.dp_table) == len(seq_x) + 1
    assert len(result.dp_table[0]) == len(seq_y) + 1
    assert all(val == 0 for row in result.dp_table for val in row)
    assert result.steps == []


def test_dp_table_dimensions_and_step_metadata() -> None:
    """Verify DP table base zeros, step count, recurrence formulas, and cell values."""
    seq_x = "ABCB"
    seq_y = "BDCB"
    result = compute_lcs(seq_x, seq_y)

    m, n = len(seq_x), len(seq_y)
    dp = result.dp_table

    assert len(dp) == m + 1
    assert all(len(row) == n + 1 for row in dp)
    assert all(dp[0][j] == 0 for j in range(n + 1))
    assert all(dp[i][0] == 0 for i in range(m + 1))
    assert len(result.steps) == m * n

    for step in result.steps:
        assert 1 <= step.row <= m
        assert 1 <= step.col <= n
        assert step.value == dp[step.row][step.col]
        assert f"dp[{step.row}][{step.col}]" in step.formula

        if seq_x[step.row - 1] == seq_y[step.col - 1]:
            assert step.is_match is True
            assert step.direction == "diag"
            assert step.value == 1 + dp[step.row - 1][step.col - 1]
        else:
            assert step.is_match is False
            assert step.direction in {"up", "left"}
            assert step.value == max(dp[step.row - 1][step.col], dp[step.row][step.col - 1])


def test_traceback_path_validity() -> None:
    """Verify traceback starts at (m, n), transitions validly, and ends at base case."""
    seq_x = "ABCBDAB"
    seq_y = "BDCABA"
    result = compute_lcs(seq_x, seq_y)

    path = result.traceback_path
    assert path[0].row == len(seq_x)
    assert path[0].col == len(seq_y)
    assert path[-1].action == "base"
    assert path[-1].row == 0 or path[-1].col == 0

    reconstructed_chars = []
    for idx, step in enumerate(path[:-1]):
        nxt = path[idx + 1]
        assert step.next_row == nxt.row
        assert step.next_col == nxt.col
        if step.action == "match":
            assert nxt.row == step.row - 1 and nxt.col == step.col - 1
            assert step.char == seq_x[step.row - 1] == seq_y[step.col - 1]
            reconstructed_chars.append(step.char)
        elif step.action == "up":
            assert nxt.row == step.row - 1 and nxt.col == step.col
        elif step.action == "left":
            assert nxt.row == step.row and nxt.col == step.col - 1

    reconstructed_chars.reverse()
    assert "".join(reconstructed_chars) == result.lcs_string


def test_fast_mode_matches_full_mode() -> None:
    """Verify record_steps=False and include_all_lcs=False matches full output."""
    seq_x = "GATTACA"
    seq_y = "GCATGCU"

    full = compute_lcs(seq_x, seq_y, record_steps=True, include_all_lcs=True)
    fast = compute_lcs(seq_x, seq_y, record_steps=False, include_all_lcs=False)

    assert fast.dp_table == full.dp_table
    assert fast.lcs_length == full.lcs_length
    assert fast.lcs_string == full.lcs_string
    assert fast.metrics == full.metrics
    assert fast.steps == []
    assert fast.traceback_path == []


def test_lcs_core_has_no_gui_or_plotting_imports() -> None:
    """Enforce architectural boundary: src/lcs_core.py must not import tkinter or matplotlib."""
    core_path = Path(__file__).resolve().parent.parent / "src" / "lcs_core.py"
    tree = ast.parse(core_path.read_text(encoding="utf-8"))

    imported_roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_roots.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported_roots.add(node.module.split(".")[0])

    assert "tkinter" not in imported_roots
    assert "matplotlib" not in imported_roots
