@echo off
setlocal EnableExtensions

REM UNC path (\\Mac\Home\...) is not supported as cwd; pushd maps it to a drive letter.
pushd "%~dp0" || (
    echo Failed to open script folder.
    echo Copy this folder to a local path, e.g. C:\Tools\port-app
    pause
    exit /b 1
)

where python >nul 2>&1
if errorlevel 1 (
    echo Python not found. Install from https://www.python.org/
    popd
    pause
    exit /b 1
)

python -c "import psutil" >nul 2>&1
if errorlevel 1 (
    echo Installing dependencies...
    python -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Failed to install dependencies.
        popd
        pause
        exit /b 1
    )
)

python app.py
set "RC=%errorlevel%"
popd
if not "%RC%"=="0" pause
exit /b %RC%
