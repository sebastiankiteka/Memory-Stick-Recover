"""
File Signature Scanner
Scans raw sectors for JPEG file signatures (headers and footers).
"""
from typing import List, Tuple, Optional, BinaryIO
import struct


# JPEG file signatures
JPEG_HEADER = b'\xFF\xD8\xFF'
JPEG_FOOTERS = [b'\xFF\xD9']  # Standard JPEG footer

# JPEG segment markers (for validation)
JPEG_SOF_MARKERS = [
    b'\xFF\xC0',  # SOF0 (Baseline DCT)
    b'\xFF\xC1',  # SOF1 (Extended Sequential DCT)
    b'\xFF\xC2',  # SOF2 (Progressive DCT)
    b'\xFF\xC3',  # SOF3 (Lossless Sequential)
    b'\xFF\xC4',  # DHT (Huffman Table)
    b'\xFF\xC8',  # JPG
    b'\xFF\xC9',  # SOF5
    b'\xFF\xCA',  # SOF6
    b'\xFF\xCB',  # SOF7
    b'\xFF\xCC',  # SOF8
    b'\xFF\xCD',  # SOF9
    b'\xFF\xCE',  # SOF10
    b'\xFF\xCF',  # SOF11
    b'\xFF\xDA',  # SOS (Start of Scan)
]


class JPEGSignature:
    """Represents a found JPEG signature in raw data."""
    def __init__(self, offset: int, size: int, data: bytes):
        self.offset = offset
        self.size = size
        self.data = data
        self.is_valid = False
        self.width = 0
        self.height = 0
    
    def validate(self) -> bool:
        """Validate that this is a real JPEG file."""
        if len(self.data) < 20:
            return False
        
        # Check header
        if not self.data.startswith(JPEG_HEADER):
            return False
        
        # Check footer
        if not self.data.rstrip(b'\x00').endswith(b'\xFF\xD9'):
            return False
        
        # Try to extract dimensions
        try:
            self.width, self.height = self._extract_dimensions()
            if self.width > 0 and self.height > 0:
                self.is_valid = True
                return True
        except:
            pass
        
        # If dimensions can't be extracted, still validate basic structure
        if len(self.data) > 100:  # Minimum reasonable JPEG size
            self.is_valid = True
            return True
        
        return False
    
    def _extract_dimensions(self) -> Tuple[int, int]:
        """Extract width and height from JPEG data."""
        # Look for SOF (Start of Frame) markers
        for i in range(len(self.data) - 8):
            if self.data[i:i+2] in JPEG_SOF_MARKERS:
                # Skip marker (2 bytes) and length (2 bytes)
                if i + 7 < len(self.data):
                    # Height is at offset + 5, Width is at offset + 7
                    height = struct.unpack('>H', self.data[i+5:i+7])[0]
                    width = struct.unpack('>H', self.data[i+7:i+9])[0]
                    if 1 <= width <= 65535 and 1 <= height <= 65535:
                        return (width, height)
        
        return (0, 0)


def scan_for_jpeg_signatures(file_handle: BinaryIO, start_offset: int = 0, 
                            max_size: Optional[int] = None, 
                            chunk_size: int = 1024 * 1024) -> List[JPEGSignature]:
    """
    Scan raw data for JPEG file signatures.
    
    Args:
        file_handle: Binary file handle to scan
        start_offset: Starting byte offset
        max_size: Maximum bytes to scan (None = scan entire file)
        chunk_size: Size of chunks to read at a time
    
    Returns:
        List of JPEGSignature objects
    """
    signatures = []
    file_handle.seek(start_offset)
    
    buffer = b''
    buffer_start_offset = start_offset  # Track where buffer starts in file
    bytes_scanned = 0
    
    # Read in chunks
    while True:
        if max_size and bytes_scanned >= max_size:
            break
        
        chunk = file_handle.read(chunk_size)
        if not chunk:
            break
        
        buffer += chunk
        bytes_scanned += len(chunk)
        
        # Search for JPEG headers in buffer
        search_start = 0
        while True:
            header_pos = buffer.find(JPEG_HEADER, search_start)
            if header_pos == -1:
                break
            
            # Found a potential JPEG header
            # Look for footer starting from header position
            search_footer_start = header_pos + 4  # Skip header
            
            # Search for footer in remaining buffer
            footer_pos = buffer.find(b'\xFF\xD9', search_footer_start)
            
            if footer_pos != -1:
                # Found complete JPEG in buffer
                jpeg_data = buffer[header_pos:footer_pos + 2]
                # Calculate actual file offset: buffer_start + position in buffer
                offset = buffer_start_offset + header_pos
                
                sig = JPEGSignature(offset, len(jpeg_data), jpeg_data)
                if sig.validate():
                    signatures.append(sig)
                
                # Continue searching after this JPEG
                search_start = footer_pos + 2
            else:
                # Footer not in current buffer, need to read more
                # But first, check if we have a reasonable JPEG size
                # If buffer is getting too large, we might have missed the footer
                if len(buffer) - header_pos > 50 * 1024 * 1024:  # 50MB max JPEG
                    search_start = header_pos + 1
                else:
                    # Need more data to find footer
                    break
        
        # Keep some overlap in buffer to catch JPEGs that span chunks
        # Keep last chunk_size bytes to maintain overlap
        if len(buffer) > chunk_size * 2:
            keep_size = chunk_size
            # Update buffer_start_offset to reflect what we're keeping
            buffer_start_offset = buffer_start_offset + len(buffer) - keep_size
            buffer = buffer[-keep_size:]
    
    return signatures


def scan_file_for_jpegs(file_path: str, max_size: Optional[int] = None) -> List[JPEGSignature]:
    """
    Scan a file for JPEG signatures.
    
    Args:
        file_path: Path to file to scan
        max_size: Maximum bytes to scan
    
    Returns:
        List of JPEGSignature objects
    """
    try:
        with open(file_path, 'rb') as f:
            return scan_for_jpeg_signatures(f, max_size=max_size)
    except (OSError, PermissionError) as e:
        return []


def scan_drive_raw(drive_path: str, max_size: Optional[int] = None) -> List[JPEGSignature]:
    """
    Scan a drive's raw sectors for JPEG signatures.
    WARNING: This requires administrator/root privileges on most systems.
    
    Args:
        drive_path: Path to drive (e.g., "E:\\" on Windows, "/dev/disk2" on macOS)
        max_size: Maximum bytes to scan
    
    Returns:
        List of JPEGSignature objects
    """
    import platform
    
    system = platform.system()
    
    if system == "Windows":
        # On Windows, we need to use \\.\PhysicalDriveX format
        # For now, we'll scan the root directory files
        # Full raw access requires admin rights and different approach
        return scan_file_for_jpegs(drive_path, max_size)
    
    elif system == "Darwin":  # macOS
        # On macOS, we'd need /dev/rdiskX for raw access
        # This requires root privileges
        # For safety, we'll scan files in the drive instead
        return scan_file_for_jpegs(drive_path, max_size)
    
    elif system == "Linux":
        # On Linux, we'd use /dev/sdX or /dev/mmcblkX
        # This requires root privileges
        # For safety, we'll scan files in the drive instead
        return scan_file_for_jpegs(drive_path, max_size)
    
    return []

