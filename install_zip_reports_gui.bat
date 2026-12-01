@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "QUIET="
if /i "%~1"=="/quiet" set "QUIET=1"

echo.
echo  ALCES zip reports installer
echo  %CD%
echo.

set "REQ=%CD%\python\zip_reports\requirements-gui.txt"
if not exist "%REQ%" (
  echo Missing %REQ%
  echo Unzip the whole Zip_reports_GUI folder, then run this file from inside it.
  if not defined QUIET pause
  exit /b 1
)

call :find_base_python
if not defined BASEPY (
  echo Python 3.10+ was not found.
  echo Install it from https://www.python.org/downloads/
  echo Check "Add python.exe to PATH" and leave tcl/tk enabled.
  echo Anaconda or Miniconda is also fine.
  if not defined QUIET pause
  exit /b 1
)
echo Using %BASEPY%

"%BASEPY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 (
  echo Need Python 3.10 or newer.
  if not defined QUIET pause
  exit /b 1
)
"%BASEPY%" -c "import tkinter"
if errorlevel 1 (
  echo This Python is missing Tkinter, which the window needs.
  echo Reinstall Python from python.org and leave tcl/tk enabled.
  if not defined QUIET pause
  exit /b 1
)

set "VENVPY=%CD%\.venv_zip_reports\Scripts\python.exe"
if not exist "%VENVPY%" (
  echo Creating virtual environment .venv_zip_reports
  "%BASEPY%" -m venv .venv_zip_reports
  if errorlevel 1 (
    echo Could not create .venv_zip_reports
    if not defined QUIET pause
    exit /b 1
  )
)

echo Installing packages
"%VENVPY%" -m pip install --upgrade pip
if errorlevel 1 goto :pipfail
"%VENVPY%" -m pip install -r "%REQ%"
if errorlevel 1 goto :pipfail

echo Checking the GUI
"%VENVPY%" python\zip_reports\gui.py --check
if errorlevel 1 (
  echo GUI check failed.
  if not defined QUIET pause
  exit /b 1
)

if not defined QUIET call :desktop_shortcut

echo.
echo  Installed.
echo  Double-click run_zip_reports_gui.bat to open the window.
echo  Browse to your Cutblock Sequencer or Scenario PopDyn zip folder.
echo.
if not defined QUIET pause
exit /b 0

:pipfail
echo pip install failed. Check the network and try again.
if not defined QUIET pause
exit /b 1

:find_base_python
set "BASEPY="
if exist "%USERPROFILE%\anaconda3\python.exe" (
  set "BASEPY=%USERPROFILE%\anaconda3\python.exe"
  goto :eof
)
if exist "%USERPROFILE%\miniconda3\python.exe" (
  set "BASEPY=%USERPROFILE%\miniconda3\python.exe"
  goto :eof
)
if exist "%LOCALAPPDATA%\anaconda3\python.exe" (
  set "BASEPY=%LOCALAPPDATA%\anaconda3\python.exe"
  goto :eof
)
if exist "%LOCALAPPDATA%\miniconda3\python.exe" (
  set "BASEPY=%LOCALAPPDATA%\miniconda3\python.exe"
  goto :eof
)
where py >nul 2>&1
if not errorlevel 1 (
  for /f "delims=" %%I in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do (
    set "BASEPY=%%I"
    goto :eof
  )
)
where python >nul 2>&1
if not errorlevel 1 (
  for /f "delims=" %%I in ('python -c "import sys; print(sys.executable)" 2^>nul') do (
    set "BASEPY=%%I"
    goto :eof
  )
)
goto :eof

:desktop_shortcut
set "LNK=%USERPROFILE%\Desktop\ALCES zip reports.lnk"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$sc = $ws.CreateShortcut('%LNK%');" ^
  "$sc.TargetPath = '%CD%\run_zip_reports_gui.bat';" ^
  "$sc.WorkingDirectory = '%CD%';" ^
  "$sc.WindowStyle = 7;" ^
  "$sc.Description = 'ALCES zip reports GUI';" ^
  "$sc.Save();"
if exist "%LNK%" echo Desktop shortcut: %LNK%
goto :eof
