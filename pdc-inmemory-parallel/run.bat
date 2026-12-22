@echo off
setlocal
cd /d "%~dp0"
set "PYTHON_EXE="

if exist ".venv\Scripts\python.exe" (
    set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
    goto check_dependencies
)

rem Some Windows installations keep Python outside the PATH.
if exist "%USERPROFILE%\AppData\Local\Python\bin\python.exe" (
    "%USERPROFILE%\AppData\Local\Python\bin\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=%USERPROFILE%\AppData\Local\Python\bin\python.exe"
)
if defined PYTHON_EXE goto check_dependencies
if exist "%LOCALAPPDATA%\Python\bin\python.exe" (
    "%LOCALAPPDATA%\Python\bin\python.exe" -c "import sys" >nul 2>&1
    if not errorlevel 1 set "PYTHON_EXE=%LOCALAPPDATA%\Python\bin\python.exe"
)
if defined PYTHON_EXE goto check_dependencies

for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON_EXE=%%P"
if defined PYTHON_EXE goto check_dependencies
for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PYTHON_EXE=%%P"
if not defined PYTHON_EXE goto missing_python

:check_dependencies
"%PYTHON_EXE%" -c "import tkinter, customtkinter, PIL, matplotlib, psutil, numpy" >nul 2>&1
if not errorlevel 1 goto launch

if exist ".venv\Scripts\python.exe" goto install_dependencies
"%PYTHON_EXE%" -m venv .venv
if errorlevel 1 goto failed

:install_dependencies
set "PYTHON_EXE=%CD%\.venv\Scripts\python.exe"
"%PYTHON_EXE%" -m pip install -r requirements.txt
if errorlevel 1 goto failed

:launch
"%PYTHON_EXE%" main.py
if errorlevel 1 goto failed
exit /b 0

:missing_python
echo Python 3 was not found. Install Python with Tkinter and try again.
goto failed

:failed
echo MemCore could not start. See the error above.
pause
exit /b 1
