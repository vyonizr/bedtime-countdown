# 🌙 Bedtime Countdown

<p align="center">
  <img src="https://res.cloudinary.com/vyonizr/image/upload/v1781928995/bedtime-countdown_x6pu92.png" alt="Bedtime Countdown" />
</p>

A minimal, always-on-top desktop widget that shows you how much time you have left before your target bedtime — so you stop losing track of the hour.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![PyQt5](https://img.shields.io/badge/UI-PyQt5-green)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

---

## What it does

A small, translucent overlay sits quietly in the **bottom-right corner** of your screen. It shows a **"Sleep in"** label above a live countdown to your configured bedtime.

| State | Colour | Meaning |
|---|---|---|
| More than 30 minutes left | ⚫ Black | You're fine |
| Under 30 minutes left | 🟡 Amber | Time to wrap up |
| Bedtime reached / passed | 🔴 Red (`0:00`) | Go to bed |

The counter **resets automatically** at midnight — no restart needed.

---

## Features

- **Always-on-top** frameless overlay — it never gets buried behind other windows
- **Semi-transparent** background — unobtrusive but always readable
- **Draggable** — click and drag it anywhere; position is remembered between sessions
- **System tray icon** — double-click the tray icon to show/hide the widget
- **Persistent settings** — bedtime and widget position saved between sessions via `QSettings`
- **Run on startup** — optional toggle in Settings to launch automatically with Windows
- **Buildable to `.exe`** — PyInstaller included; runs without a terminal or Python install
- **Zero external server** — runs entirely on your local machine

---

## Requirements

| Requirement | Version |
|---|---|
| Python | 3.11 or higher |
| PyQt5 | 5.15 or higher |
| PyInstaller | 6.0 or higher (for building `.exe`) |
| Bandit | 1.7 or higher (for security audit) |

---

## Installation

### Option A — pip (standard)

```bash
# 1. Clone the repo
git clone https://github.com/your-username/bedtime-countdown.git
cd bedtime-countdown

# 2. Create and activate a virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

### Option B — uv (faster)

[`uv`](https://github.com/astral-sh/uv) is a fast Python package manager that avoids bloating your environment.

```bash
# Create virtual environment and install
uv venv
uv pip install -r requirements.txt
```

> See [`installing-deps-with-uv.md`](./installing-deps-with-uv.md) for more `uv` tips including sync, no-cache Docker builds, and installing without activating.

---

## Usage

### Option A — run from source

```bash
python main.py
```

The terminal returns immediately — the widget runs as a detached background process via `pythonw.exe`.

### Option B — build a standalone `.exe`

```bash
pyinstaller --onefile --windowed --name BedtimeCountdown main.py
```

The built executable is placed in `dist\BedtimeCountdown.exe`. Double-click it to run — no terminal, no Python install required.

> `build/`, `dist/`, and `*.spec` are excluded from git.

The widget appears in the bottom-right corner of your screen. A clock icon appears in your system tray.

### Changing your bedtime / settings

1. Right-click the **system tray icon**
2. Click **Settings…**
3. Adjust bedtime, seconds display, or the **Run on startup** toggle
4. Click **OK** — changes are applied and saved immediately

### Hiding / showing the widget

Double-click the **system tray icon** to toggle the widget's visibility.

### Closing the app

Right-click the **system tray icon** → **Exit**.

---

## Custom tray icon (optional)

By default the app generates a simple clock icon at runtime. To use your own icon, place either of these files in the same directory as `main.py`:

- `sleep_icon.png`
- `sleep_icon.ico`

The app will automatically detect and use it.

---

## Project structure

```
bedtime-countdown/
├── main.py                     # All application code
├── audit.py                    # Static security audit script
├── requirements.txt            # PyQt5 + PyInstaller + Bandit dependencies
├── pyproject.toml              # Project metadata
├── installing-deps-with-uv.md  # Guide for using uv
└── .python-version             # Pinned Python version (3.11)
```

---

## How it works

The app is built with **PyQt5** and has three main classes:

| Class | Responsibility |
|---|---|
| `BedtimeCountdownWidget` | The frameless overlay widget — painting, timer, drag |
| `SettingsDialog` | Modal dialog for picking a new bedtime |
| `BedtimeApp` | Wires together the tray icon, widget, and settings |

Every second, a `QTimer` fires and recalculates the remaining time by comparing `datetime.now()` to a `datetime` built from today's date and the stored bedtime. Once past midnight, the target rolls forward to the next day automatically.

---

## Security audit

`audit.py` statically analyses `main.py` without executing it, using Python's `ast` module. It checks for:

- Unexpected imports or third-party packages
- Network calls (none expected)
- `eval` / `exec` / dynamic code execution
- Subprocess usage (only `pythonw.exe` re-spawn, same script)
- Registry scope (only `HKCU\...\CurrentVersion\Run`, on user request)
- Suspicious string literals (URLs, IPs, encoded blobs)

```bash
python audit.py           # AST audit only
python audit.py --bandit  # AST audit + bandit scan
```

---

## License

This project currently has no explicit license. All rights reserved unless otherwise stated.
