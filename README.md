# TDMS Toolkit

[![Latest Release](https://img.shields.io/github/v/release/Lorenzo-Forese/Tdms_Toolkit?label=Download&color=brightgreen)](https://github.com/Lorenzo-Forese/Tdms_Toolkit/releases/latest)

### Download rapido
- **[Windows Download(.exe)](https://github.com/Lorenzo-Forese/Tdms_Toolkit/releases/download/latest/TDMS_Tool.exe)**
- **[Linux Download](https://github.com/Lorenzo-Forese/Tdms_Toolkit/releases/download/latest/TDMS_Tool)**

A lightweight, cross-platform desktop application to inspect, plot, analyze, and convert **NI TDMS** telemetry logs into `.csv`, `.mat`, and `.mf4` formats.

## Features

- **TDMS Loading & Exploration:** Automatically parses `.tdms` files via `nptdms`, listing all available groups and channels with multi-selection support.
- **Multi-Format Export:**
  - **`.csv`** — via `pandas` (handles channels of different lengths automatically).
  - **`.mat`** — via `scipy.io` with automatic MATLAB variable name sanitization.
  - **`.mf4`** — via `asammdf` with native time track support.
- **Interactive Plotting:** Embedded `matplotlib` canvas (`TkAgg` backend) supporting multi-channel overlays, automatic time-axis extraction (with sample-index fallback), zoom, pan, and image export.
- **Real-Time Statistics Panel:** Automatically computes and displays key metrics for every selected channel using `numpy` (ignoring `NaN` values):
  - Mean, Variance, and Standard Deviation
  - Percentiles (`p50`, `p95`, `p99`, `p99.9`)
  - **WCET** (Worst-Case Execution Time / peak observed value)
  - Automatic scientific notation formatting for very small/large values.
- **Simple GUI:** Built with standard `tkinter` / `ttk` — no heavy UI dependencies, works identically on Linux and Windows.
- **Standalone Builds:** Pre-configured **GitHub Actions** workflow (`.github/workflows/build.yml`) to automatically compile standalone executables for both **Windows** (`.exe`) and **Linux** using PyInstaller.
