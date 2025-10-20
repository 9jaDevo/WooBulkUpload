"""Product builder for creating variable products and variations.

Handles variation combination generation and WooCommerce payload formatting.
"""
import itertools
from typing import Any

from .utils import compute_hash, slugify


def generate_variation_combinations(
    attributes_with_terms: dict[str, list[str]]
) -> list[dict[str, str]]:
    """Generate all variation combinations (cartesian product).
    
    Args:
        attributes_with_terms: Dict mapping attribute slugs to lists of term names.
                              Example: {"color": ["red", "blue"], "size": ["S", "M"]}
        
    Returns:
        List of variation attribute combinations.
        Example: [
            {"color": "red", "size": "S"},
            {"color": "red", "size": "M"},
            {"color": "blue", "size": "S"},
            {"color": "blue", "size": "M"},
        ]
    """
    if not attributes_with_terms:
        return []
    
    # Get attributes and their terms in consistent order
    attrs = sorted(attributes_with_terms.keys())
    term_lists = [attributes_with_terms[attr] for attr in attrs]
    
    # Generate cartesian product
    combinations = []
    for combo in itertools.product(*term_lists):
        variation = {attrs[i]: combo[i] for i in range(len(attrs))}
        combinations.append(variation)
    
    return combinations


def build_product_payload(
    title: str,
    slug: str,
    categories: list[dict[str, Any]],
    attributes: list[dict[str, Any]],
    image_ids: list[int],
    description: str = "",
) -> dict[str, Any]:
    """Build WooCommerce variable product payload.
    
    Args:
        title: Product title.
        slug: Product slug.
        categories: List of category dicts (format: [{"id": 123}, ...]).
        attributes: List of attribute dicts in WooCommerce format.
        image_ids: List of media IDs.
        description: Product description.
        
    Returns:
        WooCommerce product creation payload.
    """
    return {
        "name": title,
        "slug": slug,
        "type": "variable",
        "description": description,
        "categories": categories,
        "attributes": attributes,
        "images": [{"id": img_id} for img_id in image_ids],
    }


def build_variation_payload(
    attributes_combo: dict[str, str],
    price: float,
    image_id: int | None = None,
) -> dict[str, Any]:
    """Build WooCommerce variation payload.
    
    Args:
        attributes_combo: Variation attributes (e.g., {"color": "red", "size": "M"}).
        price: Variation price.
        image_id: Variation image ID (optional).
        
    Returns:
        WooCommerce variation creation payload.
    """
    payload: dict[str, Any] = {
        "regular_price": str(price),
        "manage_stock": False,
        "attributes": [
            {"name": attr, "option": value}
            for attr, value in attributes_combo.items()
        ],
    }
    
    if image_id:
        payload["image"] = {"id": image_id}
    
    return payload


def format_attributes_for_woo(
    attributes: list[dict[str, Any]],
    attribute_id_map: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    """Format attributes for WooCommerce product creation.
    
    Args:
        attributes: List of attribute selections with slugs and terms.
        attribute_id_map: Optional mapping of attribute slugs to IDs.
        
    Returns:
        WooCommerce-formatted attributes array.
        
    Example input:
        [
            {"attribute_slug": "color", "attribute_name": "Color", "terms": ["red", "blue"]},
            {"attribute_slug": "size", "attribute_name": "Size", "terms": ["S", "M"]},
        ]
        
    Example output:
        [
            {"id": 1, "name": "Color", "visible": True, "variation": True, "options": ["red", "blue"]},
            {"id": 2, "name": "Size", "visible": True, "variation": True, "options": ["S", "M"]},
        ]
    """
    formatted = []
    
    for attr in attributes:
        slug = attr.get("attribute_slug", "")
        name = attr.get("attribute_name", slug)
        terms = attr.get("terms", [])
        
        attr_data: dict[str, Any] = {
            "name": name,
            "visible": True,
            "variation": True,
            "options": terms,
        }
        
        # Add ID if available
        if attribute_id_map and slug in attribute_id_map:
            attr_data["id"] = attribute_id_map[slug]
        
        formatted.append(attr_data)
    
    return formatted


def format_categories_for_woo(
    category_ids: list[int] | None = None,
    category_names: list[str] | None = None,
    category_id_map: dict[str, int] | None = None,
) -> list[dict[str, int]]:
    """Format categories for WooCommerce product creation.
    
    Args:
        category_ids: List of category IDs.
        category_names: List of category names (will look up IDs).
        category_id_map: Mapping of category names to IDs.
        
    Returns:
        WooCommerce-formatted categories array: [{"id": 123}, ...].
    """
    formatted = []
    
    # Add by ID
    if category_ids:
        formatted.extend([{"id": cat_id} for cat_id in category_ids])
    
    # Add by name (look up in map)
    if category_names and category_id_map:
        for name in category_names:
            if name in category_id_map:
                formatted.append({"id": category_id_map[name]})
    
    return formatted


def compute_product_key(title: str) -> str:
    """Compute product key (slug) from title.
    
    Args:
        title: Product title.
        
    Returns:
        Product key (slugified title).
    """
    return slugify(title)


def compute_source_hash(
    title: str,
    tokens: dict[str, Any],
    file_count: int,
) -> str:
    """Compute source hash for idempotency checking.
    
    Args:
        title: Product title.
        tokens: Parsed attribute tokens.
        file_count: Number of image files.
        
    Returns:
        MD5 hash string.
    """
    # Sort tokens for consistency
    sorted_tokens = sorted(tokens.items())
    tokens_str = "_".join(f"{k}:{v}" for k, v in sorted_tokens)
    
    return compute_hash(title, tokens_str, str(file_count))


def find_matching_variation(
    existing_variations: list[dict[str, Any]],
    target_attributes: dict[str, str],
) -> dict[str, Any] | None:
    """Find a variation that matches the target attributes.
    
    Args:
        existing_variations: List of existing variations from WooCommerce.
        target_attributes: Target variation attributes (e.g., {"color": "red", "size": "M"}).
        
    Returns:
        Matching variation or None.
    """
    for variation in existing_variations:
        var_attrs = variation.get("attributes", [])
        
        # Build dict of variation attributes
        var_attr_dict = {
            attr["name"].lower(): attr["option"].lower()
            for attr in var_attrs
        }
        
        # Compare with target (case-insensitive)
        target_lower = {k.lower(): str(v).lower() for k, v in target_attributes.items()}
        
        if var_attr_dict == target_lower:
            return variation
    
    return None
