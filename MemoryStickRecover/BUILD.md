# Build Instructions Quick Reference

## Quick Start

### Run from Source
```bash
pip install -r requirements.txt
python main.py
```

## Windows Build

### One-Folder Build
```bash
pyinstaller --clean --noconfirm build_scripts\pyinstaller_windows_onefile.spec
```
Output: `dist/MemoryStickRecover/` folder

### One-File Build
```bash
pyinstaller --clean --noconfirm build_scripts\pyinstaller_windows.spec
```
Output: `dist/MemoryStickRecover.exe`

### Create Installer
1. Install Inno Setup from https://jrsoftware.org/isinfo.php
2. Open `build_scripts/installer_windows.iss` in Inno Setup Compiler
3. Update the `Source` path in `[Files]` section if needed
4. Build → Compile
5. Output: `dist/MemoryStickRecover_Setup.exe`

## macOS Build

### App Bundle
```bash
pyinstaller --clean --noconfirm build_scripts/pyinstaller_macos.spec
```
Output: `dist/MemoryStickRecover.app`

### Create DMG
1. Open Disk Utility
2. File → New Image → Blank Image
3. Set size (200MB should be enough)
4. Format: Mac OS Extended
5. Copy `MemoryStickRecover.app` to the disk image
6. Create alias to Applications folder
7. Convert to read-only: Images → Convert
8. Save as `MemoryStickRecover.dmg`

## Troubleshooting

### Common Issues

**"Module not found" errors:**
- Ensure all dependencies are installed: `pip install -r requirements.txt`
- Check that PyInstaller can find the modules

**Large executable size:**
- Normal for PySide6 apps (50-100MB+)
- One-file builds are larger but more portable

**Windows: "Failed to execute script"**
- Try one-folder build instead of one-file
- Check that all DLLs are included

**macOS: "App is damaged"**
- Right-click app → Open (first time only)
- Or: `xattr -cr MemoryStickRecover.app`

