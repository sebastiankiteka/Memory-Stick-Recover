"""
Logging configuration for Memory Stick Recovery Utility.
"""
import sys
import logging
from pathlib import Path


def setup_logging(log_dir: Path = None) -> logging.Logger:
    """
    Setup logging configuration.
    
    Args:
        log_dir: Directory for log files (default: logs/)
    
    Returns:
        Configured logger
    """
    if log_dir is None:
        log_dir = Path("logs")
    
    log_dir.mkdir(exist_ok=True)
    log_file = log_dir / "recovery.log"
    
    # Create logger
    logger = logging.getLogger("MemoryStickRecover")
    logger.setLevel(logging.INFO)
    
    # Remove existing handlers
    logger.handlers.clear()
    
    # File handler
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.INFO)
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(
        '%(levelname)s - %(message)s'
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    return logger

