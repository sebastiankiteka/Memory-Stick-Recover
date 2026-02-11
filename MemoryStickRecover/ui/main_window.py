"""
Main Window UI
PyQt6-based GUI for Memory Stick Recovery Utility.
"""
import sys
import os
from pathlib import Path
from typing import Optional
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QComboBox, QTextEdit, QLabel, QFileDialog, QMessageBox, QProgressBar,
    QGroupBox, QListWidget, QListWidgetItem, QSplitter, QCheckBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QPixmap, QFont

from recovery.deep_scan import deep_scan_drive, DeepScanResult
from recovery.quick_scan import quick_scan_drive, restore_hidden_files, delete_nomedia_files, QuickScanResult
from recovery.dcim_rebuilder import rebuild_dcim_structure, DCIMRebuildResult
from utils.drive_detection import detect_removable_drives, DriveInfo, get_dcim_path
import logging


logger = logging.getLogger(__name__)


class ScanWorker(QThread):
    """Worker thread for scanning operations."""
    progress = pyqtSignal(int, int, str)  # processed, total, status
    finished = pyqtSignal(object)  # result object
    error = pyqtSignal(str)
    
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
            if self.scan_type == "quick":
                result = quick_scan_drive(
                    self.drive_path,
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
        self.quick_scan_result: Optional[QuickScanResult] = None
        self.deep_scan_result: Optional[DeepScanResult] = None
        self.init_ui()
        self.refresh_drives()
    
    def init_ui(self):
        """Initialize the UI."""
        self.setWindowTitle("Memory Stick Recovery Utility")
        self.setMinimumSize(1000, 700)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QHBoxLayout(central_widget)
        
        # Left panel
        left_panel = self.create_left_panel()
        main_layout.addWidget(left_panel, 1)
        
        # Right panel (splitter for log and preview)
        right_splitter = QSplitter(Qt.Orientation.Vertical)
        
        # Recovery log
        log_group = QGroupBox("Recovery Log")
        log_layout = QVBoxLayout()
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setFont(QFont("Courier", 9))
        log_layout.addWidget(self.log_text)
        log_group.setLayout(log_layout)
        right_splitter.addWidget(log_group)
        
        # File preview/list
        preview_group = QGroupBox("Recovered Files")
        preview_layout = QVBoxLayout()
        self.file_list = QListWidget()
        self.file_list.itemDoubleClicked.connect(self.preview_file)
        preview_layout.addWidget(self.file_list)
        
        # Export button
        export_btn = QPushButton("Export Selected Files...")
        export_btn.clicked.connect(self.export_files)
        preview_layout.addWidget(export_btn)
        
        preview_group.setLayout(preview_layout)
        right_splitter.addWidget(preview_group)
        
        right_splitter.setSizes([400, 300])
        main_layout.addWidget(right_splitter, 2)
        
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
        
        # Scan mode
        mode_group = QGroupBox("Scan Mode")
        mode_layout = QVBoxLayout()
        
        self.mode_combo = QComboBox()
        self.mode_combo.addItems([
            "Quick Scan (Hidden + DCIM Repair)",
            "Deep Scan (Raw Sector JPEG Carving)",
            "Rebuild Folder Structure Only",
            "Read-Only Diagnostic Mode"
        ])
        mode_layout.addWidget(QLabel("Select Mode:"))
        mode_layout.addWidget(self.mode_combo)
        
        mode_group.setLayout(mode_layout)
        layout.addWidget(mode_group)
        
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
        
        # Action buttons
        action_group = QGroupBox("Actions")
        action_layout = QVBoxLayout()
        
        self.scan_btn = QPushButton("Start Scan")
        self.scan_btn.clicked.connect(self.start_scan)
        action_layout.addWidget(self.scan_btn)
        
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.cancel_scan)
        self.cancel_btn.setEnabled(False)
        action_layout.addWidget(self.cancel_btn)
        
        action_group.setLayout(action_layout)
        layout.addWidget(action_group)
        
        # Diagnostic status
        status_group = QGroupBox("Diagnostic Status")
        status_layout = QVBoxLayout()
        
        self.status_labels = {}
        status_items = [
            "DCIM Folder",
            "Active Folder (100MSDCF)",
            "Hidden Files Detected",
            "Filesystem Integrity",
            ".nomedia Files"
        ]
        
        for item in status_items:
            label = QLabel(f"{item}: -")
            label.setStyleSheet("font-weight: bold;")
            self.status_labels[item] = label
            status_layout.addWidget(label)
        
        status_group.setLayout(status_layout)
        layout.addWidget(status_group)
        
        layout.addStretch()
        
        return panel
    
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
                # Update diagnostic status
                self.update_diagnostic_status()
    
    def update_diagnostic_status(self):
        """Update diagnostic status panel."""
        if not self.current_drive:
            for label in self.status_labels.values():
                label.setText(label.text().split(':')[0] + ": -")
            return
        
        # Quick check of drive status
        dcim_path = get_dcim_path(self.current_drive.path)
        
        self.status_labels["DCIM Folder"].setText(
            f"DCIM Folder: {'FOUND' if dcim_path else 'MISSING'}"
        )
        
        if dcim_path:
            # Check for active folder
            active_found = False
            for folder in dcim_path.iterdir():
                if folder.is_dir() and folder.name.startswith('100') and 'MSDCF' in folder.name:
                    active_found = True
                    break
            
            self.status_labels["Active Folder (100MSDCF)"].setText(
                f"Active Folder (100MSDCF): {'FOUND' if active_found else 'MISSING'}"
            )
        else:
            self.status_labels["Active Folder (100MSDCF)"].setText(
                "Active Folder (100MSDCF): -"
            )
    
    def start_scan(self):
        """Start the selected scan operation."""
        if not self.current_drive:
            QMessageBox.warning(self, "No Drive Selected", "Please select a drive first.")
            return
        
        mode_index = self.mode_combo.currentIndex()
        restore_to_card = self.restore_to_card_check.isChecked()
        
        # Warn if writing to card
        if restore_to_card:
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
        self.scan_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        
        # Clear previous results
        self.file_list.clear()
        self.log_message(f"\n=== Starting Scan: {self.mode_combo.currentText()} ===")
        self.log_message(f"Drive: {self.current_drive.path}")
        
        # Create worker thread
        if mode_index == 0:  # Quick Scan
            self.scan_worker = ScanWorker("quick", self.current_drive.path)
        elif mode_index == 1:  # Deep Scan
            output_dir = QFileDialog.getExistingDirectory(
                self, "Select Output Directory for Recovered Files", "recovered"
            )
            if not output_dir:
                self.scan_btn.setEnabled(True)
                self.cancel_btn.setEnabled(False)
                self.progress_bar.setVisible(False)
                return
            self.scan_worker = ScanWorker("deep", self.current_drive.path, output_dir=output_dir)
        elif mode_index == 2:  # Rebuild
            if restore_to_card:
                self.scan_worker = ScanWorker("rebuild", self.current_drive.path, 
                                            restore_to_card=True)
            else:
                output_dir = QFileDialog.getExistingDirectory(
                    self, "Select Output Directory", "recovered"
                )
                if not output_dir:
                    self.scan_btn.setEnabled(True)
                    self.cancel_btn.setEnabled(False)
                    self.progress_bar.setVisible(False)
                    return
                self.scan_worker = ScanWorker("rebuild", self.current_drive.path, 
                                            output_dir=output_dir)
        else:  # Diagnostic
            self.scan_worker = ScanWorker("quick", self.current_drive.path)
        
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
            self.scan_btn.setEnabled(True)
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
        self.scan_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        
        if isinstance(result, QuickScanResult):
            self.quick_scan_result = result
            self.handle_quick_scan_result(result)
        elif isinstance(result, DeepScanResult):
            self.deep_scan_result = result
            self.handle_deep_scan_result(result)
        elif isinstance(result, DCIMRebuildResult):
            self.handle_rebuild_result(result)
        
        self.statusBar().showMessage("Scan complete")
        self.log_message("\n=== Scan Complete ===")
    
    def handle_quick_scan_result(self, result: QuickScanResult):
        """Handle quick scan results."""
        status = result.get_status_summary()
        
        for key, value in status.items():
            if key in self.status_labels:
                self.status_labels[key].setText(f"{key}: {value}")
        
        self.log_message(f"\nQuick Scan Results:")
        self.log_message(f"  Hidden files: {len(result.hidden_files)}")
        self.log_message(f"  .nomedia files: {len(result.nomedia_files)}")
        self.log_message(f"  Recoverable images: {len(result.recoverable_images)}")
        
        if result.errors:
            self.log_message(f"  Errors: {len(result.errors)}")
            for error in result.errors:
                self.log_message(f"    - {error}")
        
        # Add files to list
        for file_info in result.recoverable_images:
            item = QListWidgetItem(file_info['name'])
            item.setData(Qt.ItemDataRole.UserRole, file_info['path'])
            self.file_list.addItem(item)
        
        # Offer to restore hidden files
        if result.hidden_files:
            reply = QMessageBox.question(
                self,
                "Restore Hidden Files?",
                f"Found {len(result.hidden_files)} hidden files.\n\n"
                "Would you like to restore them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.restore_hidden_files(result)
        
        # Offer to delete .nomedia files
        if result.nomedia_files:
            reply = QMessageBox.question(
                self,
                "Delete .nomedia Files?",
                f"Found {len(result.nomedia_files)} .nomedia file(s).\n\n"
                "These files prevent media from being visible.\n"
                "Delete them?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                results = delete_nomedia_files(result, confirm=True)
                for r in results:
                    if r['deleted']:
                        self.log_message(f"Deleted: {r['file']}")
    
    def handle_deep_scan_result(self, result: DeepScanResult):
        """Handle deep scan results."""
        self.log_message(f"\nDeep Scan Results:")
        self.log_message(f"  JPEG signatures found: {len(result.signatures_found)}")
        self.log_message(f"  Files recovered: {len(result.recovered_files)}")
        
        if result.errors:
            self.log_message(f"  Errors: {len(result.errors)}")
            for error in result.errors:
                self.log_message(f"    - {error}")
        
        # Add recovered files to list
        for file_info in result.recovered_files:
            item = QListWidgetItem(Path(file_info['saved_path']).name)
            item.setData(Qt.ItemDataRole.UserRole, file_info['saved_path'])
            self.file_list.addItem(item)
    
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
        
        # Update diagnostic status
        self.update_diagnostic_status()
    
    def restore_hidden_files(self, scan_result: QuickScanResult):
        """Restore hidden files from quick scan."""
        restore_to_card = self.restore_to_card_check.isChecked()
        
        if not restore_to_card:
            output_dir = QFileDialog.getExistingDirectory(
                self, "Select Output Directory", "recovered"
            )
            if not output_dir:
                return
        else:
            output_dir = None
        
        results = restore_hidden_files(
            scan_result,
            restore_to_card=restore_to_card,
            output_dir=output_dir
        )
        
        for r in results:
            if r['restored']:
                self.log_message(f"Restored: {r['file']}")
            if r['copied']:
                self.log_message(f"Copied: {r['file']} -> {r.get('output_path', '')}")
            if r['error']:
                self.log_message(f"Error: {r['file']} - {r['error']}")
    
    def preview_file(self, item: QListWidgetItem):
        """Preview a selected file."""
        file_path = item.data(Qt.ItemDataRole.UserRole)
        if file_path and Path(file_path).exists():
            # Open with default application
            import subprocess
            import platform
            system = platform.system()
            if system == "Windows":
                os.startfile(file_path)
            elif system == "Darwin":
                subprocess.run(["open", file_path])
            else:
                subprocess.run(["xdg-open", file_path])
    
    def export_files(self):
        """Export selected files to a directory."""
        selected_items = self.file_list.selectedItems()
        if not selected_items:
            QMessageBox.information(self, "No Selection", "Please select files to export.")
            return
        
        output_dir = QFileDialog.getExistingDirectory(self, "Select Export Directory")
        if not output_dir:
            return
        
        output_path = Path(output_dir)
        exported = 0
        
        for item in selected_items:
            file_path = item.data(Qt.ItemDataRole.UserRole)
            if file_path and Path(file_path).exists():
                try:
                    import shutil
                    dest = output_path / Path(file_path).name
                    shutil.copy2(file_path, dest)
                    exported += 1
                except Exception as e:
                    self.log_message(f"Error exporting {file_path}: {e}")
        
        QMessageBox.information(self, "Export Complete", f"Exported {exported} file(s).")
        self.log_message(f"Exported {exported} file(s) to {output_dir}")
    
    def log_message(self, message: str):
        """Add a message to the log."""
        self.log_text.append(message)
        # Auto-scroll to bottom
        scrollbar = self.log_text.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

