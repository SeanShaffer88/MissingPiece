@echo off
setlocal
cd /d "%~dp0"
set "MISSINGPIECE_PYTHON=python"
set "MISSINGPIECE_PYTHON_ARGS="
if exist "%~dp0python-path.txt" goto configured
where py.exe >nul 2>nul
if errorlevel 1 goto run
set "MISSINGPIECE_PYTHON=py"
set "MISSINGPIECE_PYTHON_ARGS=-3"
goto run
:configured
set /p "MISSINGPIECE_PYTHON="<"%~dp0python-path.txt"
:run
"%MISSINGPIECE_PYTHON%" %MISSINGPIECE_PYTHON_ARGS% -m missingpiece gui %*
set "MISSINGPIECE_EXIT=%ERRORLEVEL%"
if not "%MISSINGPIECE_EXIT%"=="0" pause
exit /b %MISSINGPIECE_EXIT%
