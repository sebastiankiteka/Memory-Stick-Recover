# Memory Stick Recovery Utility

A cross-platform desktop application for recovering photos and repairing folder structure on legacy Sony Memory Stick / Memory Stick Duo cards that show "No Photos" or "No Media" in cameras.

## Features

### Core Recovery Features

- **Safe Mount & Read-Only Mode**: Automatically detects removable drives and operates in read-only mode by default
- **DCIM Diagnostic Engine**: Scans for missing DCIM folders, hidden files, and filesystem corruption
- **Hidden File Recovery**: Detects and recovers hidden JPEG files, removes hidden/system attributes
- **Raw Image Recovery Engine**: Performs file carving by scanning raw sectors for JPEG signatures (FF D8 FF header, FF D9 footer)
- **DCIM Rebuilder**: Rebuilds Sony-style camera directory layout (DCIM/100MSDCF)
- **Multiple Recovery Modes**: Diagnostic, Quick Scan, Deep Scan, and DCIM Rebuild

### Safety Features

- **Read-Only by Default**: Never writes to the card unless explicitly confirmed
- **User Confirmation**: Warns before any write operations
- **Corruption Protection**: Prevents further damage to corrupted cards

## Requirements

- Python 3.11+
- PySide6 (Qt for Python)
- Pillow (for image handling)
- psutil (for drive detection)
- PyInstaller (for building executables)

### Windows Additional Requirements

For full Windows functionality (hidden file detection), install:
```bash
pip install pywin32
```

For creating Windows installer:
- Inno Setup 6+ (download from https://jrsoftware.org/isinfo.php)

## Installation

### Development Setup

1. Clone or download this repository
2. Install dependencies:
```bash
pip install -r requirements.txt
```

### Windows (Optional - for hidden file support)
```bash
pip install pywin32
```

### Running from Source

```bash
python main.py
```

## Building the Application

### Build on Windows

#### Prerequisites
- Python 3.11+ installed
- PyInstaller installed (`pip install pyinstaller`)
- (Optional) Inno Setup for creating installer

#### Steps

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Build executable:**
   ```bash
   # Option 1: Use the build script
   build_scripts\build_windows.bat
   
   # Option 2: Build manually
   pyinstaller --clean --noconfirm build_scripts\pyinstaller_windows_onefile.spec
   ```

3. **Output locations:**
   - One-folder build: `dist/MemoryStickRecover/`
   - One-file build: `dist/MemoryStickRecover.exe`

4. **Create installer (optional):**
   - Open `build_scripts/installer_windows.iss` in Inno Setup Compiler
   - Update paths if needed (especially `Source: "dist\MemoryStickRecover\*"`)
   - Build the installer
   - Output: `dist/MemoryStickRecover_Setup.exe`

The installer will:
- Install to `Program Files\MemoryStickRecover`
- Add Start Menu shortcut
- Optionally add Desktop shortcut
- Create uninstaller

### Build on macOS

#### Prerequisites
- Python 3.11+ installed
- PyInstaller installed (`pip install pyinstaller`)
- macOS development tools (Xcode Command Line Tools)

#### Steps

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Build .app bundle:**
   ```bash
   # Option 1: Use the build script
   chmod +x build_scripts/build_macos.sh
   ./build_scripts/build_macos.sh
   
   # Option 2: Build manually
   pyinstaller --clean --noconfirm build_scripts/pyinstaller_macos.spec
   ```

3. **Output location:**
   - App bundle: `dist/MemoryStickRecover.app`

4. **Create DMG (optional):**
   - Open Disk Utility
   - Create a new disk image (read/write)
   - Copy `MemoryStickRecover.app` to the disk image
   - Create a shortcut to Applications folder
   - Convert to read-only DMG format
   - Save as `MemoryStickRecover.dmg`

## Usage

### Recovery Modes

1. **Diagnostic**: Check DCIM structure, hidden files, .nomedia, filesystem health
   - Read-only operation
   - No file recovery
   - Provides status report

2. **Quick Scan**: Locate JPG/JPEG files in filesystem
   - Detects hidden/system attributes
   - Optionally copies files to output folder
   - Fast filesystem-based recovery

3. **Deep Scan (Carve JPEG)**: Raw JPEG carving using signatures
   - Scans for JPEG headers (FF D8 FF) and footers (FF D9)
   - Extracts bytes between header/footer
   - Recovers files even if directory index is lost
   - Saves to output folder (NOT back to card)

4. **Rebuild DCIM**: Create /DCIM/100MSDCF structure
   - Creates folder structure
   - Optionally copies recovered images into it
   - Can restore to card (with warning) or save locally

### Workflow

1. **Select Drive**: Choose your memory stick from the dropdown
2. **Set Output Folder**: Choose where to save recovered files (default: Desktop/Recovered_Photos)
3. **Choose Action**: Click Diagnostic, Quick Scan, Deep Scan, or Rebuild DCIM
4. **Monitor Progress**: Watch the progress bar and log console
5. **Review Results**: Check the results table and preview images
6. **Preview Images**: Double-click or click Preview button to view recovered images

### Safety Warnings

- **Default Behavior**: All operations save files locally by default
- **Restore to Card**: Only enabled if you check "Restore to Card (Write Mode)"
- **Confirmation Required**: You'll be warned before any write operation to the card
- **Recommendation**: Always recover to local folder first, then optionally restore to card

## Project Structure

```
MemoryStickRecover/
├── main.py                    # Application entry point
├── app/
│   └── window.py              # PySide6 main window
├── recovery/
│   ├── drive_detect.py        # Drive detection
│   ├── diagnostic.py          # Diagnostic engine
│   ├── quick_scan.py          # Quick scan engine
│   ├── deep_scan.py           # Deep scan (file carving) engine
│   └── dcim_rebuild.py        # DCIM folder rebuilder
├── utils/
│   ├── file_signatures.py     # JPEG signature scanner
│   └── logging.py             # Logging configuration
├── build_scripts/
│   ├── pyinstaller_windows.spec
│   ├── pyinstaller_windows_onefile.spec
│   ├── pyinstaller_macos.spec
│   ├── installer_windows.iss  # Inno Setup script
│   ├── build_windows.bat       # Windows build script
│   └── build_macos.sh         # macOS build script
├── logs/                      # Recovery logs
├── assets/                    # Application assets (icons, etc.)
└── requirements.txt           # Python dependencies
```

## Technical Details

### JPEG Recovery

The deep scan engine uses file carving techniques:
- Scans for JPEG header signature: `FF D8 FF`
- Looks for JPEG footer signature: `FF D9`
- Validates JPEG structure and extracts dimensions
- Recovers complete JPEG files even from corrupted filesystems

### DCIM Structure

Sony Memory Stick format:
```
/DCIM/
  /100MSDCF/
    IMG_0001.JPG
    IMG_0002.JPG
    ...
```

The tool automatically detects the next available folder number (100, 101, 102, etc.)

### Safety

- **Default Read-Only**: All operations default to read-only mode
- **Confirmation Required**: Write operations require explicit user confirmation
- **Local Recovery First**: Recovered files are saved locally by default
- **No Auto-Format**: Never automatically formats or deletes data

## Limitations

- Raw sector access requires administrator/root privileges on most systems
- Some advanced filesystem repair may require specialized tools
- Very heavily corrupted cards may have limited recovery success
- Hidden file detection on Windows requires pywin32 (optional)

## Logging

Recovery operations are logged to `logs/recovery.log` with timestamps and detailed information about:
- Files found and recovered
- Sector locations
- Errors encountered
- Recovery statistics

## Troubleshooting

### Windows Build Issues

- **"PyInstaller not found"**: Install with `pip install pyinstaller`
- **"Module not found"**: Ensure all dependencies are installed: `pip install -r requirements.txt`
- **Large executable size**: This is normal for PySide6 applications (50-100MB+)

### macOS Build Issues

- **Code signing warnings**: You may need to sign the app for distribution
- **Gatekeeper warnings**: Users may need to right-click and select "Open" the first time

### Runtime Issues

- **No drives detected**: Ensure the memory stick is properly connected and mounted
- **Permission errors**: On macOS/Linux, you may need to grant disk access permissions
- **Hidden files not detected (Windows)**: Install pywin32: `pip install pywin32`

## License

This utility is provided as-is for data recovery purposes. Use at your own risk.

## Disclaimer

This tool is designed to help recover data from corrupted memory cards. While it uses safe read-only operations by default, any write operations to a corrupted card may reduce recovery chances. Always attempt recovery to a local drive first before writing back to the card.
