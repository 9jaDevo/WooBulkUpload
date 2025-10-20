"""Grouping utilities for organizing files into product sets."""
from pathlib import Path
from typing import Any

from .parser import parse_filename
from .utils import slugify


def group_files_by_prefix(
    file_paths: list[str],
    block_delim: str = "__",
    kv_delim: str = "-",
) -> dict[str, list[str]]:
    """Group image files into product sets based on parsed title.
    
    Files with the same product title (first block) are grouped together.
    
    Args:
        file_paths: List of file paths to group.
        block_delim: Block delimiter for parsing.
        kv_delim: Key-value delimiter for parsing.
        
    Returns:
        Dictionary mapping product_key (slug) to list of file paths.
        
    Example:
        >>> files = [
        ...     "Shirt__color-red.jpg",
        ...     "Shirt__color-blue.jpg",
        ...     "Pants__size-small.jpg"
        ... ]
        >>> group_files_by_prefix(files)
        {
            "shirt": ["Shirt__color-red.jpg", "Shirt__color-blue.jpg"],
            "pants": ["Pants__size-small.jpg"]
        }
    """
    groups: dict[str, list[str]] = {}
    
    for file_path in file_paths:
        filename = Path(file_path).name
        title, _ = parse_filename(filename, block_delim, kv_delim)
        
        # Use slug as product key for consistency
        product_key = slugify(title)
        
        if product_key not in groups:
            groups[product_key] = []
        
        groups[product_key].append(file_path)
    
    return groups


def extract_unique_tokens(
    file_paths: list[str],
    block_delim: str = "__",
    kv_delim: str = "-",
) -> dict[str, set[Any]]:
    """Extract unique token values from a group of files.
    
    Args:
        file_paths: List of file paths to analyze.
        block_delim: Block delimiter for parsing.
        kv_delim: Key-value delimiter for parsing.
        
    Returns:
        Dictionary mapping token keys to sets of unique values.
        
    Example:
        >>> files = ["Shirt__color-red__size-L.jpg", "Shirt__color-blue__size-M.jpg"]
        >>> extract_unique_tokens(files)
        {"color": {"red", "blue"}, "size": {"L", "M"}}
    """
    token_values: dict[str, set[Any]] = {}
    
    for file_path in file_paths:
        filename = Path(file_path).name
        _, tokens = parse_filename(filename, block_delim, kv_delim)
        
        for key, value in tokens.items():
            if key not in token_values:
                token_values[key] = set()
            token_values[key].add(value)
    
    return token_values
