"""
Memory Stick Recovery Utility
Main entry point for the application.
"""
import sys
import os
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from app.window import MainWindow
from utils.logging import setup_logging


def main():
    """Main application entry point."""
    # Setup logging
    logger = setup_logging()
    logger.info("Starting Memory Stick Recovery Utility")
    
    # Create Qt application
    app = QApplication(sys.argv)
    app.setApplicationName("Memory Stick Recovery Utility")
    app.setOrganizationName("MemoryStickRecover")
    
    # Enable high DPI scaling
    app.setAttribute(Qt.ApplicationAttribute.AA_EnableHighDpiScaling, True)
    app.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)
    
    # Create and show main window
    window = MainWindow()
    window.show()
    
    # Run application
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
