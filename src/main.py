"""Application entry point for Longest Common Subsequence (LCS) Explorer."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Allow running directly as `python src/main.py` from the repository root.
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))


def _run_cli_benchmark(output_plot: str | None) -> int:
    """Execute the preset benchmark suite headlessly and print a summary table."""
    from src.benchmark import run_preset_benchmarks, save_benchmark_plot

    suite = run_preset_benchmarks()
    print("LCS Explorer Headless Benchmark Summary")
    print("-" * 82)
    print(f"{'Preset':<24} {'m':>5} {'n':>5} {'m*n':>9} {'Cells':>9} {'Time(ms)':>10} {'Mem(KB)':>10}")
    print("-" * 82)
    for pt in suite.points:
        print(
            f"{pt.label:<24} {pt.length_x:>5} {pt.length_y:>5} "
            f"{pt.problem_size:>9} {pt.cells_computed:>9} "
            f"{pt.elapsed_ms:>10.3f} {pt.peak_memory_kb:>10.2f}"
        )
    print("-" * 82)
    print(f"Runtime O(mn) R^2 = {suite.time_r_squared:.4f}")
    print(f"Memory  O(mn) R^2 = {suite.memory_r_squared:.4f}")

    if output_plot:
        saved = save_benchmark_plot(suite, output_plot)
        print(f"Saved plot to {saved}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """Parse CLI flags and launch either the GUI or headless benchmark mode."""
    parser = argparse.ArgumentParser(
        description="Longest Common Subsequence (LCS) Explorer - CSCE 4110 Team 33"
    )
    parser.add_argument(
        "--benchmark",
        action="store_true",
        help="Run the preset benchmark suite in the terminal without launching the GUI.",
    )
    parser.add_argument(
        "--save-plot",
        type=str,
        default=None,
        help="Optional PNG output path when running with --benchmark.",
    )
    args = parser.parse_args(argv)

    if args.benchmark:
        return _run_cli_benchmark(args.save_plot)

    from src.gui import launch_gui

    launch_gui()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
