@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
    py -3 -c "import sys, tkinter; assert sys.version_info >= (3,10)" >nul 2>&1
    if not errorlevel 1 (
        py -3 hylite_video_check.py --gui
        if errorlevel 1 pause
        exit /b
    )
)
where python >nul 2>&1
if not errorlevel 1 (
    python -c "import sys, tkinter; assert sys.version_info >= (3,10)" >nul 2>&1
    if not errorlevel 1 (
        python hylite_video_check.py --gui
        if errorlevel 1 pause
        exit /b
    )
)
echo Hylite Video Check needs Python 3.10 or later with Tkinter.
echo Install Python for Windows from https://www.python.org/downloads/
echo Enable the PATH option in the Python installer, then open this file again.
pause
