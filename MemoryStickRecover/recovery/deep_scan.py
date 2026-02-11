"""
Deep Scan Engine
Performs raw sector scanning for JPEG file recovery using file carving.
"""
from pathlib import Path
from typing import List, Dict, Optional, Callable
from utils.file_signatures import scan_file_for_jpegs, JPEGSignature
import logging


logger = logging.getLogger(__name__)


class DeepScanResult:
    """Result of a deep scan operation."""
    def __init__(self):
        self.signatures_found: List[JPEGSignature] = []
        self.recovered_files: List[Dict] = []
        self.bytes_scanned = 0
        self.errors: List[str] = []
    
    def add_recovered_file(self, signature: JPEGSignature, saved_path: str, method: str = "carved"):
        """Add a recovered file to the results."""
        self.recovered_files.append({
            'signature': signature,
            'saved_path': saved_path,
            'size': signature.size,
            'offset': signature.offset,
            'width': signature.width,
            'height': signature.height,
            'method': method
        })


def deep_scan_drive(drive_path: str, 
                   output_dir: str,
                   progress_callback: Optional[Callable[[int, int, str], None]] = None,
                   max_size: Optional[int] = None) -> DeepScanResult:
    """
    Perform deep scan on a drive to recover JPEG files from raw sectors.
    
    Args:
        drive_path: Path to the drive to scan
        output_dir: Directory to save recovered files
        progress_callback: Optional callback(processed, total, status_message)
        max_size: Maximum bytes to scan (None = scan entire drive)
    
    Returns:
        DeepScanResult object
    """
    result = DeepScanResult()
    drive_path_obj = Path(drive_path)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Starting deep scan on drive: {drive_path}")
    
    # Strategy: Scan all files on the drive for JPEG signatures
    files_scanned = 0
    total_files = 0
    
    # Count files first for progress
    if progress_callback:
        try:
            for _ in drive_path_obj.rglob('*'):
                if _.is_file():
                    total_files += 1
        except (OSError, PermissionError):
            pass
    
    # Scan all files
    try:
        for file_path in drive_path_obj.rglob('*'):
            if file_path.is_file():
                files_scanned += 1
                
                if progress_callback:
                    status = f"Scanning {file_path.name}..."
                    progress_callback(files_scanned, total_files, status)
                
                try:
                    # Scan this file for JPEG signatures
                    signatures = scan_file_for_jpegs(str(file_path), max_size=None)
                    
                    for sig in signatures:
                        if sig.validate():
                            result.signatures_found.append(sig)
                            
                            # Save recovered JPEG
                            filename = f"recovered_{sig.offset:08x}_{len(result.recovered_files):04d}.jpg"
                            save_path = output_path / filename
                            
                            try:
                                with open(save_path, 'wb') as f:
                                    f.write(sig.data)
                                
                                result.add_recovered_file(sig, str(save_path), method="carved")
                                logger.info(f"Recovered JPEG: {save_path} (offset: {sig.offset}, size: {sig.size})")
                            except (OSError, PermissionError) as e:
                                error_msg = f"Failed to save {save_path}: {e}"
                                result.errors.append(error_msg)
                                logger.error(error_msg)
                
                except (OSError, PermissionError) as e:
                    error_msg = f"Error scanning {file_path}: {e}"
                    result.errors.append(error_msg)
                    logger.warning(error_msg)
                    continue
    
    except (OSError, PermissionError) as e:
        error_msg = f"Error accessing drive {drive_path}: {e}"
        result.errors.append(error_msg)
        logger.error(error_msg)
    
    logger.info(f"Deep scan complete. Found {len(result.recovered_files)} recoverable JPEG files.")
    
    return result
