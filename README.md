# VALPICK — Lightweight Valorant Agent Pick Overlay

A fast, zero-dependency Windows tray overlay for Valorant that watches Agent Select using passive Windows OCR and recommends the best agent for your team comp, map, and personal agent pool.

**[Live Webpage & Interactive Demo →](https://mvrck19.github.io/valpick/)**

## Features

- **100% Vanguard-Safe:** Standard frameless Windows window (`tkinter` + Win32) with passive `Windows.Media.Ocr` screen reading. Zero DirectX injection, zero memory reading, zero Riot client API calls.
- **Auto-Scan (Map + 4 Teammates):** Automatically detects the map banner and your 4 teammates' picks in ~96 ms per scan (masking out your own center slot so your pick never shifts recommendations).
- **Invisible Outside Agent Select:** Starts silently in the Windows System Tray, stays at ~0% CPU when Valorant is closed, hides immediately on Alt-Tab or when the match starts, and pops back up when your next Agent Select begins.
- **Transparent Scoring (<1 ms):** Combines missing role urgency, 6-pillar utility coverage (`Smokes`, `Flash`, `Info`, `Flank`, `Entry`, `Stall`), duo synergies, map meta across all 13 5v5 maps, and your personal comfort ratings across all 30 agents.
- **Global Hotkey & Tray Menu:** Press `Alt + V` (or click the tray icon) anytime to show/hide or adjust your agent pool.

## Quick Start (Windows 10/11)

1. Make sure **Python 3.10+** is installed (`python --version`).
2. Clone the repo:
   ```powershell
   git clone https://github.com/mvrck19/valpick.git
   cd valpick
   ```
3. *(Optional)* Create Desktop & Start Menu shortcuts (pin-to-taskbar ready):
   ```powershell
   powershell -ExecutionPolicy Bypass -File install_shortcuts.ps1
   ```
4. Launch via **`launch_overlay.bat`** (or `pythonw overlay_app.py`), and set Valorant's Display Mode to **Windowed Fullscreen**.

## Project Structure

- `overlay_app.py` — Frameless always-on-top HUD, auto-hide lifecycle, single-instance lock
- `recommender.py` — Fast role, utility-gap, synergy, map, and comfort scoring engine
- `agents_data.py` — All 30 agents (through 2026), utility weights, duo synergies, and 13 maps
- `screen_scanner.py` & `ocr_worker.ps1` — Persistent DPI-aware Windows WinRT OCR worker with foreground-window & idle checks
- `tray_icon.py` & `hotkey.py` — Native Win32 system tray icon and global `Alt + V` hotkey
- `storage.py` — Local JSON persistence (`data/profile.json`)
- `docs/index.html` — Project landing page with interactive recommender demo
