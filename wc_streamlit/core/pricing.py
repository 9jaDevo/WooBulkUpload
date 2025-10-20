"""Pricing calculation with adders, multipliers, and rounding."""
from typing import Any

from .validators import RoundingMode


def calculate_price(
    base_price: float,
    tokens: dict[str, Any],
    adders_map: dict[str, dict[str, float]] | None = None,
    rounding_mode: RoundingMode = RoundingMode.NONE,
) -> float:
    """Calculate final price from base price, tokens, and pricing rules.
    
    Args:
        base_price: Base product price.
        tokens: Attribute tokens extracted from filename.
        adders_map: Price modifiers in format {attr: {term: number}}.
                   Values >=1 are flat additions, <1 are multipliers.
        rounding_mode: How to round the final price.
        
    Returns:
        Calculated final price.
        
    Example:
        >>> calculate_price(
        ...     100.0,
        ...     {"color": "red", "size": "large"},
        ...     {"color": {"red": 10.0}, "size": {"large": 1.2}},
        ...     RoundingMode.NEAREST_50
        ... )
        142.0  # (100 + 10) * 1.2 = 132, rounded to nearest 50
    """
    if adders_map is None:
        adders_map = {}
    
    price = base_price
    multiplier = 1.0
    
    # Apply adders and multipliers based on tokens
    for attr, value in tokens.items():
        if attr not in adders_map:
            continue
        
        # Convert value to string for lookup
        value_str = str(value).lower()
        
        if value_str in adders_map[attr]:
            modifier = adders_map[attr][value_str]
            
            if modifier >= 1.0:
                # Flat addition
                price += modifier
            else:
                # Multiplier (accumulate)
                multiplier *= modifier
    
    # Apply accumulated multiplier
    price *= multiplier
    
    # Round according to mode
    price = apply_rounding(price, rounding_mode)
    
    return price


def apply_rounding(price: float, mode: RoundingMode) -> float:
    """Apply rounding to price.
    
    Args:
        price: Price to round.
        mode: Rounding mode.
        
    Returns:
        Rounded price.
    """
    if mode == RoundingMode.NONE:
        return price
    elif mode == RoundingMode.NEAREST_50:
        return round(price / 50) * 50
    elif mode == RoundingMode.NEAREST_100:
        return round(price / 100) * 100
    else:
        return price


def get_variation_price(
    base_price: float,
    variation_attrs: dict[str, str],
    pricing_rules: dict[str, dict[str, float]] | None = None,
    override_price: float | None = None,
    rounding_mode: RoundingMode = RoundingMode.NONE,
) -> float:
    """Get final price for a variation, considering overrides.
    
    Args:
        base_price: Base product price.
        variation_attrs: Variation attribute values.
        pricing_rules: Pricing rules (adders/multipliers).
        override_price: Optional override price (takes precedence).
        rounding_mode: Rounding mode.
        
    Returns:
        Final variation price.
    """
    if override_price is not None:
        # Override takes precedence
        return apply_rounding(override_price, rounding_mode)
    
    # Calculate from rules
    return calculate_price(
        base_price,
        variation_attrs,
        pricing_rules,
        rounding_mode,
    )
