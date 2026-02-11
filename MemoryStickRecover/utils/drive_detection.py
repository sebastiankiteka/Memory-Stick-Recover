"""
Drive Detection Utility
Detects removable drives and provides read-only access information.
"""
import os
import platform
import psutil
from pathlib import Path
from typing import List, Dict, Optional
import stat


class DriveInfo:
    """Information about a detected drive."""
    def __init__(self, path: str, label: str = "", filesystem: str = "", 
                 total_size: int = 0, free_size: int = 0, is_removable: bool = False):
        self.path = path
        self.label = label
        self.filesystem = filesystem
        self.total_size = total_size
        self.free_size = free_size
        self.is_removable = is_removable
    
    def __repr__(self):
        return f"DriveInfo(path={self.path}, label={self.label}, fs={self.filesystem})"


def detect_removable_drives() -> List[DriveInfo]:
    """
    Detect all removable drives on the system.
    Returns a list of DriveInfo objects.
    """
    drives = []
    system = platform.system()
    
    if system == "Windows":
        # Windows: Check all drive letters
        for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            drive_path = f"{letter}:\\"
            if os.path.exists(drive_path):
                try:
                    partition = psutil.disk_usage(drive_path)
                    # Check if it's removable (heuristic: small size or USB)
                    is_removable = partition.total < 100 * 1024 * 1024 * 1024  # < 100GB
                    
                    # Try to get filesystem type
                    fs_type = _get_windows_filesystem(drive_path)
                    
                    # Get volume label
                    label = _get_windows_volume_label(drive_path)
                    
                    drives.append(DriveInfo(
                        path=drive_path,
                        label=label or f"Drive {letter}",
                        filesystem=fs_type,
                        total_size=partition.total,
                        free_size=partition.free,
                        is_removable=is_removable
                    ))
                except (OSError, PermissionError):
                    continue
    
    elif system == "Darwin":  # macOS
        # macOS: Check /Volumes
        volumes_path = Path("/Volumes")
        if volumes_path.exists():
            for volume in volumes_path.iterdir():
                if volume.is_dir() and not volume.name.startswith('.'):
                    try:
                        partition = psutil.disk_usage(str(volume))
                        drives.append(DriveInfo(
                            path=str(volume),
                            label=volume.name,
                            filesystem=_get_macos_filesystem(str(volume)),
                            total_size=partition.total,
                            free_size=partition.free,
                            is_removable=True  # Assume removable if in /Volumes
                        ))
                    except (OSError, PermissionError):
                        continue
    
    elif system == "Linux":
        # Linux: Check /media and /mnt
        for mount_point in ["/media", "/mnt"]:
            mount_path = Path(mount_point)
            if mount_path.exists():
                for volume in mount_path.iterdir():
                    if volume.is_dir() and not volume.name.startswith('.'):
                        try:
                            partition = psutil.disk_usage(str(volume))
                            drives.append(DriveInfo(
                                path=str(volume),
                                label=volume.name,
                                filesystem=_get_linux_filesystem(str(volume)),
                                total_size=partition.total,
                                free_size=partition.free,
                                is_removable=True
                            ))
                        except (OSError, PermissionError):
                            continue
    
    return drives


def _get_windows_filesystem(drive_path: str) -> str:
    """Get filesystem type on Windows."""
    try:
        try:
            import win32api
            import win32file
            fs_flags, max_component_length, fs_name = win32file.GetVolumeInformation(drive_path)
            return fs_name
        except ImportError:
            # pywin32 not installed, use fallback
            pass
    except:
        pass
    
    # Fallback: try to infer from size
    try:
        partition = psutil.disk_usage(drive_path)
        if partition.total < 4 * 1024 * 1024 * 1024:  # < 4GB
            return "FAT16/FAT32"
        return "FAT32/exFAT"
    except:
        return "Unknown"


def _get_windows_volume_label(drive_path: str) -> str:
    """Get volume label on Windows."""
    try:
        try:
            import win32api
            return win32api.GetVolumeInformation(drive_path)[0]
        except ImportError:
            # pywin32 not installed
            pass
    except:
        pass
    return ""


def _get_macos_filesystem(path: str) -> str:
    """Get filesystem type on macOS."""
    try:
        import subprocess
        result = subprocess.run(
            ["diskutil", "info", path],
            capture_output=True,
            text=True,
            timeout=5
        )
        for line in result.stdout.split('\n'):
            if 'File System Personality:' in line:
                return line.split(':')[-1].strip()
    except:
        pass
    return "Unknown"


def _get_linux_filesystem(path: str) -> str:
    """Get filesystem type on Linux."""
    try:
        import subprocess
        result = subprocess.run(
            ["df", "-T", path],
            capture_output=True,
            text=True,
            timeout=5
        )
        lines = result.stdout.strip().split('\n')
        if len(lines) > 1:
            parts = lines[1].split()
            if len(parts) > 1:
                return parts[1]
    except:
        pass
    return "Unknown"


def is_read_only(path: str) -> bool:
    """Check if a path is read-only."""
    try:
        test_file = os.path.join(path, ".test_write")
        with open(test_file, 'w') as f:
            f.write("test")
        os.remove(test_file)
        return False
    except (OSError, PermissionError):
        return True


def get_dcim_path(drive_path: str) -> Optional[Path]:
    """Get the DCIM folder path if it exists."""
    dcim_path = Path(drive_path) / "DCIM"
    if dcim_path.exists() and dcim_path.is_dir():
        return dcim_path
    return None

