"""
Logging configuration for Marvel Champions Research Platform.

Provides structured logging with loguru for better development experience.
"""
import sys
from loguru import logger
from pathlib import Path
from typing import Optional


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[Path] = None,
    enable_rotation: bool = True,
    rotation_size: str = "10 MB",
    retention: str = "1 month"
):
    """
    Configure logging for the application.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional file path for log output
        enable_rotation: Enable log rotation
        rotation_size: Size threshold for log rotation
        retention: How long to keep old logs
    """
    # Remove default handler
    logger.remove()

    # Add console handler with color and formatting
    logger.add(
        sys.stderr,
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        level=log_level,
        colorize=True,
    )

    # Add file handler if specified
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)

        rotation_params = {}
        if enable_rotation:
            rotation_params = {
                "rotation": rotation_size,
                "retention": retention,
                "compression": "zip"
            }

        logger.add(
            log_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
            level=log_level,
            **rotation_params
        )

    logger.info(f"Logging configured at {log_level} level")
    if log_file:
        logger.info(f"Log file: {log_file}")


def get_logger(name: str):
    """
    Get a logger instance for a specific module.

    Args:
        name: Module name for the logger

    Returns:
        Logger instance
    """
    return logger.bind(name=name)