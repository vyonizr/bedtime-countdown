# 🌙 Bedtime Countdown

A minimal, always-on-top desktop widget that shows you how much time you have left before your target bedtime — so you stop losing track of the hour.

![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![PyQt5](https://img.shields.io/badge/UI-PyQt5-green)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey)

---

## What it does

A small, translucent overlay sits quietly in the **bottom-right corner** of your screen and counts down to your configured bedtime in `h:mm` format.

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
- **Draggable** — click and drag it anywhere on screen
- **System tray icon** — double-click the tray icon to show/hide the widget
- **Persistent settings** — your bedtime is saved between sessions via `QSettings`
- **Zero external server** — runs entirely on your local machine

---

## Requirements

| Requirement | Version |
|---|---|
| Python | 3.11 or higher |
| PyQt5 | 5.15 or higher |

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

```bash
python main.py
```

The widget appears in the bottom-right corner of your screen. A clock icon appears in your system tray.

### Changing your bedtime

1. Right-click the **system tray icon**
2. Click **Settings…**
3. Pick your target bedtime using the time picker
4. Click **OK** — the countdown updates immediately and the new time is saved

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
├── requirements.txt            # PyQt5 dependency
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

## License

This project currently has no explicit license. All rights reserved unless otherwise stated.
