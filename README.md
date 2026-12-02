# qtCalc

Calculator written with Python 3 and PySide 6 (Qt GUI framework for Python)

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
`pyinstaller --windowed --icon=ui/icon.icns --name=qtCalc main.py`

Windows 11:\
`pyinstaller --noconsole --onefile --icon=ui/Calculator.ico main.py`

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
