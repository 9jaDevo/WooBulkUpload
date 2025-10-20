"""Pydantic validators for request payloads and configuration."""
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class RoundingMode(str, Enum):
    """Price rounding modes."""
    
    NONE = "none"
    NEAREST_50 = "nearest_50"
    NEAREST_100 = "nearest_100"


class DuplicateMode(str, Enum):
    """Duplicate product handling modes."""
    
    SKIP = "skip"
    UPDATE = "update"


class JobStatus(str, Enum):
    """Job processing status."""
    
    QUEUED = "queued"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


class ConnectionConfig(BaseModel):
    """WooCommerce API connection configuration."""
    
    base_url: str = Field(..., min_length=1, description="WooCommerce store base URL")
    consumer_key: str = Field(..., min_length=1, description="WooCommerce consumer key")
    consumer_secret: str = Field(..., min_length=1, description="WooCommerce consumer secret")
    
    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, v: str) -> str:
        """Ensure base URL doesn't end with slash."""
        return v.rstrip("/")


class ParserConfig(BaseModel):
    """Filename parser configuration."""
    
    block_delimiter: str = Field(default="__", min_length=1, description="Delimiter between blocks")
    kv_delimiter: str = Field(default="-", min_length=1, description="Delimiter for key-value pairs")


class AttributeSelection(BaseModel):
    """Attribute and terms selection."""
    
    attribute_id: int = Field(..., gt=0, description="WooCommerce attribute ID")
    attribute_slug: str = Field(..., min_length=1, description="Attribute slug")
    attribute_name: str = Field(..., min_length=1, description="Attribute name")
    terms: list[str] = Field(..., min_length=1, description="Selected term names")
    create_missing: bool = Field(default=False, description="Create missing terms if they don't exist")


class CategorySelection(BaseModel):
    """Category selection."""
    
    category_ids: list[int] = Field(default_factory=list, description="WooCommerce category IDs")
    category_names: list[str] = Field(default_factory=list, description="Category names")
    create_missing: bool = Field(default=False, description="Create missing categories")


class PricingRules(BaseModel):
    """Pricing rules configuration."""
    
    base_price: float = Field(..., gt=0, description="Base product price")
    rounding_mode: RoundingMode = Field(default=RoundingMode.NONE, description="Price rounding mode")
    adders: dict[str, dict[str, float]] = Field(
        default_factory=dict,
        description="Attribute-term price modifiers: {attr: {term: number}}. >=1 is flat add, <1 is multiplier"
    )
    
    @field_validator("adders")
    @classmethod
    def validate_adders(cls, v: dict[str, dict[str, float]]) -> dict[str, dict[str, float]]:
        """Validate adders structure."""
        for attr, terms in v.items():
            if not isinstance(terms, dict):
                raise ValueError(f"Adders for attribute '{attr}' must be a dictionary")
            for term, value in terms.items():
                if not isinstance(value, (int, float)):
                    raise ValueError(f"Adder value for {attr}.{term} must be a number")
        return v


class PricingOverride(BaseModel):
    """Per-variation price override."""
    
    product_key: str = Field(..., min_length=1, description="Product key (slug)")
    variation_attributes: dict[str, str] = Field(..., description="Variation attribute values")
    price: float | None = Field(default=None, gt=0, description="Override price (None = use rules)")


class BatchConfig(BaseModel):
    """Batch import configuration."""
    
    folder_path: str = Field(..., min_length=1, description="Source folder path")
    parser_config: ParserConfig = Field(default_factory=ParserConfig)
    attributes: list[AttributeSelection] = Field(..., min_length=1, description="Selected attributes")
    categories: CategorySelection = Field(default_factory=CategorySelection)
    pricing_rules: PricingRules
    overrides: list[PricingOverride] = Field(default_factory=list, description="Per-variation overrides")
    duplicate_mode: DuplicateMode = Field(default=DuplicateMode.SKIP, description="Duplicate handling")


class JobPayload(BaseModel):
    """Job creation payload."""
    
    batch_id: str = Field(..., min_length=1, description="Parent batch ID")
    product_key: str = Field(..., min_length=1, description="Product key (slug)")
    source_hash: str = Field(..., min_length=1, description="Source hash for idempotency")
    files: list[str] = Field(..., min_length=1, description="Image file paths")
    parsed_title: str = Field(..., min_length=1, description="Parsed product title")
    parsed_tokens: dict[str, Any] = Field(default_factory=dict, description="Parsed attribute tokens")
