@echo off
setlocal
cd /d "%~dp0"
set "PY=%USERPROFILE%\anaconda3\python.exe"
if not exist "%PY%" set "PY=%CD%\.venv_zip_reports\Scripts\python.exe"
if not exist "%PY%" (
  where py >nul 2>&1
  if not errorlevel 1 (
    py -3 python\zip_reports\pack_install.py
    goto :after
  )
  where python >nul 2>&1
  if not errorlevel 1 (
    python python\zip_reports\pack_install.py
    goto :after
  )
  echo Python not found.
  pause
  exit /b 1
)
"%PY%" python\zip_reports\pack_install.py
:after
if errorlevel 1 (
  echo.
  echo Pack failed. The window above has the Python error.
  echo If it says Access is denied, close the GUI and any open copy of
  echo dist\Zip_reports_GUI.zip, then double-click this file again.
  pause
  exit /b 1
)
echo.
echo Zip is in dist\Zip_reports_GUI.zip
echo Copy it to the other computer, unzip, then run install_zip_reports_gui.bat
if /i not "%~1"=="/quiet" pause
