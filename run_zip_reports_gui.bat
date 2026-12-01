@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PY="
if exist "%CD%\.venv_zip_reports\Scripts\python.exe" set "PY=%CD%\.venv_zip_reports\Scripts\python.exe"
if not defined PY if exist "%CD%\.venv_popdyn\Scripts\python.exe" set "PY=%CD%\.venv_popdyn\Scripts\python.exe"
if not defined PY if exist "%USERPROFILE%\anaconda3\python.exe" set "PY=%USERPROFILE%\anaconda3\python.exe"
if not defined PY if exist "%USERPROFILE%\miniconda3\python.exe" set "PY=%USERPROFILE%\miniconda3\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\anaconda3\python.exe" set "PY=%LOCALAPPDATA%\anaconda3\python.exe"
if not defined PY if exist "%LOCALAPPDATA%\miniconda3\python.exe" set "PY=%LOCALAPPDATA%\miniconda3\python.exe"
if not defined PY (
  where py >nul 2>&1
  if not errorlevel 1 (
    for /f "delims=" %%I in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%I"
  )
)
if not defined PY (
  where python >nul 2>&1
  if not errorlevel 1 (
    for /f "delims=" %%I in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PY=%%I"
  )
)

if not defined PY (
  echo Python not found. Install Python 3.10+ with Tcl/Tk, or use the Anaconda python.
  pause
  exit /b 1
)

"%PY%" python\zip_reports\gui.py %*
if errorlevel 1 pause
