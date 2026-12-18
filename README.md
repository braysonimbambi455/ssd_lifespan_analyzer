# 💾 SSD Lifespan Analyzer

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Windows](https://img.shields.io/badge/Windows-0078D4?logo=windows&logoColor=white)](https://www.microsoft.com/windows)
[![Python](https://img.shields.io/badge/Python-3.7+-3776AB?logo=python&logoColor=white)](https://python.org)

**Detect your actual SSD model, read SMART data, and calculate remaining lifespan in years.**

## ✨ Features

- 🔍 **Auto-detects** your SSD model (Samsung, WD, Crucial, Kingston, etc.)
- 📊 **Reads SMART data** for total host writes via Windows WMI or smartctl
- ⏱️ **Calculates remaining lifespan** based on your usage pattern
- 💾 **Saves detailed reports** as timestamped text files
- 🚀 **No internet required** after download
- 🔒 **Open source** - inspect the code yourself
- 🌐 **Web calculator** - browser-based tool at `calculator.html`

## 📦 Files in This Package

| File | Purpose |
|------|---------|
| `ssd_analyzer.py` | Main Python analyzer script |
| `install_and_run.bat` | Windows one-click installer (**Run as Administrator**) |
| `run_ssd_analyzer.bat` | Windows launcher (no install needed) |
| `build_exe.bat` | Builds a standalone `.exe` with PyInstaller |
| `run_as_admin.ps1` | PowerShell helper to run with Admin rights |
| `README.md` | This documentation |

## 📋 Quick Start

### Windows (Recommended)

1. Download the ZIP from the Download page or clone this repo
2. Extract to a folder (e.g., `C:\SSD_Analyzer`) — keep all files together
3. **Right-click** `install_and_run.bat` → **Run as Administrator**
4. Follow the on-screen prompts

### Linux / macOS

```bash
git clone https://github.com/braysonimbambi455/ssd_lifespan_analyzer.git
cd ssd_lifespan_analyzer
sudo python3 ssd_analyzer.py
```

## ⚠️ Security — Only Run the Real Files

Only run files you downloaded from this repository or GitHub. The real files are:
- `ssd_analyzer.py`
- `install_and_run.bat`
- `run_ssd_analyzer.bat`
- `build_exe.bat`

Do **not** run any `.exe`, `.bat`, or `.py` file from an untrusted source, or any file with a similar-looking name.

## 🔧 Which File Should I Run?

- **First time on Windows:** `install_and_run.bat` (Run as Administrator)
- **Python already installed:** `run_ssd_analyzer.bat` (launcher, no Admin needed)
- **Build portable EXE:** `build_exe.bat` (outputs to `dist\SSD_Lifespan_Analyzer.exe`)
- **Direct Python:** `python ssd_analyzer.py`

## 🌐 Web Calculator

Open `calculator.html` in your browser for a no-install estimate. Enter your SSD model, capacity, total writes, and days owned. All calculations happen locally in your browser.

## 📖 Full Guide

See `guide.html` for complete step-by-step instructions, SMART attribute explanations, and health check details.

## 📄 License

MIT License — free for personal, commercial, and educational use.
