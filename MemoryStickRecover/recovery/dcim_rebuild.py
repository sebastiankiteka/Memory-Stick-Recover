"""
DCIM Rebuilder
Rebuilds DCIM folder structure for Sony Memory Stick format.
"""
import shutil
from pathlib import Path
from typing import List, Dict, Optional, Callable
import logging


logger = logging.getLogger(__name__)


class DCIMRebuildResult:
    """Result of DCIM rebuild operation."""
    def __init__(self):
        self.dcim_created = False
        self.active_folder_created = False
        self.files_moved: List[Dict] = []
        self.errors: List[str] = []


def find_image_files(directory: Path) -> List[Path]:
    """Find all image files in a directory recursively."""
    image_extensions = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tif', '.tiff'}
    image_files = []
    
    try:
        for file_path in directory.rglob('*'):
            if file_path.is_file() and file_path.suffix.lower() in image_extensions:
                image_files.append(file_path)
    except (OSError, PermissionError) as e:
        logger.warning(f"Error scanning directory {directory}: {e}")
    
    return image_files


def get_next_folder_number(dcim_path: Path) -> int:
    """Get the next available folder number (100MSDCF, 101MSDCF, etc.)."""
    if not dcim_path.exists():
        return 100
    
    max_num = 99
    for folder in dcim_path.iterdir():
        if folder.is_dir() and folder.name.startswith('1'):
            try:
                # Extract number from folder name (e.g., "100MSDCF" -> 100)
                num_str = folder.name[:3]
                if num_str.isdigit():
                    num = int(num_str)
                    max_num = max(max_num, num)
            except:
                pass
    
    return max_num + 1


def rebuild_dcim_structure(drive_path: str,
                          image_files: Optional[List[Path]] = None,
                          folder_number: Optional[int] = None,
                          restore_to_card: bool = False,
                          output_dir: Optional[str] = None,
                          progress_callback: Optional[Callable[[int, int, str], None]] = None) -> DCIMRebuildResult:
    """
    Rebuild DCIM folder structure on a drive.
    
    Args:
        drive_path: Path to the drive
        image_files: List of image files to move (None = find all)
        folder_number: Folder number to use (None = auto-detect next)
        restore_to_card: If True, create structure on card (WARNING: writes to card)
        output_dir: If provided, create structure here instead
        progress_callback: Optional progress callback
    
    Returns:
        DCIMRebuildResult object
    """
    result = DCIMRebuildResult()
    drive_path_obj = Path(drive_path)
    
    # Determine base path
    if output_dir:
        base_path = Path(output_dir)
    elif restore_to_card:
        base_path = drive_path_obj
    else:
        result.errors.append("Must specify either restore_to_card=True or output_dir")
        return result
    
    base_path.mkdir(parents=True, exist_ok=True)
    
    # Create DCIM folder
    dcim_path = base_path / "DCIM"
    if not dcim_path.exists():
        try:
            dcim_path.mkdir(parents=True, exist_ok=True)
            result.dcim_created = True
            logger.info(f"Created DCIM folder: {dcim_path}")
        except (OSError, PermissionError) as e:
            result.errors.append(f"Failed to create DCIM folder: {e}")
            return result
    else:
        result.dcim_created = True
    
    # Determine folder number
    if folder_number is None:
        folder_number = get_next_folder_number(dcim_path)
    
    # Create active folder (e.g., 100MSDCF)
    active_folder_name = f"{folder_number:03d}MSDCF"
    active_folder_path = dcim_path / active_folder_name
    
    if not active_folder_path.exists():
        try:
            active_folder_path.mkdir(parents=True, exist_ok=True)
            result.active_folder_created = True
            logger.info(f"Created active folder: {active_folder_path}")
        except (OSError, PermissionError) as e:
            result.errors.append(f"Failed to create active folder: {e}")
            return result
    else:
        result.active_folder_created = True
    
    # Find image files if not provided
    if image_files is None:
        if restore_to_card:
            # Don't scan the DCIM folder we just created
            image_files = []
            for item in drive_path_obj.iterdir():
                if item.is_file() and item.suffix.lower() in ['.jpg', '.jpeg', '.png', '.gif']:
                    image_files.append(item)
                elif item.is_dir() and item.name != "DCIM":
                    image_files.extend(find_image_files(item))
        else:
            image_files = find_image_files(drive_path_obj)
    
    # Move/copy image files
    total_files = len(image_files)
    
    for idx, image_file in enumerate(image_files):
        if progress_callback:
            status = f"Processing {image_file.name}..."
            progress_callback(idx + 1, total_files, status)
        
        try:
            # Generate filename (IMG_0001.JPG format)
            file_counter = len(result.files_moved) + 1
            new_filename = f"IMG_{file_counter:04d}{image_file.suffix.upper()}"
            dest_path = active_folder_path / new_filename
            
            # Handle name conflicts
            counter = 1
            while dest_path.exists():
                new_filename = f"IMG_{file_counter:04d}_{counter}{image_file.suffix.upper()}"
                dest_path = active_folder_path / new_filename
                counter += 1
            
            # Copy or move file
            if restore_to_card and image_file.parent != active_folder_path:
                # Move if restoring to card and file is not already in target
                shutil.move(str(image_file), str(dest_path))
                action = "moved"
            else:
                # Copy if output_dir or file is already in target location
                shutil.copy2(str(image_file), str(dest_path))
                action = "copied"
            
            result.files_moved.append({
                'source': str(image_file),
                'dest': str(dest_path),
                'action': action
            })
            
            logger.info(f"{action.capitalize()} {image_file} to {dest_path}")
        
        except (OSError, PermissionError, shutil.Error) as e:
            error_msg = f"Error processing {image_file}: {e}"
            result.errors.append(error_msg)
            logger.error(error_msg)
            continue
    
    logger.info(f"DCIM rebuild complete. Processed {len(result.files_moved)} files.")
    
    return result

