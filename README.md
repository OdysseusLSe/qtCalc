# qtCalc

Calculator written with Python 3 and PySide 6 (Qt GUI framework for Python).
The following text and images are based on qtCalc v20270101.1.

## Introduction

This app simulates a desktop calculator. It provides features like

- 2D plots of curves in a separate window (calculation with one unknknown
  variable: x),
- 3D plots of surfaces in a separate window (calculation with two unknknown
  variables x, y),
- history of expressions of the current session,
- calculation with binary and decimal numbers,
- trigonometric operations (sin, cos, tan, sinh, ...),
- logical operations (OR, AND, XOR),
- bit-wise (shift) operations,
- accepts initial expression at command line interface (CLI)
- ...

This program is free software: you can redistribute it and/or modify it under
the terms of the
[Apache 2.0 license](http://www.apache.org/licenses/LICENSE-2.0) as published.

## "Main" window

<!-- ![Main window (light/dark theme)](docs/main.png) -->
<img src="docs/main.png" alt="Main window (light/dark theme)" style="width:95%; height:auto;">

The main window is divided into the tool bar, the history list, the expression
line, and the input buttons for your expression/formula. With the "2nd" button
(see right most column of buttons) you can switch to additional buttons. Double
click in the history list copies the appropriate item in the expression line.
The memory buttons (see left most column of buttons) handle all the saves (M+
button) of one session.

## Plot windows

<!-- ![2D/3D plot window (light/dark theme)](docs/plots.png) --> <img src="docs/plots.png" alt="2D/3D plot windows (light/dark theme)" style="width:95%; height:auto;">

The plot windows show curves (x) or surfaces (x and y) of expressions. They are
available as soon as you provide an expression with at least one unknown
variable ("x"). You may choose color (curves and surfaces) and color schemes
(surfaces). Additionally the calculated values may be exported in CSV format.
The plot windows are two: for two dimensional and three dimensional plots. They
may be hide or shown by the toggle buttons in the tool bar (most up button row
of the main window).

### 2D plot window

As soon as you have an expression with one unknown variable (x) and by
pressing the "Plot" button or the "="-sign button the 2D plot window opens.
You need to provide the parameters and steps for the calculation of the
curve.

### 3D plot window

As soon as you have an expression with two unknown variables (x and y) and by
pressing the "Plot" button or the "="-sign button the 3D plot window opens.
You need to provide the parameters and steps for the calculation of the
surface.

## Development recommendations

The app is written in Python3 (**version 3.15** and newer) and PySide6 (6.2 and
newer).

### Designer

All GUIs were desgned by Qt's Designer. To provide a consistent application
build I strongly recommend to translate the ui files to Python:

`pyside6-uic MainWindow.ui -o MainWindow_ui.py`

and

`pyside6-uic PlotWindow.ui -o PlotWindow_ui.py`

### Resources

To iclude all necessary resources you need the Qt resource system (`.qrc`)
provided by PySide6 from Qt: "pyside6-rcc" (included already in the "pyside6"
package):

`pyside6-rcc resources.qrc -o resources_rc.py`

This file contains all "styles" as text and the images and sounds as binary
code. On macOS I used this command to transform MP3 files to WAV files:

`afconvert -f WAVE -d LEI16 <input>.mp3 <output>.wav`

### Build

To build a standalone app you need "pyinstaller". You have to install it first:

`pip install pyinstaller`

In the next step you have to change in the directory where "main.py" is and
execute the following line in a terminal:

macOS:\
`pyinstaller --noconfirm --windowed --icon=ui/icon.icns --name=qtCalc main.py`

Windows 11:\
`pyinstaller --noconfirm --onefile --windowed --icon=ui/icon.ico --name qtCalc main.py`

Recommendation: In the directory `github-actions` you can find an YAML file to
build for Windows as a GitHub-Action.

## Download & Installation

### macOS

* **[Direct download (.dmg)](https://github.com)** *(Newest version)*
* You may find older versions at the [release site](https://github.com).

#### Installation

1. Download the DMG file and open it via double click.
2. Move the app to your **Applications** folder (`Applications`).
> [IMPORTANT]
> **Initial Launch Notice:** Because this application is not signed via the
  Mac App Store, macOS Gatekeeper may block its initial execution. On newer
  versions of macOS (Sequoia and later), right-clicking to bypass this
  warning is no longer supported.
>
> Should the application be blocked:
> 1. Dismiss the warning prompt.
> 2. Navigate to **System Settings > Privacy & Security**.
> 3. Scroll down to the **Security** section and select **Open Anyway**.
>
> Following this initial authorization, the application will launch normally
  via double-click.

## Notes of thanks

- `ui/error.wav`:
  Sound Effect by
  [Hanifi Şahin](https://pixabay.com/de/users/audley_fergine-32337609/?utm_source=link-attribution&utm_medium=referral&utm_campaign=music&utm_content=280037)
  from
  [Pixabay](https://pixabay.com/sound-effects//?utm_source=link-attribution&utm_medium=referral&utm_campaign=music&utm_content=280037)
- `ui/btn_key.wav`:
  Sound Effect by
  [Vadim](https://pixabay.com/de/users/vadim_makes_sound-54823268/?utm_source=link-attribution&utm_medium=referral&utm_campaign=music&utm_content=547873)
  from
  [Pixabay](https://pixabay.com//?utm_source=link-attribution&utm_medium=referral&utm_campaign=music&utm_content=547873)
- `ui/toogle.wav`:
  Sound Effect by
  [Milan Wulf](https://pixabay.com/de/users/milanwulf-2066474/?utm_source=link-attribution&utm_medium=referral&utm_campaign=music&utm_content=166328)
  from
  [Pixabay](https://pixabay.com/sound-effects//?utm_source=link-attribution&utm_medium=referral&utm_campaign=music&utm_content=166328)
