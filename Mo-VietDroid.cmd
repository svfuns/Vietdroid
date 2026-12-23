@echo off
where pythonw.exe >nul 2>nul
if errorlevel 1 (
    echo Can cai Python 3 co Tkinter de mo VietDroid.
    pause
    exit /b 1
)
start "VietDroid" pythonw.exe "%~dp0VietDroid.pyw"
