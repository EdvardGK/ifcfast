@echo off
setlocal
set "PATH=%USERPROFILE%\.cargo\bin;C:\Program Files (x86)\Microsoft Visual Studio\Installer;%~dp0.venv\Scripts;%PATH%"
set "VIRTUAL_ENV=%~dp0.venv"
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 (
  echo vcvars failed
  exit /b 1
)
cd /d "%~dp0"
"%~dp0.venv\Scripts\maturin.exe" develop --release
exit /b %errorlevel%
