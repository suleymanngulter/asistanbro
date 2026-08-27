"""Logger setup for AsistanBro."""

import logging
import sys
from typing import Optional
from app.config import config


def setup_logger(name: Optional[str] = None) -> logging.Logger:
    """
    Setup and configure logger.
    
    Args:
        name: Logger name (defaults to 'asistanbro')
        
    Returns:
        Configured logger instance
    """
    logger_name = name or "asistanbro"
    logger = logging.getLogger(logger_name)
    
    # Don't add handlers if they already exist
    if logger.handlers:
        return logger
    
    # Get logging config
    log_config = config.get_logging_config()
    level = log_config.get("level", "INFO")
    format_str = log_config.get("format", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    
    # Set level
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    
    # Create console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(getattr(logging, level.upper(), logging.INFO))
    
    # Create formatter
    formatter = logging.Formatter(format_str)
    handler.setFormatter(formatter)
    
    # Add handler to logger
    logger.addHandler(handler)
    
    return logger


# Global logger instance
logger = setup_logger()
