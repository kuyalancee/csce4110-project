# Longest Common Subsequence (LCS) Explorer

**Course:** CSCE 4110 - Algorithms   
**Team:** Team 33  
**Author:** Lance Joseph A. Trasporto (11732752)  
**Presentation Link:** https://youtu.be/kdGhApcwL0M  
**Final Report:** [Final Report](docs/CSCE4110_Final_Report_Team33.pdf)

---

## Project Summary

The **Longest Common Subsequence (LCS) Explorer** is an interactive desktop application designed to demystify dynamic programming (DP) by visualizing how the LCS algorithm operates under the hood. Given two input sequences $X$ and $Y$, the application constructs the $(m+1) \times (n+1)$ DP table cell by cell, highlights character matches and mismatches alongside their underlying recurrence relations, animates the traceback path to reconstruct valid LCS strings, and benchmarks actual execution time and memory usage against theoretical $O(mn)$ time complexity.

### Key Features
* **Input Validation & Presets:** Accepts custom user strings with edge-case validation (e.g., empty strings, whitespace/control-character checks, mode-specific length bounds) as well as pre-set large inputs ($n = 25\dots500$) for stress-testing and asymptotic analysis.
* **Step-by-Step DP Visualization:** Animates table construction, distinguishing diagonal match cases ($X[i] = Y[j]$) from top/left neighbor mismatch cases ($X[i] \neq Y[j]$) while displaying the active recurrence equation.
* **Traceback & Multi-LCS Reconstruction:** Highlights the optimal traceback path from $dp[m][n]$ back to $dp[0][0]$ and identifies alternative valid LCS strings resulting from neighbor ties.
* **Runtime & Memory Benchmarking:** Tracks exact cell computations, character comparisons, wall-clock execution time (`time.perf_counter`), and peak memory (`tracemalloc`), plotting empirical performance against expected $O(mn)$ growth curves.

---

## Dependencies & Tech Stack

* **Language:** Python 3.11+
* **GUI Framework:** `tkinter` (standard library)
* **Plotting & Visualization:** `matplotlib`
* **Benchmarking & Profiling:** `time` (`perf_counter`), `tracemalloc` (standard library)
* **Testing:** `pytest`

---

## Installation & Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/kuyalancee/csce4110-project.git
   cd csce4110-project
   ```

2. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv .venv
   # On Windows:
   .venv\Scripts\activate
   # On macOS/Linux:
   source .venv/bin/activate
   ```

3. **Install required third-party dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

---

## Project Structure

```text
csce4110-project/
├── src/
│   ├── __init__.py          # Package marker
│   ├── main.py              # Application entry point (GUI and --benchmark CLI)
│   ├── lcs_core.py          # Tabulated DP, traceback, multi-LCS & counters
│   ├── validator.py         # Input sanitization, validation, and preset generator
│   ├── benchmark.py         # Execution timing, memory tracking, & O(mn) Matplotlib plots
│   └── gui.py               # Tkinter grid visualizer, color-coding, and step controls
├── tests/
│   ├── conftest.py          # Pytest path setup
│   ├── test_lcs_core.py     # Textbook cases, edge cases, and multi-LCS unit tests
│   ├── test_validator.py    # Input validation and preset loading unit tests
│   └── test_benchmark.py    # Benchmarking, O(mn) fit, and plot export unit tests
├── data/
│   └── presets.json         # Sample textbook pairs and benchmark sequences (n=25..500)
├── CSCE4110_Project_Proposal_Team33.pdf
├── CSCE4110_Final_Report_Team33.docx
├── README.md                # Project documentation
└── requirements.txt         # Python dependencies
```

---

## Execution Instructions

### Running the Application
Launch the GUI explorer from the repository root:
```bash
python src/main.py
```

Or run the benchmark suite headlessly in the terminal (optionally saving a PNG plot):
```bash
python src/main.py --benchmark
```

### Running the Test Suite
Verify correctness across textbook examples and edge cases using `pytest`:
```bash
pytest -v
```

---

## Example Usage

### 1. Textbook Walkthrough (`ABCBDAB` vs. `BDCABA`)
1. Launch the application (`python src/main.py`).
2. Enter **`ABCBDAB`** into **Sequence X** and **`BDCABA`** into **Sequence Y**, then click **Load & Validate** (or select the *CLRS Textbook Example* preset).
3. Click **Step DP** to advance cell-by-cell or **Run Animation** to watch the $8 \times 7$ DP table populate:
   * **Matches ($X[i] = Y[j]$):** Highlighted in green; applies $dp[i][j] = 1 + dp[i-1][j-1]$.
   * **Mismatches ($X[i] \neq Y[j]$):** Highlighted in amber; applies $dp[i][j] = \max(dp[i-1][j], dp[i][j-1])$.
4. Click **Trace Back** (or **Step Traceback**) once the table completes to highlight the path from $dp[7][6]$ to the base boundary, revealing the LCS length **`4`** and valid sequences (**`BCAB`**, **`BCBA`**, **`BDAB`**).

### 2. Complexity Benchmarking
1. Open the **Complexity & O(mn) Benchmarks** tab and select **Standard (n = 25..300)** or **Full Suite (n = 25..500)**.
2. Click **Run Benchmark Suite** to view total character comparisons, cells computed ($m \times n$), peak memory usage, and Matplotlib charts comparing empirical runtime and memory against theoretical $c \cdot (mn)$ scaling (with **Save Plot PNG...** export).

---

## Team Contributions

| Member | Implementation Contribution | Report Contribution | Video Contribution |
| :--- | :--- | :--- | :--- |
| **Lance Joseph A. Trasporto** | Implemented all modules: `lcs_core.py` (tabulated DP, traceback, comparison counters), `validator.py` (input checks & presets), `gui.py` (Tkinter grid & animation), `benchmark.py` (`perf_counter`, `tracemalloc`, Matplotlib plots), and `pytest` test suite. | Authored the complete final report (Introduction, Background, System Design, Implementation, Testing, Results/Analysis, and Conclusion). | Recorded and narrated the full demonstration covering problem overview, live cell-by-cell animation, multi-LCS ties, validation, and $O(mn)$ benchmarks. |
