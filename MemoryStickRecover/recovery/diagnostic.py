"""
Diagnostic Engine
Checks DCIM structure, hidden files, .nomedia, and filesystem health.
"""
from pathlib import Path
from typing import Dict, Optional
from recovery.drive_detect import get_dcim_path
import logging


logger = logging.getLogger(__name__)


class DiagnosticResult:
    """Result of a diagnostic scan."""
    def __init__(self):
        self.dcim_found = False
        self.dcim_path: Optional[Path] = None
        self.active_folder_found = False
        self.active_folder_path: Optional[Path] = None
        self.active_folder_name: str = ""
        self.hidden_files_count = 0
        self.nomedia_files: list[Path] = []
        self.filesystem_type: str = "Unknown"
        self.filesystem_healthy = True
        self.errors: list[str] = []
    
    def to_dict(self) -> Dict:
        """Convert result to dictionary for display."""
        return {
            'DCIM Folder': 'FOUND' if self.dcim_found else 'MISSING',
            'Active Folder': self.active_folder_name if self.active_folder_found else 'MISSING',
            'Hidden Files': f'{self.hidden_files_count} detected',
            '.nomedia Files': f'{len(self.nomedia_files)} found',
            'Filesystem Type': self.filesystem_type,
            'Filesystem Status': 'HEALTHY' if self.filesystem_healthy else 'CORRUPT'
        }


def run_diagnostic(drive_path: str) -> DiagnosticResult:
    """
    Run diagnostic scan on a drive.
    
    Args:
        drive_path: Path to the drive to diagnose
    
    Returns:
        DiagnosticResult object
    """
    result = DiagnosticResult()
    drive_path_obj = Path(drive_path)
    
    logger.info(f"Running diagnostic on drive: {drive_path}")
    
    # Check DCIM folder
    dcim_path = get_dcim_path(drive_path)
    if dcim_path:
        result.dcim_found = True
        result.dcim_path = dcim_path
        
        # Check for active folder (100MSDCF, 101MSDCF, etc.)
        for folder in dcim_path.iterdir():
            if folder.is_dir() and folder.name.startswith('1') and 'MSDCF' in folder.name:
                result.active_folder_found = True
                result.active_folder_path = folder
                result.active_folder_name = folder.name
                break
    
    # Check for hidden files and .nomedia
    try:
        for file_path in drive_path_obj.rglob('*'):
            if file_path.is_file():
                # Check for .nomedia
                if file_path.name.lower() == '.nomedia':
                    result.nomedia_files.append(file_path)
                
                # Check if hidden (simple check - name starts with dot on Unix)
                if file_path.name.startswith('.'):
                    result.hidden_files_count += 1
                
                # Windows hidden file check would require pywin32
                # For now, we'll do a basic check
    except (OSError, PermissionError) as e:
        result.errors.append(f"Error scanning files: {e}")
        result.filesystem_healthy = False
    
    # Get filesystem type from drive detection
    from recovery.drive_detect import detect_removable_drives
    drives = detect_removable_drives()
    for drive in drives:
        if drive.path == drive_path:
            result.filesystem_type = drive.filesystem
            break
    
    return result

