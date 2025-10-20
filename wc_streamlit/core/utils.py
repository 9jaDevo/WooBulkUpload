"""Utility functions for WooCommerce bulk uploader.

Provides helpers for slugification, hashing, and retry logic.
"""
import functools
import hashlib
import random
import time
from typing import Any, Callable, TypeVar

from slugify import slugify as _slugify

from .config import BACKOFF_FACTOR, BACKOFF_JITTER, MAX_RETRIES, logger

T = TypeVar("T")


def slugify(text: str) -> str:
    """Convert text to URL-friendly slug.
    
    Args:
        text: Text to slugify.
        
    Returns:
        Slugified text.
    """
    return _slugify(text, lowercase=True, separator="-")


def compute_hash(*values: Any) -> str:
    """Compute MD5 hash of concatenated values.
    
    Args:
        *values: Values to hash (will be converted to strings).
        
    Returns:
        Hexadecimal MD5 hash string.
    """
    concatenated = "".join(str(v) for v in values)
    return hashlib.md5(concatenated.encode("utf-8")).hexdigest()


def retry_with_backoff(
    max_attempts: int = MAX_RETRIES,
    backoff_factor: float = BACKOFF_FACTOR,
    jitter: float = BACKOFF_JITTER,
    retry_on: tuple[type[Exception], ...] = (Exception,),
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator to retry function with exponential backoff.
    
    Args:
        max_attempts: Maximum number of retry attempts.
        backoff_factor: Exponential backoff multiplier.
        jitter: Random jitter factor (0-1) to prevent thundering herd.
        retry_on: Tuple of exception types to retry on.
        
    Returns:
        Decorated function with retry logic.
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            last_exception: Exception | None = None
            
            for attempt in range(1, max_attempts + 1):
                try:
                    return func(*args, **kwargs)
                except retry_on as e:
                    last_exception = e
                    
                    if attempt == max_attempts:
                        logger.error(
                            f"{func.__name__} failed after {max_attempts} attempts: {e}"
                        )
                        raise
                    
                    # Calculate backoff with jitter
                    backoff_time = (backoff_factor ** attempt) * (
                        1 + random.uniform(-jitter, jitter)
                    )
                    
                    logger.warning(
                        f"{func.__name__} failed (attempt {attempt}/{max_attempts}): {e}. "
                        f"Retrying in {backoff_time:.2f}s..."
                    )
                    time.sleep(backoff_time)
            
            # Should never reach here, but satisfy type checker
            if last_exception:
                raise last_exception
            raise RuntimeError("Unexpected retry logic error")
        
        return wrapper
    return decorator
