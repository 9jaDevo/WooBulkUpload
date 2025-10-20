"""Filename parser for extracting product titles and attribute tokens.

Example filename: ProductName__color-red__size-large.jpg
    - Title: ProductName
    - Tokens: {color: red, size: large}
"""
from pathlib import Path
from typing import Any

from .config import BLOCK_DELIMITER, KV_DELIMITER, logger


def parse_filename(
    filename: str,
    block_delim: str = BLOCK_DELIMITER,
    kv_delim: str = KV_DELIMITER,
) -> tuple[str, dict[str, Any]]:
    """Parse filename into product title and attribute tokens.
    
    Args:
        filename: Image filename (with or without extension).
        block_delim: Delimiter separating blocks (default: "__").
        kv_delim: Delimiter separating keys and values (default: "-").
        
    Returns:
        Tuple of (title, tokens_dict).
        
    Example:
        >>> parse_filename("Shirt__color-red__size-large.jpg")
        ("Shirt", {"color": "red", "size": "large"})
    """
    # Remove file extension
    name = Path(filename).stem
    
    # Split by block delimiter
    blocks = name.split(block_delim)
    
    if not blocks:
        logger.warning(f"No blocks found in filename: {filename}")
        return name, {}
    
    # First block is the product title
    title = blocks[0].strip()
    
    if not title:
        logger.warning(f"Empty title in filename: {filename}")
        title = name
    
    # Parse remaining blocks as key-value tokens
    tokens: dict[str, Any] = {}
    
    for block in blocks[1:]:
        block = block.strip()
        if not block:
            continue
        
        # Split by kv delimiter
        if kv_delim in block:
            parts = block.split(kv_delim, 1)  # Split on first occurrence only
            if len(parts) == 2:
                key, value = parts
                key = key.strip().lower()
                value = value.strip()
                
                if key and value:
                    tokens[key] = value
                else:
                    logger.warning(f"Empty key or value in block '{block}' of {filename}")
            else:
                logger.warning(f"Malformed key-value block '{block}' in {filename}")
        else:
            # Block without kv delimiter - treat as boolean flag
            key = block.strip().lower()
            if key:
                tokens[key] = True
    
    return title, tokens
