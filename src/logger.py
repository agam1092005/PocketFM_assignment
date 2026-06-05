"""Logging configuration for Agentic AIContributor."""

import logging
import sys
from pathlib import Path
from datetime import datetime


_session_log_file = None

def get_session_log_file(log_dir: str) -> Path:
    global _session_log_file
    if _session_log_file is None:
        _session_log_file = Path(log_dir) / f"agentic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    return _session_log_file


def setup_logger(name: str, log_dir: str = "./logs", log_level: str = "INFO") -> logging.Logger:
    """
    Setup and return a configured logger.
    
    Args:
        name: Logger name (typically __name__)
        log_dir: Directory to store log files
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Configured logger instance
    """
    # Create log directory if it doesn't exist
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))
    
    # Remove existing handlers to avoid duplicates
    logger.handlers = []
    
    # Create formatter
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # File handler
    log_file = get_session_log_file(log_dir)
    file_handler = logging.FileHandler(log_file)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    return logger


# Global logger for general use
logger = setup_logger(__name__)
