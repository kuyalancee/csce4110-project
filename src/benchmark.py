"""Performance benchmarking and O(mn) complexity plotting for LCS Explorer."""

from __future__ import annotations

import statistics
import time
import tracemalloc
from dataclasses import dataclass
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from src.lcs_core import compute_lcs
from src.validator import (
    BenchmarkPreset,
    generate_benchmark_pair,
    load_presets,
)


@dataclass(frozen=True, slots=True)
class BenchmarkPoint:
    """Measured runtime, memory, and counter metrics for a single sequence pair."""

    label: str
    length_x: int
    length_y: int
    problem_size: int
    elapsed_seconds: float
    elapsed_ms: float
    peak_memory_bytes: int
    peak_memory_kb: float
    cells_computed: int
    char_comparisons: int
    lcs_length: int


@dataclass(frozen=True, slots=True)
class BenchmarkSuiteResult:
    """Aggregated benchmark measurements and O(mn) linear fit statistics."""

    points: list[BenchmarkPoint]
    time_scale_factor: float
    time_r_squared: float
    memory_scale_factor: float
    memory_r_squared: float


def _fit_linear_through_origin(xs: list[float], ys: list[float]) -> tuple[float, float]:
    """Fit y = c * x through the origin and return (c, R^2).

    Time complexity: O(k) where k is len(xs).
    Space complexity: O(1)
    """
    if not xs or len(xs) != len(ys):
        return 0.0, 0.0

    denom = sum(x * x for x in xs)
    if denom <= 0.0:
        return 0.0, 0.0

    slope = sum(x * y for x, y in zip(xs, ys)) / denom

    mean_y = sum(ys) / len(ys)
    ss_tot = sum((y - mean_y) ** 2 for y in ys)
    ss_res = sum((y - slope * x) ** 2 for x, y in zip(xs, ys))

    if ss_tot <= 0.0:
        r_squared = 1.0 if ss_res <= 0.0 else 0.0
    else:
        r_squared = max(0.0, 1.0 - (ss_res / ss_tot))

    return slope, r_squared


def benchmark_pair(
    seq_x: str,
    seq_y: str,
    label: str = "Custom",
    repeats: int = 3,
) -> BenchmarkPoint:
    """Measure pure DP execution time (perf_counter) and peak memory (tracemalloc).

    Timing is measured separately from tracemalloc tracing so allocator hooks do
    not distort the O(mn) runtime curve.

    Time complexity: O(repeats * m * n)
    Space complexity: O(m * n)
    """
    if repeats < 1:
        repeats = 1

    timings: list[float] = []
    last_result = None

    for _ in range(repeats):
        start = time.perf_counter()
        last_result = compute_lcs(
            seq_x,
            seq_y,
            record_steps=False,
            include_all_lcs=False,
        )
        end = time.perf_counter()
        timings.append(end - start)

    assert last_result is not None
    median_seconds = statistics.median(timings)

    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()
    else:
        tracemalloc.reset_peak()

    try:
        compute_lcs(seq_x, seq_y, record_steps=False, include_all_lcs=False)
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        if not was_tracing:
            tracemalloc.stop()

    m = len(seq_x)
    n = len(seq_y)

    return BenchmarkPoint(
        label=label,
        length_x=m,
        length_y=n,
        problem_size=m * n,
        elapsed_seconds=median_seconds,
        elapsed_ms=median_seconds * 1000.0,
        peak_memory_bytes=peak_bytes,
        peak_memory_kb=peak_bytes / 1024.0,
        cells_computed=last_result.metrics.cells_computed,
        char_comparisons=last_result.metrics.char_comparisons,
        lcs_length=last_result.lcs_length,
    )


def run_preset_benchmarks(
    presets: list[BenchmarkPreset] | None = None,
    extra_pair: tuple[str, str, str] | None = None,
    repeats: int = 3,
) -> BenchmarkSuiteResult:
    """Execute pure LCS benchmarks across preset sizes and compute O(mn) fits.

    Args:
        presets: Optional list of BenchmarkPreset entries. Defaults to data/presets.json.
        extra_pair: Optional (label, seq_x, seq_y) for the user's current input.
        repeats: Number of timing runs per input (median is reported).

    Time complexity: O(sum(m_k * n_k))
    Space complexity: O(max(m_k * n_k))
    """
    if presets is None:
        _, presets = load_presets()

    points: list[BenchmarkPoint] = []
    for preset in presets:
        seq_x, seq_y = generate_benchmark_pair(
            preset.length_x,
            preset.length_y,
            alphabet=preset.alphabet,
            seed=preset.seed,
        )
        points.append(
            benchmark_pair(
                seq_x,
                seq_y,
                label=preset.label,
                repeats=repeats,
            )
        )

    if extra_pair is not None:
        custom_label, custom_x, custom_y = extra_pair
        points.append(
            benchmark_pair(
                custom_x,
                custom_y,
                label=custom_label,
                repeats=repeats,
            )
        )

    points.sort(key=lambda pt: pt.problem_size)

    xs = [float(pt.problem_size) for pt in points]
    ys_time = [pt.elapsed_ms for pt in points]
    ys_mem = [pt.peak_memory_kb for pt in points]

    time_slope, time_r2 = _fit_linear_through_origin(xs, ys_time)
    mem_slope, mem_r2 = _fit_linear_through_origin(xs, ys_mem)

    return BenchmarkSuiteResult(
        points=points,
        time_scale_factor=time_slope,
        time_r_squared=time_r2,
        memory_scale_factor=mem_slope,
        memory_r_squared=mem_r2,
    )


def _format_cell_count(value: float, _pos: int) -> str:
    """Format large m * n cell counts compactly so x-axis tick labels stay uncrowded."""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M"
    if value >= 1_000:
        return f"{value / 1_000:.0f}k" if value % 1_000 == 0 else f"{value / 1_000:.1f}k"
    return f"{int(value)}"


def create_benchmark_figure(
    suite: BenchmarkSuiteResult,
    user_point: BenchmarkPoint | None = None,
    *,
    figsize: tuple[float, float] = (8.6, 3.4),
    dpi: int = 100,
) -> Figure:
    """Build a Matplotlib Figure comparing observed runtime and memory to O(mn).

    Uses Figure directly (no pyplot global state) so it embeds cleanly in Tkinter
    and exports cleanly in headless environments.
    """
    fig = Figure(figsize=figsize, dpi=dpi, layout="constrained")
    layout_engine = fig.get_layout_engine()
    if layout_engine is not None:
        layout_engine.set(w_pad=0.06, h_pad=0.06, wspace=0.06, hspace=0.04)

    ax_time = fig.add_subplot(1, 2, 1)
    ax_mem = fig.add_subplot(1, 2, 2)

    sizes = [pt.problem_size for pt in suite.points]
    times_ms = [pt.elapsed_ms for pt in suite.points]
    mems_kb = [pt.peak_memory_kb for pt in suite.points]

    if sizes:
        max_size = max(sizes)
        if user_point is not None:
            max_size = max(max_size, user_point.problem_size)
        line_xs = [0.0, float(max_size)]
    else:
        line_xs = [0.0, 1.0]

    x_formatter = FuncFormatter(_format_cell_count)

    # Runtime vs. theoretical c * (m * n)
    ax_time.plot(
        sizes,
        times_ms,
        marker="o",
        markersize=4.5,
        linewidth=1.5,
        color="#2563EB",
        label="Observed (ms)",
    )
    expected_times = [suite.time_scale_factor * x for x in line_xs]
    ax_time.plot(
        line_xs,
        expected_times,
        linestyle="--",
        linewidth=1.4,
        color="#DC2626",
        label=f"O(mn) fit (R^2={suite.time_r_squared:.3f})",
    )
    if user_point is not None:
        ax_time.scatter(
            [user_point.problem_size],
            [user_point.elapsed_ms],
            marker="*",
            s=85,
            linewidths=0.6,
            color="#F59E0B",
            edgecolors="#1F2937",
            zorder=5,
            label=f"Input ({user_point.length_x}x{user_point.length_y})",
        )

    ax_time.set_title("Runtime vs. O(mn) Scaling", fontsize=9.5, fontweight="bold", pad=6)
    ax_time.set_xlabel("Cells Computed (m * n)", fontsize=8.5)
    ax_time.set_ylabel("Runtime (ms)", fontsize=8.5)
    ax_time.xaxis.set_major_formatter(x_formatter)
    ax_time.tick_params(axis="both", labelsize=7.5)
    ax_time.grid(True, linestyle=":", alpha=0.6)
    ax_time.legend(
        loc="upper left",
        fontsize=7.2,
        framealpha=0.9,
        borderpad=0.35,
        labelspacing=0.25,
        handlelength=1.6,
    )

    # Peak memory vs. theoretical O(mn) space
    ax_mem.plot(
        sizes,
        mems_kb,
        marker="s",
        markersize=4.2,
        linewidth=1.5,
        color="#059669",
        label="Observed (KB)",
    )
    expected_mems = [suite.memory_scale_factor * x for x in line_xs]
    ax_mem.plot(
        line_xs,
        expected_mems,
        linestyle="--",
        linewidth=1.4,
        color="#7C3AED",
        label=f"O(mn) space (R^2={suite.memory_r_squared:.3f})",
    )
    if user_point is not None:
        ax_mem.scatter(
            [user_point.problem_size],
            [user_point.peak_memory_kb],
            marker="*",
            s=85,
            linewidths=0.6,
            color="#F59E0B",
            edgecolors="#1F2937",
            zorder=5,
            label=f"Input ({user_point.length_x}x{user_point.length_y})",
        )

    ax_mem.set_title("Peak Memory vs. O(mn) Space", fontsize=9.5, fontweight="bold", pad=6)
    ax_mem.set_xlabel("Cells Computed (m * n)", fontsize=8.5)
    ax_mem.set_ylabel("Memory (KB, tracemalloc)", fontsize=8.5)
    ax_mem.xaxis.set_major_formatter(x_formatter)
    ax_mem.tick_params(axis="both", labelsize=7.5)
    ax_mem.grid(True, linestyle=":", alpha=0.6)
    ax_mem.legend(
        loc="upper left",
        fontsize=7.2,
        framealpha=0.9,
        borderpad=0.35,
        labelspacing=0.25,
        handlelength=1.6,
    )

    return fig


def save_benchmark_plot(
    suite: BenchmarkSuiteResult,
    output_path: Path | str,
    user_point: BenchmarkPoint | None = None,
) -> Path:
    """Render and save the benchmark figure to disk without requiring a GUI display."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig = create_benchmark_figure(
        suite,
        user_point=user_point,
        figsize=(9.0, 3.6),
        dpi=130,
    )
    FigureCanvasAgg(fig)
    fig.savefig(path, dpi=130, bbox_inches="tight", pad_inches=0.12)
    return path
