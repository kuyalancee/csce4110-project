"""Unit tests for src/benchmark.py covering metrics, O(mn) fits, and plotting."""

from __future__ import annotations

from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg

from src.benchmark import (
    benchmark_pair,
    create_benchmark_figure,
    run_preset_benchmarks,
    save_benchmark_plot,
)
from src.validator import BenchmarkPreset, generate_benchmark_pair


def test_benchmark_pair_records_exact_counters_and_metrics() -> None:
    """Verify benchmark_pair captures exact counters, timing, and tracemalloc memory."""
    seq_x, seq_y = generate_benchmark_pair(40, 35, seed=7)
    point = benchmark_pair(seq_x, seq_y, label="Test 40x35", repeats=2)

    assert point.length_x == 40
    assert point.length_y == 35
    assert point.problem_size == 40 * 35
    assert point.cells_computed == 40 * 35
    assert point.char_comparisons == 40 * 35
    assert point.elapsed_seconds > 0.0
    assert point.elapsed_ms > 0.0
    assert point.peak_memory_bytes > 0
    assert point.peak_memory_kb > 0.0
    assert 0 <= point.lcs_length <= 35


def test_run_preset_benchmarks_and_plot_export(tmp_path: Path) -> None:
    """Verify scaling suite execution and headless Matplotlib PNG generation."""
    small_presets = [
        BenchmarkPreset("p20", "n=20", 20, 20, 1, "ACGT"),
        BenchmarkPreset("p40", "n=40", 40, 40, 2, "ACGT"),
        BenchmarkPreset("p80", "n=80", 80, 80, 3, "ACGT"),
    ]
    custom_x, custom_y = generate_benchmark_pair(30, 30, seed=11)
    suite = run_preset_benchmarks(
        presets=small_presets,
        extra_pair=("Custom 30x30", custom_x, custom_y),
        repeats=2,
    )

    assert len(suite.points) == 4
    assert [p.problem_size for p in suite.points] == sorted(
        p.problem_size for p in suite.points
    )
    assert suite.time_scale_factor > 0.0
    assert 0.0 <= suite.time_r_squared <= 1.0
    assert suite.memory_scale_factor > 0.0
    assert 0.0 <= suite.memory_r_squared <= 1.0

    fig = create_benchmark_figure(suite, user_point=suite.points[1])
    assert len(fig.axes) == 2
    assert fig.axes[0].get_title() == "Runtime vs. O(mn) Scaling"
    assert fig.axes[1].get_title() == "Peak Memory vs. O(mn) Space"
    canvas = FigureCanvasAgg(fig)
    canvas.draw()

    out_png = tmp_path / "bench_plot.png"
    saved_path = save_benchmark_plot(suite, out_png, user_point=suite.points[1])
    assert saved_path.exists()
    assert saved_path.stat().st_size > 1000
