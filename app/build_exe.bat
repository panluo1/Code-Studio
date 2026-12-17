@echo off
REM Rebuild the standalone exe.  Double-click or run:  build_exe.bat
REM (The .ps1 next to it is blocked by PowerShell execution policy on this machine.)
setlocal
cd /d "%~dp0"

echo == PyInstaller build ==
python -m PyInstaller --noconfirm --noconsole --onedir --name CodeStudio --paths . main.py
if errorlevel 1 goto :failed

echo == copying config next to the exe ==
xcopy /E /I /Y config dist\CodeStudio\config >nul

echo == cleaning build artifacts ==
if exist build rmdir /S /Q build
if exist CodeStudio.spec del /Q CodeStudio.spec

if exist dist\CodeStudio\CodeStudio.exe (
    echo OK: %~dp0dist\CodeStudio\CodeStudio.exe
) else (
    goto :failed
)
goto :eof

:failed
echo FAILED: exe not produced
exit /b 1
