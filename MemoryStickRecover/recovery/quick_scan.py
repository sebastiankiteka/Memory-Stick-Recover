"""
Quick Scan Engine
Scans for JPG/JPEG files in filesystem, detects hidden/system attributes.
"""
import os
from pathlib import Path
from typing import List, Dict, Optional, Callable
import logging


logger = logging.getLogger(__name__)


class QuickScanResult:
    """Result of a quick scan operation."""
    def __init__(self):
        self.found_files: List[Dict] = []
        self.hidden_files: List[Dict] = []
        self.errors: List[str] = []


def is_hidden_file(file_path: Path) -> bool:
    """Check if a file is hidden."""
    try:
        if os.name == 'nt':  # Windows
            try:
                import win32api
                import win32con
                attrs = win32api.GetFileAttributes(str(file_path))
                return bool(attrs & win32con.FILE_ATTRIBUTE_HIDDEN)
            except ImportError:
                # pywin32 not installed, use fallback
                pass
        else:  # Unix-like
            return file_path.name.startswith('.')
    except:
        pass
    # Fallback: check if name starts with dot
    return file_path.name.startswith('.')


def has_system_attribute(file_path: Path) -> bool:
    """Check if file has system attribute (Windows)."""
    try:
        if os.name == 'nt':
            try:
                import win32api
                import win32con
                attrs = win32api.GetFileAttributes(str(file_path))
                return bool(attrs & win32con.FILE_ATTRIBUTE_SYSTEM)
            except ImportError:
                pass
    except:
        pass
    return False


def quick_scan_drive(drive_path: str,
                    output_dir: Optional[str] = None,
                    progress_callback: Optional[Callable[[int, int, str], None]] = None) -> QuickScanResult:
    """
    Perform quick scan on a drive to find JPG/JPEG files.
    
    Args:
        drive_path: Path to the drive to scan
        output_dir: Optional directory to copy files to
        progress_callback: Optional callback(processed, total, status_message)
    
    Returns:
        QuickScanResult object
    """
    result = QuickScanResult()
    drive_path_obj = Path(drive_path)
    
    logger.info(f"Starting quick scan on drive: {drive_path}")
    
    # Find all JPG/JPEG files
    image_extensions = {'.jpg', '.jpeg'}
    all_files = []
    
    try:
        for file_path in drive_path_obj.rglob('*'):
            if file_path.is_file() and file_path.suffix.lower() in image_extensions:
                all_files.append(file_path)
    except (OSError, PermissionError) as e:
        result.errors.append(f"Error accessing drive: {e}")
        return result
    
    total_files = len(all_files)
    
    for idx, file_path in enumerate(all_files):
        if progress_callback:
            status = f"Scanning {file_path.name}..."
            progress_callback(idx + 1, total_files, status)
        
        try:
            file_info = {
                'path': file_path,
                'name': file_path.name,
                'size': file_path.stat().st_size,
                'is_hidden': is_hidden_file(file_path),
                'is_system': has_system_attribute(file_path)
            }
            
            result.found_files.append(file_info)
            
            if file_info['is_hidden'] or file_info['is_system']:
                result.hidden_files.append(file_info)
            
            # Copy to output if specified
            if output_dir:
                output_path_obj = Path(output_dir)
                output_path_obj.mkdir(parents=True, exist_ok=True)
                
                dest_path = output_path_obj / file_path.name
                # Handle name conflicts
                counter = 1
                while dest_path.exists():
                    stem = file_path.stem
                    suffix = file_path.suffix
                    dest_path = output_path_obj / f"{stem}_{counter}{suffix}"
                    counter += 1
                
                import shutil
                shutil.copy2(file_path, dest_path)
                file_info['copied_to'] = str(dest_path)
                logger.info(f"Copied {file_path} to {dest_path}")
        
        except (OSError, PermissionError) as e:
            error_msg = f"Error processing {file_path}: {e}"
            result.errors.append(error_msg)
            logger.warning(error_msg)
            continue
    
    logger.info(f"Quick scan complete. Found {len(result.found_files)} JPEG files, "
                f"{len(result.hidden_files)} hidden.")
    
    return result
