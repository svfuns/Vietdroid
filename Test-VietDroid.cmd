@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
where python.exe >nul 2>nul
if errorlevel 1 (
    echo Can cai Python 3 de chay cong cu kiem thu.
    pause
    exit /b 1
)
if "%~1"=="" goto interactive
python "%~dp0Test-VietDroid.py" %*
exit /b %errorlevel%

:interactive
python "%~dp0Test-VietDroid.py" --interactive
set "VITEST_RESULT=%errorlevel%"
pause
exit /b %VITEST_RESULT%
