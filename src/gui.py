"""Tkinter graphical interface for LCS Explorer (CSCE 4110 Team 33).

Consumes structured DPStep, TracebackStep, and BenchmarkSuiteResult objects
from lcs_core.py, validator.py, and benchmark.py without embedding algorithm
logic inside GUI callbacks.
"""

from __future__ import annotations

import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Optional

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from src.benchmark import (
    BenchmarkPoint,
    BenchmarkSuiteResult,
    benchmark_pair,
    create_benchmark_figure,
    run_preset_benchmarks,
    save_benchmark_plot,
)
from src.lcs_core import DPStep, LCSResult, TracebackStep, compute_lcs
from src.validator import (
    BenchmarkPreset,
    GUIPreset,
    ValidationError,
    load_presets,
    validate_sequence_pair,
)


class LCSExplorerApp:
    """Main Tkinter application managing DP visualization and O(mn) benchmarks."""

    # Palette constants for DP table cell states
    COLOR_HEADER_BG = "#1E293B"
    COLOR_HEADER_FG = "#F8FAFC"
    COLOR_BASE_BG = "#E2E8F0"
    COLOR_UNCOMPUTED_BG = "#F8FAFC"
    COLOR_MATCH_BG = "#D1FAE5"
    COLOR_MATCH_FG = "#065F46"
    COLOR_MISMATCH_BG = "#FEF3C7"
    COLOR_MISMATCH_FG = "#92400E"
    COLOR_ACTIVE_BORDER = "#2563EB"
    COLOR_NEIGHBOR_DIAG = "#059669"
    COLOR_NEIGHBOR_OTHER = "#D97706"
    COLOR_TRACE_HOP_BG = "#DDD6FE"
    COLOR_TRACE_MATCH_BG = "#6EE7B7"
    COLOR_TRACE_BORDER = "#4338CA"
    COLOR_GRID_LINE = "#CBD5E1"

    def __init__(self, root: tk.Tk) -> None:
        """Initialize the application window, state, and widgets."""
        self.root = root
        self.root.title("Longest Common Subsequence (LCS) Explorer - CSCE 4110 Team 33")
        self.root.resizable(True, True)

        self._dpi_scale: float = max(1.0, float(self.root.winfo_fpixels("1i")) / 96.0)
        self._configure_window_geometry()
        self._configure_style()

        self.gui_presets, self.benchmark_presets = load_presets()

        # Visualizer runtime state
        self.current_result: Optional[LCSResult] = None
        self.current_bench_point: Optional[BenchmarkPoint] = None
        self.dp_step_index: int = 0
        self.tb_step_index: int = 0
        self.is_animating_dp: bool = False
        self.is_animating_tb: bool = False
        self._after_id: Optional[str] = None

        # Canvas cell item lookup: (row, col) -> (rect_id, val_text_id, arrow_text_id)
        self._cell_items: dict[tuple[int, int], tuple[int, int, int]] = {}
        self._cell_width: int = 48
        self._cell_height: int = 42

        # Benchmark tab state
        self.last_suite_result: Optional[BenchmarkSuiteResult] = None
        self.last_user_point: Optional[BenchmarkPoint] = None
        self._mpl_canvas: Optional[FigureCanvasTkAgg] = None

        self._build_layout()
        self._load_default_preset()

    def _configure_window_geometry(self) -> None:
        """Size and center the window dynamically to fit the active screen and DPI."""
        screen_w = max(640, self.root.winfo_screenwidth())
        screen_h = max(480, self.root.winfo_screenheight())

        target_w = int(1120 * self._dpi_scale)
        target_h = int(740 * self._dpi_scale)

        init_w = min(target_w, max(560, int(screen_w * 0.88)))
        init_h = min(target_h, max(440, int(screen_h * 0.84)))

        pos_x = max(0, (screen_w - init_w) // 2)
        pos_y = max(0, (screen_h - init_h) // 2)
        self.root.geometry(f"{init_w}x{init_h}+{pos_x}+{pos_y}")

        min_w = min(int(620 * self._dpi_scale), max(360, int(screen_w * 0.65)))
        min_h = min(int(420 * self._dpi_scale), max(300, int(screen_h * 0.65)))
        self.root.minsize(min_w, min_h)

    def _configure_style(self) -> None:
        """Configure ttk widget styles for a clean desktop appearance."""
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        style.configure("Title.TLabel", font=("Segoe UI", 12, "bold"))
        style.configure("Section.TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("MetricKey.TLabel", font=("Segoe UI", 9, "bold"), foreground="#334155")
        style.configure("MetricVal.TLabel", font=("Consolas", 10), foreground="#0F172A")
        style.configure("Error.TLabel", font=("Segoe UI", 9, "bold"), foreground="#B91C1C")
        style.configure("Status.TLabel", font=("Segoe UI", 9), foreground="#0F172A")

    def _build_layout(self) -> None:
        """Build the two-tab Notebook layout."""
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        self.visualizer_tab = ttk.Frame(self.notebook)
        self.benchmark_tab = ttk.Frame(self.notebook)

        self.notebook.add(self.visualizer_tab, text="  DP Visualizer & Traceback  ")
        self.notebook.add(self.benchmark_tab, text="  Complexity & O(mn) Benchmarks  ")

        self._build_visualizer_tab()
        self._build_benchmark_tab()

    # ------------------------------------------------------------------
    # Tab 1: DP Visualizer & Traceback
    # ------------------------------------------------------------------
    def _build_visualizer_tab(self) -> None:
        """Construct controls, scrollable DP grid canvas, and inspection panels."""
        top_frame = ttk.LabelFrame(
            self.visualizer_tab,
            text="Sequences & Presets",
            style="Section.TLabelframe",
            padding=8,
        )
        top_frame.pack(fill=tk.X, padx=6, pady=(6, 4))
        top_frame.columnconfigure(1, weight=1)
        top_frame.columnconfigure(3, weight=1)

        # Row 0: Input fields and Load button
        ttk.Label(top_frame, text="Sequence X:").grid(row=0, column=0, sticky=tk.W, padx=(0, 4), pady=(0, 4))
        self.seq_x_var = tk.StringVar()
        self.seq_x_entry = ttk.Entry(top_frame, textvariable=self.seq_x_var, width=16, font=("Consolas", 10))
        self.seq_x_entry.grid(row=0, column=1, sticky=tk.EW, padx=(0, 10), pady=(0, 4))

        ttk.Label(top_frame, text="Sequence Y:").grid(row=0, column=2, sticky=tk.W, padx=(0, 4), pady=(0, 4))
        self.seq_y_var = tk.StringVar()
        self.seq_y_entry = ttk.Entry(top_frame, textvariable=self.seq_y_var, width=16, font=("Consolas", 10))
        self.seq_y_entry.grid(row=0, column=3, sticky=tk.EW, padx=(0, 10), pady=(0, 4))

        self.load_btn = ttk.Button(top_frame, text="Load & Validate", command=self.load_sequences)
        self.load_btn.grid(row=0, column=4, sticky=tk.E, pady=(0, 4))

        # Row 1: Preset selector
        ttk.Label(top_frame, text="Preset:").grid(row=1, column=0, sticky=tk.W, padx=(0, 4))
        self.preset_var = tk.StringVar()
        preset_names = [p.name for p in self.gui_presets]
        self.preset_combo = ttk.Combobox(
            top_frame,
            textvariable=self.preset_var,
            values=preset_names,
            state="readonly",
            width=24,
        )
        self.preset_combo.grid(row=1, column=1, columnspan=4, sticky=tk.EW)
        self.preset_combo.bind("<<ComboboxSelected>>", self._on_preset_selected)

        # Row 2: Validation error banner
        self.error_var = tk.StringVar(value="")
        self.error_label = ttk.Label(top_frame, textvariable=self.error_var, style="Error.TLabel")
        self.error_label.grid(row=2, column=0, columnspan=5, sticky=tk.W, pady=(4, 0))
        top_frame.bind(
            "<Configure>",
            lambda e: self.error_label.configure(wraplength=max(240, e.width - 24)),
        )

        # Playback controls bar (two compact rows so narrow windows shrink cleanly)
        ctrl_frame = ttk.Frame(self.visualizer_tab, padding=(6, 4))
        ctrl_frame.pack(fill=tk.X)

        btn_row = ttk.Frame(ctrl_frame)
        btn_row.pack(fill=tk.X)

        self.step_btn = ttk.Button(btn_row, text="Step DP", command=self.step_dp)
        self.step_btn.pack(side=tk.LEFT, padx=(0, 4))

        self.run_btn = ttk.Button(btn_row, text="Run Animation", command=self.toggle_dp_animation)
        self.run_btn.pack(side=tk.LEFT, padx=4)

        self.complete_btn = ttk.Button(btn_row, text="Complete Table", command=self.complete_dp_table)
        self.complete_btn.pack(side=tk.LEFT, padx=4)

        ttk.Separator(btn_row, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)

        self.trace_btn = ttk.Button(btn_row, text="Trace Back", command=self.start_traceback_animation)
        self.trace_btn.pack(side=tk.LEFT, padx=4)

        self.step_trace_btn = ttk.Button(btn_row, text="Step Traceback", command=self.step_traceback)
        self.step_trace_btn.pack(side=tk.LEFT, padx=4)

        ttk.Separator(btn_row, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=6)

        self.reset_btn = ttk.Button(btn_row, text="Reset", command=self.reset_visualization)
        self.reset_btn.pack(side=tk.LEFT, padx=4)

        speed_row = ttk.Frame(ctrl_frame)
        speed_row.pack(fill=tk.X, pady=(4, 0))

        ttk.Label(speed_row, text="Delay (ms):").pack(side=tk.LEFT, padx=(0, 4))
        self.speed_var = tk.IntVar(value=200)
        self.speed_scale = ttk.Scale(
            speed_row,
            from_=30,
            to=700,
            variable=self.speed_var,
            orient=tk.HORIZONTAL,
            length=120,
        )
        self.speed_scale.pack(side=tk.LEFT, padx=4)
        self.speed_readout = ttk.Label(speed_row, text="200 ms", width=7)
        self.speed_readout.pack(side=tk.LEFT)
        self.speed_var.trace_add("write", self._update_speed_label)

        self.phase_var = tk.StringVar(value="Ready")
        ttk.Label(speed_row, textvariable=self.phase_var, style="MetricKey.TLabel").pack(
            side=tk.RIGHT, padx=4
        )

        # Main split pane: Left = DP grid, Right = Scrollable Details & Metrics
        paned = ttk.PanedWindow(self.visualizer_tab, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=6, pady=(2, 6))

        # Left pane (Canvas + legend)
        grid_container = ttk.Frame(paned)
        paned.add(grid_container, weight=3)

        canvas_frame = ttk.Frame(grid_container, relief=tk.SUNKEN, borderwidth=1)
        canvas_frame.pack(fill=tk.BOTH, expand=True)

        self.dp_canvas = tk.Canvas(canvas_frame, bg="#FFFFFF", highlightthickness=0, width=200, height=160)
        self.v_scroll = ttk.Scrollbar(canvas_frame, orient=tk.VERTICAL, command=self.dp_canvas.yview)
        self.h_scroll = ttk.Scrollbar(canvas_frame, orient=tk.HORIZONTAL, command=self.dp_canvas.xview)
        self.dp_canvas.configure(yscrollcommand=self.v_scroll.set, xscrollcommand=self.h_scroll.set)

        self.dp_canvas.grid(row=0, column=0, sticky="nsew")
        self.v_scroll.grid(row=0, column=1, sticky="ns")
        self.h_scroll.grid(row=1, column=0, sticky="ew")
        canvas_frame.rowconfigure(0, weight=1)
        canvas_frame.columnconfigure(0, weight=1)

        # Compact 2-row legend bar so narrow widths do not block shrinking
        legend_frame = ttk.Frame(grid_container, padding=(2, 4, 2, 2))
        legend_frame.pack(fill=tk.X)
        legend_items = [
            ("Base (0)", self.COLOR_BASE_BG),
            ("Match: 1 + diag", self.COLOR_MATCH_BG),
            ("Mismatch: max(top, left)", self.COLOR_MISMATCH_BG),
            ("Traceback Hop", self.COLOR_TRACE_HOP_BG),
            ("Traceback Match (LCS)", self.COLOR_TRACE_MATCH_BG),
        ]
        for idx, (label_text, bg_color) in enumerate(legend_items):
            row_idx, col_idx = divmod(idx, 3)
            item_box = ttk.Frame(legend_frame)
            item_box.grid(row=row_idx, column=col_idx, sticky=tk.W, padx=(0, 10), pady=1)
            tk.Label(
                item_box,
                text="  ",
                bg=bg_color,
                relief=tk.SOLID,
                borderwidth=1,
            ).pack(side=tk.LEFT, padx=(0, 4))
            ttk.Label(item_box, text=label_text).pack(side=tk.LEFT)

        # Right pane: vertically scrollable container so height can shrink freely
        side_outer = ttk.Frame(paned)
        paned.add(side_outer, weight=2)

        self.side_canvas = tk.Canvas(side_outer, highlightthickness=0, width=220, height=160)
        side_scroll = ttk.Scrollbar(side_outer, orient=tk.VERTICAL, command=self.side_canvas.yview)
        self.side_canvas.configure(yscrollcommand=side_scroll.set)
        self.side_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        side_scroll.pack(side=tk.RIGHT, fill=tk.Y)

        side_panel = ttk.Frame(self.side_canvas, padding=(4, 0, 4, 4))
        side_window_id = self.side_canvas.create_window((0, 0), window=side_panel, anchor="nw")

        def _on_side_canvas_configure(event: tk.Event[tk.Canvas]) -> None:
            self.side_canvas.itemconfigure(side_window_id, width=max(200, event.width))
            wrap = max(180, event.width - 36)
            self.rec_badge_label.configure(wraplength=wrap)
            self.rec_formula_label.configure(wraplength=wrap)
            self.tb_detail_label.configure(wraplength=wrap)

        def _on_side_panel_configure(_event: tk.Event[ttk.Frame]) -> None:
            self.side_canvas.configure(scrollregion=self.side_canvas.bbox("all"))

        self.side_canvas.bind("<Configure>", _on_side_canvas_configure)
        side_panel.bind("<Configure>", _on_side_panel_configure)

        # 1. Recurrence Equation Panel
        rec_frame = ttk.LabelFrame(
            side_panel,
            text="Active Recurrence & Step Decision",
            style="Section.TLabelframe",
            padding=8,
        )
        rec_frame.pack(fill=tk.X, pady=(0, 8))

        self.rec_badge_var = tk.StringVar(value="Waiting to start DP construction.")
        self.rec_badge_label = ttk.Label(
            rec_frame,
            textvariable=self.rec_badge_var,
            font=("Segoe UI", 10, "bold"),
            foreground="#1E293B",
            wraplength=260,
            justify=tk.LEFT,
        )
        self.rec_badge_label.pack(anchor=tk.W, fill=tk.X)

        self.rec_formula_var = tk.StringVar(
            value="Click 'Step DP' or 'Run Animation' to evaluate cells row by row."
        )
        self.rec_formula_label = ttk.Label(
            rec_frame,
            textvariable=self.rec_formula_var,
            font=("Consolas", 10),
            wraplength=260,
            justify=tk.LEFT,
        )
        self.rec_formula_label.pack(anchor=tk.W, fill=tk.X, pady=(6, 4))

        ttk.Label(
            rec_frame,
            text="General Recurrence:\n"
                 "  if X[i] == Y[j]: dp[i][j] = 1 + dp[i-1][j-1]\n"
                 "  else:            dp[i][j] = max(dp[i-1][j], dp[i][j-1])",
            font=("Consolas", 8),
            foreground="#475569",
            justify=tk.LEFT,
        ).pack(anchor=tk.W, pady=(4, 0))

        # 2. Traceback & Multi-LCS Panel
        tb_frame = ttk.LabelFrame(
            side_panel,
            text="Traceback & Reconstructed LCS",
            style="Section.TLabelframe",
            padding=8,
        )
        tb_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        len_row = ttk.Frame(tb_frame)
        len_row.pack(fill=tk.X)
        ttk.Label(len_row, text="LCS Length:", style="MetricKey.TLabel").pack(side=tk.LEFT)
        self.lcs_len_var = tk.StringVar(value="-")
        ttk.Label(len_row, textvariable=self.lcs_len_var, font=("Consolas", 12, "bold"), foreground="#1D4ED8").pack(
            side=tk.LEFT, padx=(6, 0)
        )

        prim_row = ttk.Frame(tb_frame)
        prim_row.pack(fill=tk.X, pady=(4, 4))
        ttk.Label(prim_row, text="Primary LCS:", style="MetricKey.TLabel").pack(side=tk.LEFT)
        self.lcs_str_var = tk.StringVar(value="-")
        ttk.Label(prim_row, textvariable=self.lcs_str_var, font=("Consolas", 12, "bold"), foreground="#047857").pack(
            side=tk.LEFT, padx=(6, 0)
        )

        self.tb_detail_var = tk.StringVar(value="Complete the DP table, then click 'Trace Back'.")
        self.tb_detail_label = ttk.Label(
            tb_frame,
            textvariable=self.tb_detail_var,
            font=("Segoe UI", 9),
            wraplength=260,
            justify=tk.LEFT,
            foreground="#334155",
        )
        self.tb_detail_label.pack(anchor=tk.W, fill=tk.X, pady=(2, 6))

        ttk.Label(tb_frame, text="All Valid LCS Strings (from Neighbor Ties):", style="MetricKey.TLabel").pack(
            anchor=tk.W
        )
        self.all_lcs_text = tk.Text(
            tb_frame,
            height=4,
            width=24,
            wrap=tk.WORD,
            font=("Consolas", 9),
            bg="#F8FAFC",
            relief=tk.SOLID,
            borderwidth=1,
            state=tk.DISABLED,
        )
        self.all_lcs_text.pack(fill=tk.BOTH, expand=True, pady=(4, 0))

        # 3. Instrumentation & Performance Metrics Panel
        metrics_frame = ttk.LabelFrame(
            side_panel,
            text="Instrumentation & Complexity Metrics",
            style="Section.TLabelframe",
            padding=8,
        )
        metrics_frame.pack(fill=tk.X)

        self.metric_vars = {
            "dims": tk.StringVar(value="-"),
            "cells": tk.StringVar(value="0"),
            "comparisons": tk.StringVar(value="0"),
            "matches": tk.StringVar(value="0 / 0"),
            "runtime": tk.StringVar(value="-"),
            "memory": tk.StringVar(value="-"),
        }
        metric_rows = [
            ("Table Dimensions (m+1 x n+1):", "dims"),
            ("Cells Computed:", "cells"),
            ("Character Comparisons:", "comparisons"),
            ("Matches / Mismatches:", "matches"),
            ("Pure DP Runtime (perf_counter):", "runtime"),
            ("Peak DP Memory (tracemalloc):", "memory"),
        ]
        for idx, (label_text, key) in enumerate(metric_rows):
            ttk.Label(metrics_frame, text=label_text, style="MetricKey.TLabel").grid(
                row=idx, column=0, sticky=tk.W, pady=2
            )
            ttk.Label(metrics_frame, textvariable=self.metric_vars[key], style="MetricVal.TLabel").grid(
                row=idx, column=1, sticky=tk.E, padx=(10, 0), pady=2
            )
        metrics_frame.columnconfigure(0, weight=1)

    # ------------------------------------------------------------------
    # Tab 2: Complexity & O(mn) Benchmarks
    # ------------------------------------------------------------------
    def _build_benchmark_tab(self) -> None:
        """Construct benchmark controls, results Treeview, and Matplotlib plot area."""
        ctrl_frame = ttk.LabelFrame(
            self.benchmark_tab,
            text="Benchmark Configuration (Pure DP via time.perf_counter & tracemalloc)",
            style="Section.TLabelframe",
            padding=8,
        )
        ctrl_frame.pack(fill=tk.X, padx=6, pady=(6, 4))

        opt_row = ttk.Frame(ctrl_frame)
        opt_row.pack(fill=tk.X)

        self.suite_mode_var = tk.StringVar(value="standard")
        ttk.Label(opt_row, text="Preset Batch:").pack(side=tk.LEFT, padx=(0, 6))
        ttk.Radiobutton(
            opt_row,
            text="Standard (n = 25..300)",
            variable=self.suite_mode_var,
            value="standard",
        ).pack(side=tk.LEFT, padx=4)
        ttk.Radiobutton(
            opt_row,
            text="Full Suite (n = 25..500)",
            variable=self.suite_mode_var,
            value="full",
        ).pack(side=tk.LEFT, padx=4)

        self.include_custom_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            opt_row,
            text="Include current Visualizer (X, Y)",
            variable=self.include_custom_var,
        ).pack(side=tk.LEFT, padx=(10, 4))

        action_row = ttk.Frame(ctrl_frame)
        action_row.pack(fill=tk.X, pady=(6, 0))

        self.run_bench_btn = ttk.Button(action_row, text="Run Benchmark Suite", command=self.run_benchmarks)
        self.run_bench_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.export_plot_btn = ttk.Button(
            action_row,
            text="Save Plot PNG...",
            command=self.export_benchmark_plot,
            state=tk.DISABLED,
        )
        self.export_plot_btn.pack(side=tk.LEFT, padx=4)

        self.bench_status_var = tk.StringVar(
            value="Click 'Run Benchmark Suite' to measure runtime and memory scaling against O(mn)."
        )
        ttk.Label(self.benchmark_tab, textvariable=self.bench_status_var, style="Status.TLabel").pack(
            anchor=tk.W, padx=10, pady=(2, 4)
        )

        # Scrollable vertical PanedWindow holding both table and Matplotlib charts
        bench_scroll_outer = ttk.Frame(self.benchmark_tab)
        bench_scroll_outer.pack(fill=tk.BOTH, expand=True, padx=6, pady=(0, 6))

        self.bench_scroll_canvas = tk.Canvas(
            bench_scroll_outer,
            highlightthickness=0,
            width=200,
            height=160,
        )
        bench_vscroll = ttk.Scrollbar(
            bench_scroll_outer,
            orient=tk.VERTICAL,
            command=self.bench_scroll_canvas.yview,
        )
        self.bench_scroll_canvas.configure(yscrollcommand=bench_vscroll.set)
        self.bench_scroll_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        bench_vscroll.pack(side=tk.RIGHT, fill=tk.Y)

        bench_paned = ttk.PanedWindow(self.bench_scroll_canvas, orient=tk.VERTICAL)
        bench_window_id = self.bench_scroll_canvas.create_window(
            (0, 0),
            window=bench_paned,
            anchor="nw",
        )
        min_bench_height = int(380 * self._dpi_scale)

        def _on_bench_canvas_configure(event: tk.Event[tk.Canvas]) -> None:
            target_h = max(event.height, min_bench_height)
            self.bench_scroll_canvas.itemconfigure(
                bench_window_id,
                width=max(240, event.width),
                height=target_h,
            )
            self.bench_scroll_canvas.configure(
                scrollregion=(0, 0, max(240, event.width), target_h)
            )

        self.bench_scroll_canvas.bind("<Configure>", _on_bench_canvas_configure)

        # Results Treeview with both vertical and horizontal scrollbars
        table_frame = ttk.Frame(bench_paned)
        bench_paned.add(table_frame, weight=1)

        columns = (
            "label",
            "m",
            "n",
            "mn",
            "cells",
            "comparisons",
            "lcs_len",
            "time_ms",
            "mem_kb",
        )
        self.bench_tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=4)
        headings = {
            "label": ("Input / Preset", 150),
            "m": ("m", 48),
            "n": ("n", 48),
            "mn": ("m * n", 76),
            "cells": ("Cells Computed", 96),
            "comparisons": ("Comparisons", 96),
            "lcs_len": ("LCS Len", 68),
            "time_ms": ("Time (ms)", 86),
            "mem_kb": ("Peak Mem (KB)", 98),
        }
        for col, (text, width) in headings.items():
            self.bench_tree.heading(col, text=text)
            anchor = tk.W if col == "label" else tk.E
            self.bench_tree.column(col, width=int(width * self._dpi_scale), minwidth=40, anchor=anchor)

        tree_vscroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.bench_tree.yview)
        tree_hscroll = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=self.bench_tree.xview)
        self.bench_tree.configure(yscrollcommand=tree_vscroll.set, xscrollcommand=tree_hscroll.set)
        self.bench_tree.grid(row=0, column=0, sticky="nsew")
        tree_vscroll.grid(row=0, column=1, sticky="ns")
        tree_hscroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        # Matplotlib plot container
        self.plot_frame = ttk.LabelFrame(
            bench_paned,
            text="Empirical Performance vs. Expected O(mn) Complexity",
            style="Section.TLabelframe",
            padding=4,
        )
        bench_paned.add(self.plot_frame, weight=3)

        self.plot_placeholder = ttk.Label(
            self.plot_frame,
            text="Run the benchmark suite above to render the O(mn) runtime and memory scaling charts.",
            foreground="#64748B",
        )
        self.plot_placeholder.pack(expand=True)

    # ------------------------------------------------------------------
    # Visualizer Logic & Rendering
    # ------------------------------------------------------------------
    def _load_default_preset(self) -> None:
        """Load the first GUI preset at startup."""
        if self.gui_presets:
            first = self.gui_presets[0]
            self.preset_var.set(first.name)
            self.seq_x_var.set(first.seq_x)
            self.seq_y_var.set(first.seq_y)
            self.load_sequences()

    def _on_preset_selected(self, _event: tk.Event[ttk.Combobox]) -> None:
        """Populate X and Y when the user selects a preset."""
        selected_name = self.preset_var.get()
        for preset in self.gui_presets:
            if preset.name == selected_name:
                self.seq_x_var.set(preset.seq_x)
                self.seq_y_var.set(preset.seq_y)
                self.load_sequences()
                break

    def _update_speed_label(self, *_args: object) -> None:
        """Update the animation delay readout label."""
        self.speed_readout.configure(text=f"{int(self.speed_var.get())} ms")

    def _cancel_animation(self) -> None:
        """Cancel any scheduled Tkinter after() callback."""
        if self._after_id is not None:
            self.root.after_cancel(self._after_id)
            self._after_id = None
        self.is_animating_dp = False
        self.is_animating_tb = False
        self.run_btn.configure(text="Run Animation")

    def load_sequences(self) -> None:
        """Validate inputs, precompute pure LCS result, and initialize empty DP grid."""
        self._cancel_animation()
        self.error_var.set("")

        try:
            seq_x, seq_y = validate_sequence_pair(
                self.seq_x_var.get(),
                self.seq_y_var.get(),
                mode="gui",
                allow_empty=False,
            )
        except ValidationError as exc:
            self.error_var.set(f"Validation Error: {exc}")
            return

        self.seq_x_var.set(seq_x)
        self.seq_y_var.set(seq_y)

        self.current_result = compute_lcs(seq_x, seq_y, record_steps=True, include_all_lcs=True)
        self.current_bench_point = benchmark_pair(
            seq_x,
            seq_y,
            label=f"Visualizer ({len(seq_x)}x{len(seq_y)})",
            repeats=3,
        )

        self.reset_visualization()

    def reset_visualization(self) -> None:
        """Reset step indices and redraw the base (0-initialized) DP grid."""
        self._cancel_animation()
        if self.current_result is None:
            return

        self.dp_step_index = 0
        self.tb_step_index = 0

        m = len(self.current_result.seq_x)
        n = len(self.current_result.seq_y)
        total_cells = m * n

        self.phase_var.set(f"DP Step 0 / {total_cells}")
        self.rec_badge_var.set("Table initialized with base-case zeros.")
        self.rec_formula_var.set("Click 'Step DP' or 'Run Animation' to begin evaluating cells.")
        self.lcs_len_var.set("-")
        self.lcs_str_var.set("-")
        self.tb_detail_var.set("Complete the DP table, then click 'Trace Back'.")
        self._set_all_lcs_text("(Displayed after DP table completes)")

        self.metric_vars["dims"].set(f"{m + 1} x {n + 1}")
        self.metric_vars["cells"].set(f"0 / {total_cells}")
        self.metric_vars["comparisons"].set(f"0 / {total_cells}")
        self.metric_vars["matches"].set("0 / 0")
        if self.current_bench_point is not None:
            self.metric_vars["runtime"].set(f"{self.current_bench_point.elapsed_ms:.4f} ms")
            self.metric_vars["memory"].set(f"{self.current_bench_point.peak_memory_kb:.2f} KB")

        self._draw_base_grid(self.current_result.seq_x, self.current_result.seq_y)

    def _draw_base_grid(self, seq_x: str, seq_y: str) -> None:
        """Render column/row sequence headers and base-case zero cells on Canvas."""
        self.dp_canvas.delete("all")
        self._cell_items.clear()

        m = len(seq_x)
        n = len(seq_y)

        max_dim = max(m, n)
        if max_dim <= 12:
            base_cw, base_ch = 54, 44
        elif max_dim <= 22:
            base_cw, base_ch = 44, 36
        else:
            base_cw, base_ch = 36, 30
        cw = int(round(base_cw * self._dpi_scale))
        ch = int(round(base_ch * self._dpi_scale))
        self._cell_width = cw
        self._cell_height = ch

        pad = int(round(14 * self._dpi_scale))
        # Grid coordinates: row_header col 0 + (n + 1) DP cols; col_header row 0 + (m + 1) DP rows
        total_cols = n + 2
        total_rows = m + 2

        # Top-left corner header
        self._draw_header_cell(pad, pad, cw, ch, "i \\ j")

        # Column headers for j = 0..n
        for j in range(n + 1):
            x0 = pad + (j + 1) * cw
            y0 = pad
            label = "0:-" if j == 0 else f"{j}:{seq_y[j - 1]}"
            self._draw_header_cell(x0, y0, cw, ch, label)

        # Row headers for i = 0..m and DP cells (i, j)
        for i in range(m + 1):
            y0 = pad + (i + 1) * ch
            row_label = "0:-" if i == 0 else f"{i}:{seq_x[i - 1]}"
            self._draw_header_cell(pad, y0, cw, ch, row_label)

            for j in range(n + 1):
                x0 = pad + (j + 1) * cw
                is_base = i == 0 or j == 0
                bg = self.COLOR_BASE_BG if is_base else self.COLOR_UNCOMPUTED_BG
                val_str = "0" if is_base else ""

                rect_id = self.dp_canvas.create_rectangle(
                    x0,
                    y0,
                    x0 + cw,
                    y0 + ch,
                    fill=bg,
                    outline=self.COLOR_GRID_LINE,
                    width=1,
                )
                val_id = self.dp_canvas.create_text(
                    x0 + cw / 2,
                    y0 + ch / 2 + (3 if not is_base else 0),
                    text=val_str,
                    font=("Consolas", 11 if cw >= 44 else 9, "bold"),
                    fill="#475569" if is_base else "#0F172A",
                )
                arrow_id = self.dp_canvas.create_text(
                    x0 + max(8, int(round(9 * self._dpi_scale))),
                    y0 + max(8, int(round(9 * self._dpi_scale))),
                    text="",
                    font=("Segoe UI", 8, "bold"),
                    fill="#64748B",
                )
                self._cell_items[(i, j)] = (rect_id, val_id, arrow_id)

        scroll_w = pad * 2 + total_cols * cw
        scroll_h = pad * 2 + total_rows * ch
        self.dp_canvas.configure(scrollregion=(0, 0, scroll_w, scroll_h))

    def _draw_header_cell(self, x0: int, y0: int, cw: int, ch: int, text: str) -> None:
        """Draw a styled sequence header cell on the DP canvas."""
        self.dp_canvas.create_rectangle(
            x0,
            y0,
            x0 + cw,
            y0 + ch,
            fill=self.COLOR_HEADER_BG,
            outline="#334155",
            width=1,
        )
        self.dp_canvas.create_text(
            x0 + cw / 2,
            y0 + ch / 2,
            text=text,
            font=("Consolas", 10 if cw >= 44 else 8, "bold"),
            fill=self.COLOR_HEADER_FG,
        )

    def _clear_active_borders(self) -> None:
        """Reset transient highlight borders without altering cell fill colors."""
        for rect_id, _, _ in self._cell_items.values():
            self.dp_canvas.itemconfigure(rect_id, outline=self.COLOR_GRID_LINE, width=1)

    def _apply_dp_step(self, step: DPStep, highlight_active: bool = True) -> None:
        """Update canvas cell and right-hand inspection labels for one DPStep."""
        rect_id, val_id, arrow_id = self._cell_items[(step.row, step.col)]
        if step.is_match:
            bg = self.COLOR_MATCH_BG
            fg = self.COLOR_MATCH_FG
            arrow = "\u2196"  # NW arrow
        else:
            bg = self.COLOR_MISMATCH_BG
            fg = self.COLOR_MISMATCH_FG
            arrow = "\u2191" if step.direction == "up" else "\u2190"  # N or W arrow

        self.dp_canvas.itemconfigure(rect_id, fill=bg)
        self.dp_canvas.itemconfigure(val_id, text=str(step.value), fill=fg)
        self.dp_canvas.itemconfigure(arrow_id, text=arrow, fill=fg)

        if highlight_active:
            self._clear_active_borders()
            self.dp_canvas.itemconfigure(rect_id, outline=self.COLOR_ACTIVE_BORDER, width=3)
            if step.is_match:
                diag_rect, _, _ = self._cell_items[(step.row - 1, step.col - 1)]
                self.dp_canvas.itemconfigure(diag_rect, outline=self.COLOR_NEIGHBOR_DIAG, width=2)
            else:
                up_rect, _, _ = self._cell_items[(step.row - 1, step.col)]
                left_rect, _, _ = self._cell_items[(step.row, step.col - 1)]
                self.dp_canvas.itemconfigure(
                    up_rect,
                    outline=self.COLOR_NEIGHBOR_OTHER,
                    width=3 if step.direction == "up" else 1,
                )
                self.dp_canvas.itemconfigure(
                    left_rect,
                    outline=self.COLOR_NEIGHBOR_OTHER,
                    width=3 if step.direction == "left" else 1,
                )

            badge = (
                f"Cell ({step.row}, {step.col}): MATCH ('{step.char_x}' == '{step.char_y}')"
                if step.is_match
                else f"Cell ({step.row}, {step.col}): MISMATCH ('{step.char_x}' != '{step.char_y}')"
            )
            self.rec_badge_var.set(badge)
            self.rec_formula_var.set(step.formula)

    def _update_progress_counters(self) -> None:
        """Refresh cell, comparison, and match counters based on current step index."""
        if self.current_result is None:
            return
        total = len(self.current_result.steps)
        done = self.dp_step_index
        matches_so_far = sum(1 for s in self.current_result.steps[:done] if s.is_match)
        mismatches_so_far = done - matches_so_far

        self.phase_var.set(f"DP Step {done} / {total}")
        self.metric_vars["cells"].set(f"{done} / {total}")
        self.metric_vars["comparisons"].set(f"{done} / {total}")
        self.metric_vars["matches"].set(f"{matches_so_far} / {mismatches_so_far}")

        if done == total:
            self._on_dp_table_completed()

    def _on_dp_table_completed(self) -> None:
        """Reveal LCS length and multi-LCS ties once all DP cells are populated."""
        if self.current_result is None:
            return
        self.lcs_len_var.set(str(self.current_result.lcs_length))
        if len(self.current_result.all_lcs) > 1:
            suffix = " (truncated)" if self.current_result.all_lcs_truncated else ""
            header = (
                f"{len(self.current_result.all_lcs)} distinct LCS strings{suffix}:\n"
                + ", ".join(repr(s) for s in self.current_result.all_lcs)
            )
        else:
            val = self.current_result.all_lcs[0] if self.current_result.all_lcs else ""
            header = f"Unique LCS: {val!r}"
        self._set_all_lcs_text(header)

    def step_dp(self) -> None:
        """Advance DP construction by a single cell."""
        if self.current_result is None:
            return
        if self.is_animating_dp:
            self._cancel_animation()

        if self.dp_step_index < len(self.current_result.steps):
            step = self.current_result.steps[self.dp_step_index]
            self._apply_dp_step(step, highlight_active=True)
            self.dp_step_index += 1
            self._update_progress_counters()
        else:
            self.step_traceback()

    def toggle_dp_animation(self) -> None:
        """Start or pause automated DP table animation."""
        if self.current_result is None:
            return
        if self.is_animating_dp:
            self._cancel_animation()
            return

        if self.dp_step_index >= len(self.current_result.steps):
            self.reset_visualization()

        self._cancel_animation()
        self.is_animating_dp = True
        self.run_btn.configure(text="Pause")
        self._animate_dp_tick()

    def _animate_dp_tick(self) -> None:
        """Execute one animation frame of DP construction."""
        if not self.is_animating_dp or self.current_result is None:
            return

        if self.dp_step_index < len(self.current_result.steps):
            step = self.current_result.steps[self.dp_step_index]
            self._apply_dp_step(step, highlight_active=True)
            self.dp_step_index += 1
            self._update_progress_counters()

            if self.dp_step_index < len(self.current_result.steps):
                delay = max(20, int(self.speed_var.get()))
                self._after_id = self.root.after(delay, self._animate_dp_tick)
            else:
                self._cancel_animation()
                self._clear_active_borders()
        else:
            self._cancel_animation()

    def complete_dp_table(self) -> None:
        """Immediately populate all remaining DP table cells."""
        self._cancel_animation()
        if self.current_result is None:
            return

        while self.dp_step_index < len(self.current_result.steps):
            step = self.current_result.steps[self.dp_step_index]
            self._apply_dp_step(step, highlight_active=False)
            self.dp_step_index += 1

        self._clear_active_borders()
        self._update_progress_counters()
        self.rec_badge_var.set("DP table complete.")
        self.rec_formula_var.set(
            f"Finished all {len(self.current_result.steps)} cells. Click 'Trace Back' to reconstruct LCS."
        )

    def _apply_traceback_step(self, tb_step: TracebackStep) -> None:
        """Highlight a single traceback cell and update reconstructed LCS readout."""
        if self.current_result is None:
            return
        rect_id, val_id, _ = self._cell_items[(tb_step.row, tb_step.col)]

        if tb_step.action == "match":
            bg = self.COLOR_TRACE_MATCH_BG
            fg = "#064E3B"
        elif tb_step.action == "base":
            bg = self.COLOR_BASE_BG
            fg = "#1E293B"
        else:
            bg = self.COLOR_TRACE_HOP_BG
            fg = "#312E81"

        self.dp_canvas.itemconfigure(rect_id, fill=bg, outline=self.COLOR_TRACE_BORDER, width=3)
        self.dp_canvas.itemconfigure(val_id, fill=fg)

        self.tb_detail_var.set(tb_step.explanation)

        # Build partial LCS discovered so far (from right to left)
        collected = [
            s.char
            for s in self.current_result.traceback_path[: self.tb_step_index + 1]
            if s.char is not None
        ]
        collected.reverse()
        partial = "".join(collected) if collected else "(none yet)"
        self.lcs_str_var.set(partial)

    def step_traceback(self) -> None:
        """Advance traceback path highlighting by one step."""
        if self.current_result is None:
            return
        if self.dp_step_index < len(self.current_result.steps):
            self.complete_dp_table()

        if self.tb_step_index == 0:
            self._clear_active_borders()

        path = self.current_result.traceback_path
        if self.tb_step_index < len(path):
            tb_step = path[self.tb_step_index]
            self._apply_traceback_step(tb_step)
            self.tb_step_index += 1
            self.phase_var.set(f"Traceback {self.tb_step_index} / {len(path)}")
            if self.tb_step_index == len(path):
                self.lcs_str_var.set(self.current_result.lcs_string or '"" (empty)')

    def start_traceback_animation(self) -> None:
        """Animate traceback from dp[m][n] to the base boundary."""
        if self.current_result is None:
            return
        if self.dp_step_index < len(self.current_result.steps):
            self.complete_dp_table()

        if self.tb_step_index >= len(self.current_result.traceback_path):
            # Re-run traceback visual from scratch on already-completed DP table
            self.complete_dp_table()
            self.tb_step_index = 0
            # Restore DP cell colors before re-animating traceback
            for step in self.current_result.steps:
                self._apply_dp_step(step, highlight_active=False)
            self._clear_active_borders()

        self._cancel_animation()
        self.is_animating_tb = True
        self._animate_traceback_tick()

    def _animate_traceback_tick(self) -> None:
        """Execute one animation frame of traceback highlighting."""
        if not self.is_animating_tb or self.current_result is None:
            return

        path = self.current_result.traceback_path
        if self.tb_step_index < len(path):
            self._apply_traceback_step(path[self.tb_step_index])
            self.tb_step_index += 1
            self.phase_var.set(f"Traceback {self.tb_step_index} / {len(path)}")

            if self.tb_step_index < len(path):
                delay = max(40, int(self.speed_var.get()))
                self._after_id = self.root.after(delay, self._animate_traceback_tick)
            else:
                self.lcs_str_var.set(self.current_result.lcs_string or '"" (empty)')
                self._cancel_animation()
        else:
            self._cancel_animation()

    def _set_all_lcs_text(self, text: str) -> None:
        """Replace content inside the read-only multi-LCS text widget."""
        self.all_lcs_text.configure(state=tk.NORMAL)
        self.all_lcs_text.delete("1.0", tk.END)
        self.all_lcs_text.insert(tk.END, text)
        self.all_lcs_text.configure(state=tk.DISABLED)

    # ------------------------------------------------------------------
    # Benchmark Tab Logic
    # ------------------------------------------------------------------
    def _select_benchmark_presets(self) -> list[BenchmarkPreset]:
        """Filter presets according to the chosen suite size radio button."""
        if self.suite_mode_var.get() == "standard":
            return [p for p in self.benchmark_presets if max(p.length_x, p.length_y) <= 300]
        return list(self.benchmark_presets)

    def run_benchmarks(self) -> None:
        """Run pure DP benchmarks and render table + Matplotlib O(mn) plots."""
        self.bench_status_var.set("Running pure DP benchmarks (no animation delay)...")
        self.root.update_idletasks()

        presets = self._select_benchmark_presets()
        user_point: Optional[BenchmarkPoint] = None
        if self.include_custom_var.get() and self.current_result is not None:
            user_point = benchmark_pair(
                self.current_result.seq_x,
                self.current_result.seq_y,
                label=f"Current Input ({len(self.current_result.seq_x)}x{len(self.current_result.seq_y)})",
                repeats=3,
            )

        suite = run_preset_benchmarks(presets=presets, extra_pair=None, repeats=3)
        self.last_suite_result = suite
        self.last_user_point = user_point

        # Populate Treeview
        for item_id in self.bench_tree.get_children():
            self.bench_tree.delete(item_id)

        rows_to_show = list(suite.points)
        if user_point is not None:
            rows_to_show.append(user_point)
            rows_to_show.sort(key=lambda p: p.problem_size)

        for pt in rows_to_show:
            self.bench_tree.insert(
                "",
                tk.END,
                values=(
                    pt.label,
                    pt.length_x,
                    pt.length_y,
                    f"{pt.problem_size:,}",
                    f"{pt.cells_computed:,}",
                    f"{pt.char_comparisons:,}",
                    pt.lcs_length,
                    f"{pt.elapsed_ms:.3f}",
                    f"{pt.peak_memory_kb:.2f}",
                ),
            )

        self.bench_status_var.set(
            f"Completed {len(suite.points)} preset runs | "
            f"Runtime O(mn) fit: R^2 = {suite.time_r_squared:.4f} | "
            f"Memory O(mn) fit: R^2 = {suite.memory_r_squared:.4f}"
        )

        # Render Matplotlib Figure inside Tkinter frame
        if self.plot_placeholder.winfo_exists():
            self.plot_placeholder.destroy()
        if self._mpl_canvas is not None:
            self._mpl_canvas.get_tk_widget().destroy()

        plot_dpi = max(84, min(115, int(round(80 * self._dpi_scale))))
        fig = create_benchmark_figure(
            suite,
            user_point=user_point,
            figsize=(7.6, 3.1),
            dpi=plot_dpi,
        )
        self._mpl_canvas = FigureCanvasTkAgg(fig, master=self.plot_frame)
        mpl_widget = self._mpl_canvas.get_tk_widget()
        mpl_widget.configure(width=240, height=160)
        mpl_widget.pack(fill=tk.BOTH, expand=True)
        self.root.update_idletasks()
        self._mpl_canvas.draw()
        self.export_plot_btn.configure(state=tk.NORMAL)

    def export_benchmark_plot(self) -> None:
        """Save the current benchmark figure as a PNG image."""
        if self.last_suite_result is None:
            return
        file_path = filedialog.asksaveasfilename(
            title="Save Benchmark Plot",
            defaultextension=".png",
            filetypes=[("PNG Image", "*.png")],
            initialfile="lcs_benchmark_omn.png",
        )
        if not file_path:
            return

        saved = save_benchmark_plot(
            self.last_suite_result,
            file_path,
            user_point=self.last_user_point,
        )
        messagebox.showinfo("Plot Saved", f"Benchmark chart saved to:\n{saved}")


def _enable_dpi_awareness() -> None:
    """Enable Windows DPI awareness so Tkinter coordinates match physical screen scale."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def launch_gui() -> None:
    """Create the Tk root window and run the LCS Explorer event loop."""
    _enable_dpi_awareness()
    root = tk.Tk()
    LCSExplorerApp(root)
    root.mainloop()
