"""Configuration module for WooCommerce bulk uploader.

Loads environment variables and defines application constants.
"""
import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# WooCommerce API credentials
WOO_BASE_URL: str = os.getenv("WOO_BASE_URL", "")
WOO_CK: str = os.getenv("WOO_CK", "")
WOO_CS: str = os.getenv("WOO_CS", "")

# WordPress Application Password (for media uploads)
WP_USERNAME: str = os.getenv("WP_USERNAME", "admin")
WP_APP_PASSWORD: str = os.getenv("WP_APP_PASSWORD", "")

# Parsing delimiters
BLOCK_DELIMITER: str = "__"
KV_DELIMITER: str = "-"

# API settings
MAX_RETRIES: int = 3
BACKOFF_FACTOR: float = 2.0
BACKOFF_JITTER: float = 0.5
TIMEOUT_SECONDS: int = 30
MAX_CONCURRENT_UPLOADS: int = 3

# Job processing
MAX_JOB_ATTEMPTS: int = 3

# Database
DB_PATH: Path = Path(__file__).parent.parent / "wc_products.db"

# Logging configuration
LOG_PATH: Path = Path(__file__).parent.parent / "wc_streamlit.log"
LOG_FORMAT: str = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_LEVEL: int = logging.INFO


def setup_logging() -> logging.Logger:
    """Configure logging to file and console.
    
    Returns:
        Configured logger instance.
    """
    logger = logging.getLogger("wc_streamlit")
    logger.setLevel(LOG_LEVEL)
    
    # Avoid adding handlers multiple times
    if logger.handlers:
        return logger
    
    # File handler with rotation
    file_handler = RotatingFileHandler(
        LOG_PATH, maxBytes=10 * 1024 * 1024, backupCount=5
    )
    file_handler.setLevel(LOG_LEVEL)
    file_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(LOG_LEVEL)
    console_handler.setFormatter(logging.Formatter(LOG_FORMAT))
    
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    
    return logger


# Initialize logger
logger = setup_logging()
