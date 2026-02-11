"""
Main Window UI
PySide6-based GUI for Memory Stick Recovery Utility.
"""
import os
import sys
from pathlib import Path
from typing import Optional
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QComboBox, QTextEdit, QLabel, QFileDialog, QMessageBox, QProgressBar,
    QGroupBox, QTableWidget, QTableWidgetItem, QSplitter, QCheckBox,
    QHeaderView, QAbstractItemView, QTabWidget
)
from PySide6.QtCore import Qt, QThread, Signal, QSize
from PySide6.QtGui import QPixmap, QFont, QImage

from recovery.drive_detect import detect_removable_drives, DriveInfo
from recovery.diagnostic import run_diagnostic, DiagnosticResult
from recovery.quick_scan import quick_scan_drive, QuickScanResult
from recovery.deep_scan import deep_scan_drive, DeepScanResult
from recovery.dcim_rebuild import rebuild_dcim_structure, DCIMRebuildResult
import logging


logger = logging.getLogger(__name__)


class ScanWorker(QThread):
    """Worker thread for scanning operations."""
    progress = Signal(int, int, str)  # processed, total, status
    finished = Signal(object)  # result object
    error = Signal(str)
    
    def __init__(self, scan_type: str, drive_path: str, **kwargs):
        super().__init__()
        self.scan_type = scan_type
        self.drive_path = drive_path
        self.kwargs = kwargs
        self._is_cancelled = False
    
    def cancel(self):
        """Cancel the scan operation."""
        self._is_cancelled = True
    
    def run(self):
        """Run the scan operation."""
        try:
            if self.scan_type == "diagnostic":
                result = run_diagnostic(self.drive_path)
                self.finished.emit(result)
            
            elif self.scan_type == "quick":
                output_dir = self.kwargs.get('output_dir')
                result = quick_scan_drive(
                    self.drive_path,
                    output_dir=output_dir,
                    progress_callback=self._progress_callback
                )
                self.finished.emit(result)
            
            elif self.scan_type == "deep":
                output_dir = self.kwargs.get('output_dir', 'recovered')
                result = deep_scan_drive(
                    self.drive_path,
                    output_dir,
                    progress_callback=self._progress_callback
                )
                self.finished.emit(result)
            
            elif self.scan_type == "rebuild":
                result = rebuild_dcim_structure(
                    self.drive_path,
                    restore_to_card=self.kwargs.get('restore_to_card', False),
                    output_dir=self.kwargs.get('output_dir'),
                    progress_callback=self._progress_callback
                )
                self.finished.emit(result)
        
        except Exception as e:
            self.error.emit(str(e))
            logger.exception("Error in scan worker")
    
    def _progress_callback(self, processed: int, total: int, status: str):
        """Internal progress callback."""
        if not self._is_cancelled:
            self.progress.emit(processed, total, status)


class MainWindow(QMainWindow):
    """Main application window."""
    
    def __init__(self):
        super().__init__()
        self.current_drive: Optional[DriveInfo] = None
        self.scan_worker: Optional[ScanWorker] = None
        self.recovered_files: list = []
        self.init_ui()
        self.refresh_drives()
    
    def init_ui(self):
        """Initialize the UI."""
        self.setWindowTitle("Memory Stick Recovery Utility")
        self.setMinimumSize(1200, 800)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QHBoxLayout(central_widget)
        
        # Left panel (controls)
        left_panel = self.create_left_panel()
        main_layout.addWidget(left_panel, 1)
        
        # Right panel with tabs
        right_tabs = QTabWidget()
        
        # Tab 1: Recovery Interface
        recovery_widget = QWidget()
        recovery_layout = QHBoxLayout(recovery_widget)
        
        # Left side: Log and Results
        left_splitter = QSplitter(Qt.Orientation.Vertical)
        
        # Recovery log
        log_group = QGroupBox("Recovery Log")
        log_layout = QVBoxLayout()
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Courier", 9))
        log_layout.addWidget(self.log_text)
        log_group.setLayout(log_layout)
        left_splitter.addWidget(log_group)
        
        # Results table
        results_group = QGroupBox("Recovered Files")
        results_layout = QVBoxLayout()
        self.results_table = QTableWidget()
        self.results_table.setColumnCount(4)
        self.results_table.setHorizontalHeaderLabels(["Filename", "Size", "Method", "Preview"])
        self.results_table.horizontalHeader().setStretchLastSection(True)
        self.results_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.results_table.itemDoubleClicked.connect(self.preview_selected_file)
        results_layout.addWidget(self.results_table)
        results_group.setLayout(results_layout)
        left_splitter.addWidget(results_group)
        
        left_splitter.setSizes([300, 400])
        recovery_layout.addWidget(left_splitter, 2)
        
        # Right side: Image preview
        preview_group = QGroupBox("Image Preview")
        preview_layout = QVBoxLayout()
        self.preview_label = QLabel("No image selected")
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumSize(400, 400)
        self.preview_label.setStyleSheet("border: 1px solid gray; background-color: #f0f0f0;")
        preview_layout.addWidget(self.preview_label)
        preview_group.setLayout(preview_layout)
        recovery_layout.addWidget(preview_group, 1)
        
        right_tabs.addTab(recovery_widget, "Recovery")
        
        # Tab 2: Instructions
        instructions_widget = self.create_instructions_tab()
        right_tabs.addTab(instructions_widget, "Instructions")
        
        main_layout.addWidget(right_tabs, 2)
        
        # Status bar
        self.statusBar().showMessage("Ready")
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.statusBar().addPermanentWidget(self.progress_bar)
    
    def create_left_panel(self) -> QWidget:
        """Create the left control panel."""
        panel = QWidget()
        layout = QVBoxLayout(panel)
        
        # Drive selection
        drive_group = QGroupBox("Drive Selection")
        drive_layout = QVBoxLayout()
        
        self.drive_combo = QComboBox()
        self.drive_combo.currentIndexChanged.connect(self.on_drive_changed)
        drive_layout.addWidget(QLabel("Select Drive:"))
        drive_layout.addWidget(self.drive_combo)
        
        refresh_btn = QPushButton("Refresh Drives")
        refresh_btn.clicked.connect(self.refresh_drives)
        drive_layout.addWidget(refresh_btn)
        
        drive_group.setLayout(drive_layout)
        layout.addWidget(drive_group)
        
        # Output folder
        output_group = QGroupBox("Output Folder")
        output_layout = QVBoxLayout()
        
        self.output_path_label = QLabel("Desktop/Recovered_Photos")
        self.output_path_label.setWordWrap(True)
        output_layout.addWidget(self.output_path_label)
        
        output_btn = QPushButton("Browse...")
        output_btn.clicked.connect(self.select_output_folder)
        output_layout.addWidget(output_btn)
        
        output_group.setLayout(output_layout)
        layout.addWidget(output_group)
        
        # Action buttons
        action_group = QGroupBox("Actions")
        action_layout = QVBoxLayout()
        
        self.diagnostic_btn = QPushButton("Diagnostic")
        self.diagnostic_btn.clicked.connect(lambda: self.start_scan("diagnostic"))
        action_layout.addWidget(self.diagnostic_btn)
        
        self.quick_scan_btn = QPushButton("Quick Scan")
        self.quick_scan_btn.clicked.connect(lambda: self.start_scan("quick"))
        action_layout.addWidget(self.quick_scan_btn)
        
        self.deep_scan_btn = QPushButton("Deep Scan (Carve JPEG)")
        self.deep_scan_btn.clicked.connect(lambda: self.start_scan("deep"))
        action_layout.addWidget(self.deep_scan_btn)
        
        self.rebuild_btn = QPushButton("Rebuild DCIM")
        self.rebuild_btn.clicked.connect(lambda: self.start_scan("rebuild"))
        action_layout.addWidget(self.rebuild_btn)
        
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.cancel_scan)
        self.cancel_btn.setEnabled(False)
        action_layout.addWidget(self.cancel_btn)
        
        action_group.setLayout(action_layout)
        layout.addWidget(action_group)
        
        # Options
        options_group = QGroupBox("Options")
        options_layout = QVBoxLayout()
        
        self.restore_to_card_check = QCheckBox("Restore to Card (Write Mode)")
        self.restore_to_card_check.setToolTip(
            "WARNING: Writing to the card may reduce recovery chances. "
            "Default is to save recovered files locally only."
        )
        options_layout.addWidget(self.restore_to_card_check)
        
        options_group.setLayout(options_layout)
        layout.addWidget(options_group)
        
        layout.addStretch()
        
        return panel
    
    def get_output_folder(self) -> Path:
        """Get the output folder path."""
        desktop = Path.home() / "Desktop"
        if not desktop.exists():
            desktop = Path.home()
        return desktop / "Recovered_Photos"
    
    def select_output_folder(self):
        """Select output folder."""
        default_path = self.get_output_folder()
        folder = QFileDialog.getExistingDirectory(
            self, "Select Output Folder", str(default_path)
        )
        if folder:
            self.output_path_label.setText(folder)
            self.log_message(f"Output folder set to: {folder}")
    
    def refresh_drives(self):
        """Refresh the list of available drives."""
        self.drive_combo.clear()
        drives = detect_removable_drives()
        
        for drive in drives:
            display_text = f"{drive.path} - {drive.label} ({drive.filesystem})"
            self.drive_combo.addItem(display_text, drive)
        
        if drives:
            self.log_message(f"Found {len(drives)} removable drive(s)")
        else:
            self.log_message("No removable drives detected")
    
    def on_drive_changed(self, index: int):
        """Handle drive selection change."""
        if index >= 0:
            self.current_drive = self.drive_combo.itemData(index)
            if self.current_drive:
                self.log_message(f"Selected drive: {self.current_drive.path}")
    
    def start_scan(self, scan_type: str):
        """Start the selected scan operation."""
        if not self.current_drive:
            QMessageBox.warning(self, "No Drive Selected", "Please select a drive first.")
            return
        
        restore_to_card = self.restore_to_card_check.isChecked()
        
        # Warn if writing to card
        if restore_to_card and scan_type in ["rebuild", "quick"]:
            reply = QMessageBox.warning(
                self,
                "Write Mode Warning",
                "WARNING: You are about to write to the memory card.\n\n"
                "This may reduce recovery chances if the card is corrupted.\n\n"
                "It is recommended to save recovered files locally first.\n\n"
                "Do you want to continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        
        # Disable controls
        self.diagnostic_btn.setEnabled(False)
        self.quick_scan_btn.setEnabled(False)
        self.deep_scan_btn.setEnabled(False)
        self.rebuild_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Clear previous results
        self.results_table.setRowCount(0)
        self.recovered_files.clear()
        self.log_message(f"\n=== Starting {scan_type.upper()} ===")
        self.log_message(f"Drive: {self.current_drive.path}")
        
        # Get output folder
        output_folder = self.get_output_folder()
        if hasattr(self, 'output_path_label') and self.output_path_label.text() != "Desktop/Recovered_Photos":
            try:
                output_folder = Path(self.output_path_label.text())
            except:
                pass
        
        # Create worker thread
        kwargs = {}
        if scan_type in ["quick", "deep"]:
            kwargs['output_dir'] = str(output_folder)
        elif scan_type == "rebuild":
            if restore_to_card:
                kwargs['restore_to_card'] = True
            else:
                kwargs['output_dir'] = str(output_folder)
        
        self.scan_worker = ScanWorker(scan_type, self.current_drive.path, **kwargs)
        
        # Connect signals
        self.scan_worker.progress.connect(self.on_scan_progress)
        self.scan_worker.finished.connect(self.on_scan_finished)
        self.scan_worker.error.connect(self.on_scan_error)
        
        # Start scan
        self.scan_worker.start()
    
    def cancel_scan(self):
        """Cancel the current scan operation."""
        if self.scan_worker and self.scan_worker.isRunning():
            self.scan_worker.cancel()
            self.scan_worker.terminate()
            self.scan_worker.wait()
            self.log_message("\n=== Scan Cancelled ===")
            self.diagnostic_btn.setEnabled(True)
            self.quick_scan_btn.setEnabled(True)
            self.deep_scan_btn.setEnabled(True)
            self.rebuild_btn.setEnabled(True)
            self.cancel_btn.setEnabled(False)
            self.progress_bar.setVisible(False)
    
    def on_scan_progress(self, processed: int, total: int, status: str):
        """Handle scan progress updates."""
        if total > 0:
            progress = int((processed / total) * 100)
            self.progress_bar.setValue(progress)
        self.statusBar().showMessage(status)
        self.log_message(f"Progress: {processed}/{total} - {status}")
    
    def on_scan_finished(self, result):
        """Handle scan completion."""
        self.progress_bar.setVisible(False)
        self.diagnostic_btn.setEnabled(True)
        self.quick_scan_btn.setEnabled(True)
        self.deep_scan_btn.setEnabled(True)
        self.rebuild_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        
        if isinstance(result, DiagnosticResult):
            self.handle_diagnostic_result(result)
        elif isinstance(result, QuickScanResult):
            self.handle_quick_scan_result(result)
        elif isinstance(result, DeepScanResult):
            self.handle_deep_scan_result(result)
        elif isinstance(result, DCIMRebuildResult):
            self.handle_rebuild_result(result)
        
        self.statusBar().showMessage("Scan complete")
        self.log_message("\n=== Scan Complete ===")
    
    def on_scan_error(self, error_msg: str):
        """Handle scan errors."""
        QMessageBox.critical(self, "Scan Error", f"An error occurred:\n{error_msg}")
        self.log_message(f"\nERROR: {error_msg}")
        self.diagnostic_btn.setEnabled(True)
        self.quick_scan_btn.setEnabled(True)
        self.deep_scan_btn.setEnabled(True)
        self.rebuild_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.progress_bar.setVisible(False)
    
    def handle_diagnostic_result(self, result: DiagnosticResult):
        """Handle diagnostic results."""
        status_dict = result.to_dict()
        self.log_message("\nDiagnostic Results:")
        for key, value in status_dict.items():
            self.log_message(f"  {key}: {value}")
        
        if result.errors:
            self.log_message(f"  Errors: {len(result.errors)}")
            for error in result.errors:
                self.log_message(f"    - {error}")
    
    def handle_quick_scan_result(self, result: QuickScanResult):
        """Handle quick scan results."""
        self.log_message(f"\nQuick Scan Results:")
        self.log_message(f"  Files found: {len(result.found_files)}")
        self.log_message(f"  Hidden files: {len(result.hidden_files)}")
        
        if result.errors:
            self.log_message(f"  Errors: {len(result.errors)}")
            for error in result.errors:
                self.log_message(f"    - {error}")
        
        # Add files to results table
        for file_info in result.found_files:
            self.add_file_to_table(
                Path(file_info['path']).name,
                file_info['size'],
                "filesystem",
                file_info.get('copied_to', file_info['path'])
            )
    
    def handle_deep_scan_result(self, result: DeepScanResult):
        """Handle deep scan results."""
        self.log_message(f"\nDeep Scan Results:")
        self.log_message(f"  JPEG signatures found: {len(result.signatures_found)}")
        self.log_message(f"  Files recovered: {len(result.recovered_files)}")
        
        if result.errors:
            self.log_message(f"  Errors: {len(result.errors)}")
            for error in result.errors:
                self.log_message(f"    - {error}")
        
        # Add recovered files to results table
        for file_info in result.recovered_files:
            self.add_file_to_table(
                Path(file_info['saved_path']).name,
                file_info['size'],
                file_info.get('method', 'carved'),
                file_info['saved_path']
            )
    
    def handle_rebuild_result(self, result: DCIMRebuildResult):
        """Handle DCIM rebuild results."""
        self.log_message(f"\nDCIM Rebuild Results:")
        self.log_message(f"  DCIM created: {result.dcim_created}")
        self.log_message(f"  Active folder created: {result.active_folder_created}")
        self.log_message(f"  Files processed: {len(result.files_moved)}")
        
        if result.errors:
            self.log_message(f"  Errors: {len(result.errors)}")
            for error in result.errors:
                self.log_message(f"    - {error}")
        
        # Add files to results table
        for file_info in result.files_moved:
            self.add_file_to_table(
                Path(file_info['dest']).name,
                Path(file_info['dest']).stat().st_size if Path(file_info['dest']).exists() else 0,
                "rebuilt",
                file_info['dest']
            )
    
    def add_file_to_table(self, filename: str, size: int, method: str, file_path: str):
        """Add a file to the results table."""
        row = self.results_table.rowCount()
        self.results_table.insertRow(row)
        
        self.results_table.setItem(row, 0, QTableWidgetItem(filename))
        self.results_table.setItem(row, 1, QTableWidgetItem(self.format_size(size)))
        self.results_table.setItem(row, 2, QTableWidgetItem(method))
        
        preview_btn = QPushButton("Preview")
        preview_btn.clicked.connect(lambda: self.preview_file(file_path))
        self.results_table.setCellWidget(row, 3, preview_btn)
        
        self.recovered_files.append(file_path)
    
    def format_size(self, size: int) -> str:
        """Format file size in human-readable format."""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    
    def preview_selected_file(self, item: QTableWidgetItem):
        """Preview file when double-clicked."""
        row = item.row()
        if row < len(self.recovered_files):
            file_path = self.recovered_files[row]
            self.preview_file(file_path)
    
    def preview_file(self, file_path: str):
        """Preview an image file."""
        try:
            path = Path(file_path)
            if not path.exists():
                self.preview_label.setText("File not found")
                return
            
            # Load image
            pixmap = QPixmap(str(path))
            if pixmap.isNull():
                self.preview_label.setText("Not a valid image")
                return
            
            # Scale to fit preview area
            scaled_pixmap = pixmap.scaled(
                self.preview_label.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.preview_label.setPixmap(scaled_pixmap)
            self.log_message(f"Previewing: {path.name}")
        
        except Exception as e:
            self.preview_label.setText(f"Error loading image: {e}")
            logger.exception("Error previewing image")
    
    def create_instructions_tab(self) -> QWidget:
        """Create the instructions/help tab."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # Instructions text
        instructions_text = QTextEdit()
        instructions_text.setReadOnly(True)
        instructions_text.setFont(QFont("Arial", 10))
        
        instructions_html = """
        <html>
        <head>
        <style>
        body { font-family: Arial, sans-serif; line-height: 1.6; }
        h1 { color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }
        h2 { color: #34495e; margin-top: 20px; }
        h3 { color: #555; margin-top: 15px; }
        .warning { background-color: #fff3cd; border-left: 4px solid #ffc107; padding: 10px; margin: 10px 0; }
        .info { background-color: #d1ecf1; border-left: 4px solid #17a2b8; padding: 10px; margin: 10px 0; }
        .step { background-color: #f8f9fa; padding: 10px; margin: 5px 0; border-radius: 5px; }
        ul { margin-left: 20px; }
        li { margin: 5px 0; }
        code { background-color: #f4f4f4; padding: 2px 6px; border-radius: 3px; font-family: 'Courier New', monospace; }
        </style>
        </head>
        <body>
        
        <h1>Memory Stick Recovery Utility - Instructions</h1>
        
        <div class="info">
        <strong>Welcome!</strong> This tool helps recover photos from corrupted Sony Memory Stick cards 
        that show "No Photos" or "No Media" errors in cameras.
        </div>
        
        <h2>Quick Start Guide</h2>
        
        <div class="step">
        <strong>Step 1:</strong> Connect your memory stick to your computer and wait for it to be recognized.
        </div>
        
        <div class="step">
        <strong>Step 2:</strong> Select your memory stick from the "Drive Selection" dropdown. 
        If you don't see it, click "Refresh Drives".
        </div>
        
        <div class="step">
        <strong>Step 3:</strong> Choose an output folder where recovered files will be saved. 
        Default is <code>Desktop/Recovered_Photos</code>.
        </div>
        
        <div class="step">
        <strong>Step 4:</strong> Click one of the action buttons to start recovery:
        <ul>
        <li><strong>Diagnostic</strong> - Check card health and structure (read-only)</li>
        <li><strong>Quick Scan</strong> - Find visible JPG files on the card</li>
        <li><strong>Deep Scan</strong> - Carve JPEG files from raw sectors (most thorough)</li>
        <li><strong>Rebuild DCIM</strong> - Repair folder structure</li>
        </ul>
        </div>
        
        <div class="step">
        <strong>Step 5:</strong> Wait for the scan to complete. Monitor progress in the log console.
        </div>
        
        <div class="step">
        <strong>Step 6:</strong> Review recovered files in the results table. Double-click or click 
        "Preview" to view images.
        </div>
        
        <h2>Recovery Modes Explained</h2>
        
        <h3>Diagnostic Mode</h3>
        <ul>
        <li><strong>Purpose:</strong> Check the health of your memory stick without making any changes</li>
        <li><strong>What it does:</strong> Scans for DCIM folder, active folders (100MSDCF), hidden files, 
        .nomedia files, and filesystem type</li>
        <li><strong>When to use:</strong> First step - understand what's wrong with your card</li>
        <li><strong>Safety:</strong> Completely read-only, no files are modified</li>
        </ul>
        
        <h3>Quick Scan</h3>
        <ul>
        <li><strong>Purpose:</strong> Quickly find JPG/JPEG files that are visible in the filesystem</li>
        <li><strong>What it does:</strong> Scans the entire drive for image files, detects hidden/system 
        attributes, and copies files to output folder</li>
        <li><strong>When to use:</strong> When files are present but hidden or inaccessible</li>
        <li><strong>Speed:</strong> Fast - typically completes in seconds to minutes</li>
        </ul>
        
        <h3>Deep Scan (Carve JPEG)</h3>
        <ul>
        <li><strong>Purpose:</strong> Recover JPEG files even when directory structure is corrupted</li>
        <li><strong>What it does:</strong> Scans raw sectors looking for JPEG signatures (FF D8 FF header, 
        FF D9 footer) and extracts complete image files</li>
        <li><strong>When to use:</strong> When Quick Scan finds nothing, or when the card shows severe corruption</li>
        <li><strong>Speed:</strong> Slower - can take 10-30 minutes depending on card size</li>
        <li><strong>Best for:</strong> Severely corrupted cards where directory index is lost</li>
        </ul>
        
        <h3>Rebuild DCIM</h3>
        <ul>
        <li><strong>Purpose:</strong> Repair the DCIM folder structure that cameras expect</li>
        <li><strong>What it does:</strong> Creates <code>/DCIM/100MSDCF</code> folder structure and organizes 
        recovered images into it</li>
        <li><strong>When to use:</strong> After recovering files, to make the card readable by cameras again</li>
        <li><strong>Options:</strong> Can save locally or restore to card (with warning)</li>
        </ul>
        
        <h2>Safety Features</h2>
        
        <div class="warning">
        <strong>⚠️ Important Safety Information:</strong>
        <ul>
        <li>All operations are <strong>read-only by default</strong> - files are saved to your computer, not the card</li>
        <li>The "Restore to Card" option requires explicit confirmation and shows warnings</li>
        <li>Writing to a corrupted card may reduce recovery chances - always recover locally first</li>
        <li>Never remove the card during a scan operation</li>
        </ul>
        </div>
        
        <h2>Tips for Best Results</h2>
        
        <ul>
        <li><strong>Start with Diagnostic:</strong> Understand what's wrong before attempting recovery</li>
        <li><strong>Try Quick Scan first:</strong> It's faster and may find all your files</li>
        <li><strong>Use Deep Scan if needed:</strong> If Quick Scan finds nothing, Deep Scan can recover 
        files even from corrupted sectors</li>
        <li><strong>Save locally first:</strong> Always recover to your computer before considering restoring to card</li>
        <li><strong>Check recovered files:</strong> Preview images to verify they're complete and not corrupted</li>
        <li><strong>Don't format the card:</strong> Formatting will make recovery much harder or impossible</li>
        </ul>
        
        <h2>Troubleshooting</h2>
        
        <h3>No drives detected</h3>
        <ul>
        <li>Ensure the memory stick is properly connected</li>
        <li>Wait a few seconds and click "Refresh Drives"</li>
        <li>Check that the card is mounted in your operating system</li>
        <li>On macOS/Linux, you may need to grant disk access permissions</li>
        </ul>
        
        <h3>Scan finds no files</h3>
        <ul>
        <li>Try Deep Scan - it can recover files even when directory is corrupted</li>
        <li>Check the log console for error messages</li>
        <li>Verify the card isn't completely blank or formatted</li>
        </ul>
        
        <h3>Permission errors</h3>
        <ul>
        <li>On Windows: Run the application as Administrator if needed</li>
        <li>On macOS: Grant Full Disk Access in System Preferences → Security & Privacy</li>
        <li>On Linux: You may need to run with <code>sudo</code> for raw device access</li>
        </ul>
        
        <h3>Recovered images are corrupted</h3>
        <ul>
        <li>Some files may be partially recoverable - this is normal for severely damaged cards</li>
        <li>Try Deep Scan multiple times - it may find different files each time</li>
        <li>Check the file size - very small files are likely incomplete</li>
        </ul>
        
        <h2>Understanding the Results Table</h2>
        
        <ul>
        <li><strong>Filename:</strong> Name of the recovered file</li>
        <li><strong>Size:</strong> File size in bytes (KB, MB, GB)</li>
        <li><strong>Method:</strong> How the file was recovered:
        <ul>
        <li><code>filesystem</code> - Found via Quick Scan</li>
        <li><code>carved</code> - Recovered via Deep Scan (file carving)</li>
        <li><code>rebuilt</code> - Organized via DCIM Rebuild</li>
        </ul>
        </li>
        <li><strong>Preview:</strong> Click to view the image in the preview panel</li>
        </ul>
        
        <h2>File Locations</h2>
        
        <ul>
        <li><strong>Recovered files:</strong> Saved to the output folder you selected (default: Desktop/Recovered_Photos)</li>
        <li><strong>Log files:</strong> Saved to <code>logs/recovery.log</code> in the application directory</li>
        </ul>
        
        <div class="info">
        <strong>Need more help?</strong> Check the log console for detailed information about each operation. 
        All actions are logged with timestamps and error details.
        </div>
        
        </body>
        </html>
        """
        
        instructions_text.setHtml(instructions_html)
        layout.addWidget(instructions_text)
        
        return widget
    
    def log_message(self, message: str):
        """Add a message to the log."""
        self.log_text.append(message)
        # Auto-scroll to bottom
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

