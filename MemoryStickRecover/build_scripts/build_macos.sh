#!/bin/bash
# Build script for macOS
# This script builds a .app bundle for macOS

echo "Building Memory Stick Recovery Utility for macOS..."

# Create dist directory
mkdir -p dist

# Change to project root
cd "$(dirname "$0")/.."

# Build .app bundle
echo ""
echo "Building .app bundle..."
pyinstaller --clean --noconfirm build_scripts/pyinstaller_macos.spec

echo ""
echo "Build complete! Check the dist folder for MemoryStickRecover.app"
echo ""
echo "To create a DMG:"
echo "1. Open Disk Utility"
echo "2. Create a new disk image"
echo "3. Copy MemoryStickRecover.app to the disk image"
echo "4. Create a shortcut to Applications folder"
echo "5. Convert to read-only DMG format"

