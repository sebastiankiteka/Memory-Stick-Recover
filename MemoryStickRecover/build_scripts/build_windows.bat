@echo off
REM Build script for Windows
REM This script builds both one-folder and one-file distributions

echo Building Memory Stick Recovery Utility for Windows...

REM Create dist directory
if not exist "dist" mkdir dist

REM Change to project root
cd ..

REM Build one-folder distribution
echo.
echo Building one-folder distribution...
pyinstaller --clean --noconfirm build_scripts\pyinstaller_windows_onefile.spec

REM Build one-file distribution
echo.
echo Building one-file distribution...
pyinstaller --clean --noconfirm build_scripts\pyinstaller_windows.spec

echo.
echo Build complete! Check the dist folder for outputs.
echo.
echo To create an installer, run Inno Setup Compiler with build_scripts\installer_windows.iss
pause

