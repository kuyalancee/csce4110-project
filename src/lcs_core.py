"""Core dynamic programming implementation for Longest Common Subsequence (LCS).

This module is strictly decoupled from GUI and plotting libraries so it can be
tested headlessly and benchmarked cleanly.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Direction = Literal["diag", "up", "left"]
TracebackAction = Literal["match", "up", "left", "base"]


@dataclass(frozen=True, slots=True)
class DPStep:
    """Structured metadata for a single DP cell evaluation at 1-based (row, col)."""

    row: int
    col: int
    char_x: str
    char_y: str
    is_match: bool
    direction: Direction
    is_tie: bool
    formula: str
    value: int
    diag_val: int
    up_val: int
    left_val: int


@dataclass(frozen=True, slots=True)
class TracebackStep:
    """Single step along the primary traceback path from dp[m][n] to base case."""

    row: int
    col: int
    action: TracebackAction
    char: str | None
    value: int
    next_row: int | None
    next_col: int | None
    explanation: str


@dataclass(frozen=True, slots=True)
class LCSMetrics:
    """Exact instrumentation counters recorded during DP table construction."""

    length_x: int
    length_y: int
    cells_computed: int
    char_comparisons: int
    matches_count: int
    mismatches_count: int


@dataclass(slots=True)
class LCSResult:
    """Complete output of the tabulated LCS computation and traceback."""

    seq_x: str
    seq_y: str
    dp_table: list[list[int]]
    lcs_length: int
    lcs_string: str
    all_lcs: list[str]
    all_lcs_truncated: bool
    steps: list[DPStep]
    traceback_path: list[TracebackStep]
    metrics: LCSMetrics


def build_dp_table(
    seq_x: str,
    seq_y: str,
    record_steps: bool = True,
) -> tuple[list[list[int]], list[DPStep], LCSMetrics]:
    """Construct the (m+1) x (n+1) LCS dynamic programming table.

    Recurrence relation for 1-indexed characters X[i], Y[j]:
      - If X[i] == Y[j]: dp[i][j] = 1 + dp[i-1][j-1]
      - Else: dp[i][j] = max(dp[i-1][j], dp[i][j-1])

    Time complexity: O(m * n)
    Space complexity: O(m * n) for the DP table (plus O(m * n) when recording steps).
    """
    m = len(seq_x)
    n = len(seq_y)

    dp: list[list[int]] = [[0] * (n + 1) for _ in range(m + 1)]
    steps: list[DPStep] = []

    cells_computed = 0
    char_comparisons = 0
    matches_count = 0
    mismatches_count = 0

    for i in range(1, m + 1):
        char_x = seq_x[i - 1]
        row_curr = dp[i]
        row_prev = dp[i - 1]

        for j in range(1, n + 1):
            char_y = seq_y[j - 1]
            char_comparisons += 1
            cells_computed += 1

            diag_val = row_prev[j - 1]
            up_val = row_prev[j]
            left_val = row_curr[j - 1]

            if char_x == char_y:
                value = 1 + diag_val
                row_curr[j] = value
                matches_count += 1

                if record_steps:
                    formula = (
                        f"X[{i}]='{char_x}' == Y[{j}]='{char_y}' -> "
                        f"dp[{i}][{j}] = 1 + dp[{i - 1}][{j - 1}] = 1 + {diag_val} = {value}"
                    )
                    steps.append(
                        DPStep(
                            row=i,
                            col=j,
                            char_x=char_x,
                            char_y=char_y,
                            is_match=True,
                            direction="diag",
                            is_tie=False,
                            formula=formula,
                            value=value,
                            diag_val=diag_val,
                            up_val=up_val,
                            left_val=left_val,
                        )
                    )
            else:
                mismatches_count += 1
                is_tie = up_val == left_val
                if up_val >= left_val:
                    value = up_val
                    direction: Direction = "up"
                else:
                    value = left_val
                    direction = "left"

                row_curr[j] = value

                if record_steps:
                    tie_note = " (tie -> prefer top)" if is_tie else ""
                    formula = (
                        f"X[{i}]='{char_x}' != Y[{j}]='{char_y}' -> "
                        f"dp[{i}][{j}] = max(dp[{i - 1}][{j}]={up_val}, "
                        f"dp[{i}][{j - 1}]={left_val}) = {value}{tie_note}"
                    )
                    steps.append(
                        DPStep(
                            row=i,
                            col=j,
                            char_x=char_x,
                            char_y=char_y,
                            is_match=False,
                            direction=direction,
                            is_tie=is_tie,
                            formula=formula,
                            value=value,
                            diag_val=diag_val,
                            up_val=up_val,
                            left_val=left_val,
                        )
                    )

    metrics = LCSMetrics(
        length_x=m,
        length_y=n,
        cells_computed=cells_computed,
        char_comparisons=char_comparisons,
        matches_count=matches_count,
        mismatches_count=mismatches_count,
    )
    return dp, steps, metrics


def traceback_primary_lcs(
    seq_x: str,
    seq_y: str,
    dp: list[list[int]],
    record_path: bool = True,
) -> tuple[str, list[TracebackStep]]:
    """Trace back from dp[m][n] to construct a single valid LCS and its path.

    On a match X[i] == Y[j], moves diagonally to (i-1, j-1) and records the character.
    On a mismatch, moves toward the neighbor with the larger DP value (breaking ties
    deterministically toward the top neighbor dp[i-1][j]).

    Time complexity: O(m + n)
    Space complexity: O(m + n)
    """
    i = len(seq_x)
    j = len(seq_y)
    chars_reversed: list[str] = []
    path: list[TracebackStep] = []

    while i > 0 and j > 0:
        char_x = seq_x[i - 1]
        char_y = seq_y[j - 1]
        curr_val = dp[i][j]

        if char_x == char_y:
            chars_reversed.append(char_x)
            if record_path:
                path.append(
                    TracebackStep(
                        row=i,
                        col=j,
                        action="match",
                        char=char_x,
                        value=curr_val,
                        next_row=i - 1,
                        next_col=j - 1,
                        explanation=(
                            f"dp[{i}][{j}]={curr_val}: X[{i}]='{char_x}' == Y[{j}]='{char_y}', "
                            f"append '{char_x}' and move diagonally to ({i - 1}, {j - 1})"
                        ),
                    )
                )
            i -= 1
            j -= 1
        elif dp[i - 1][j] >= dp[i][j - 1]:
            if record_path:
                tie_msg = " (tie, choose top)" if dp[i - 1][j] == dp[i][j - 1] else ""
                path.append(
                    TracebackStep(
                        row=i,
                        col=j,
                        action="up",
                        char=None,
                        value=curr_val,
                        next_row=i - 1,
                        next_col=j,
                        explanation=(
                            f"dp[{i}][{j}]={curr_val}: X[{i}]='{char_x}' != Y[{j}]='{char_y}', "
                            f"top {dp[i - 1][j]} >= left {dp[i][j - 1]}{tie_msg}, move to ({i - 1}, {j})"
                        ),
                    )
                )
            i -= 1
        else:
            if record_path:
                path.append(
                    TracebackStep(
                        row=i,
                        col=j,
                        action="left",
                        char=None,
                        value=curr_val,
                        next_row=i,
                        next_col=j - 1,
                        explanation=(
                            f"dp[{i}][{j}]={curr_val}: X[{i}]='{char_x}' != Y[{j}]='{char_y}', "
                            f"left {dp[i][j - 1]} > top {dp[i - 1][j]}, move to ({i}, {j - 1})"
                        ),
                    )
                )
            j -= 1

    if record_path:
        path.append(
            TracebackStep(
                row=i,
                col=j,
                action="base",
                char=None,
                value=dp[i][j],
                next_row=None,
                next_col=None,
                explanation=f"Reached base case dp[{i}][{j}]=0; traceback complete.",
            )
        )

    chars_reversed.reverse()
    return "".join(chars_reversed), path


def reconstruct_all_lcs(
    seq_x: str,
    seq_y: str,
    dp: list[list[int]],
    max_results: int = 256,
) -> tuple[list[str], bool]:
    """Reconstruct all distinct valid LCS strings by branching on neighbor ties.

    Uses memoization on (i, j) subproblems and caps results at `max_results` to
    prevent combinatorial blowup on repetitive inputs.

    Time complexity: O(m * n + total output size)
    Space complexity: O(m * n + stored subsequences)
    """
    memo: dict[tuple[int, int], tuple[frozenset[str], bool]] = {}

    def _solve(i: int, j: int) -> tuple[frozenset[str], bool]:
        if i == 0 or j == 0:
            return frozenset({""}), False

        key = (i, j)
        if key in memo:
            return memo[key]

        if seq_x[i - 1] == seq_y[j - 1]:
            sub_results, truncated = _solve(i - 1, j - 1)
            ch = seq_x[i - 1]
            combined = frozenset(s + ch for s in sub_results)
            memo[key] = (combined, truncated)
            return memo[key]

        up_val = dp[i - 1][j]
        left_val = dp[i][j - 1]
        collected: set[str] = set()
        truncated = False

        if up_val >= left_val:
            up_set, up_trunc = _solve(i - 1, j)
            truncated = truncated or up_trunc
            for item in up_set:
                collected.add(item)
                if len(collected) >= max_results:
                    truncated = True
                    break

        if left_val >= up_val and not (len(collected) >= max_results):
            left_set, left_trunc = _solve(i, j - 1)
            truncated = truncated or left_trunc
            for item in left_set:
                collected.add(item)
                if len(collected) >= max_results:
                    truncated = True
                    break

        result = (frozenset(collected), truncated)
        memo[key] = result
        return result

    all_set, is_truncated = _solve(len(seq_x), len(seq_y))
    return sorted(all_set), is_truncated


def compute_lcs(
    seq_x: str,
    seq_y: str,
    record_steps: bool = True,
    include_all_lcs: bool = True,
    max_all_lcs: int = 256,
) -> LCSResult:
    """Run full tabulated LCS construction, primary traceback, and optional multi-LCS.

    Time complexity: O(m * n) for DP + O(m + n) for primary traceback.
    Space complexity: O(m * n).
    """
    dp, steps, metrics = build_dp_table(seq_x, seq_y, record_steps=record_steps)
    lcs_string, traceback_path = traceback_primary_lcs(
        seq_x,
        seq_y,
        dp,
        record_path=record_steps,
    )

    if include_all_lcs:
        all_lcs, all_lcs_truncated = reconstruct_all_lcs(
            seq_x,
            seq_y,
            dp,
            max_results=max_all_lcs,
        )
    else:
        all_lcs = [lcs_string]
        all_lcs_truncated = False

    return LCSResult(
        seq_x=seq_x,
        seq_y=seq_y,
        dp_table=dp,
        lcs_length=dp[len(seq_x)][len(seq_y)],
        lcs_string=lcs_string,
        all_lcs=all_lcs,
        all_lcs_truncated=all_lcs_truncated,
        steps=steps,
        traceback_path=traceback_path,
        metrics=metrics,
    )
