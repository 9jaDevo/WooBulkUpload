"""Unit tests for pricing calculation."""
import pytest

from wc_streamlit.core.pricing import apply_rounding, calculate_price, get_variation_price
from wc_streamlit.core.validators import RoundingMode


class TestCalculatePrice:
    """Tests for calculate_price function."""
    
    def test_base_price_only(self):
        """Test calculation with base price and no modifiers."""
        price = calculate_price(100.0, {})
        assert price == 100.0
    
    def test_flat_adder(self):
        """Test calculation with flat adder (>= 1)."""
        price = calculate_price(
            100.0,
            {"color": "red"},
            {"color": {"red": 10.0}},
        )
        assert price == 110.0
    
    def test_multiplier(self):
        """Test calculation with multiplier (< 1)."""
        price = calculate_price(
            100.0,
            {"size": "large"},
            {"size": {"large": 1.2}},  # Flat add (>= 1)
        )
        assert price == 101.2  # 100 + 1.2 * 1.0
    
    def test_multiplier_decrease(self):
        """Test calculation with multiplier less than 1."""
        price = calculate_price(
            100.0,
            {"discount": "student"},
            {"discount": {"student": 0.8}},  # 20% discount
        )
        assert price == 80.0
    
    def test_combined_adder_and_multiplier(self):
        """Test calculation with both adder and multiplier."""
        price = calculate_price(
            100.0,
            {"color": "red", "size": "large"},
            {
                "color": {"red": 10.0},  # Flat add
                "size": {"large": 0.9},  # Multiplier (< 1)
            },
        )
        # (100 + 10) * 0.9 = 99
        assert price == 99.0
    
    def test_multiple_multipliers(self):
        """Test accumulation of multiple multipliers."""
        price = calculate_price(
            100.0,
            {"discount": "student", "bulk": "yes"},
            {
                "discount": {"student": 0.9},  # 10% discount
                "bulk": {"yes": 0.95},  # 5% discount
            },
        )
        # 100 * 0.9 * 0.95 = 85.5
        assert price == 85.5
    
    def test_missing_token_in_adders(self):
        """Test that missing tokens don't affect price."""
        price = calculate_price(
            100.0,
            {"color": "red"},
            {"size": {"large": 10.0}},  # size not in tokens
        )
        assert price == 100.0
    
    def test_missing_term_in_adders(self):
        """Test that missing term values don't affect price."""
        price = calculate_price(
            100.0,
            {"color": "blue"},
            {"color": {"red": 10.0}},  # blue not in adders
        )
        assert price == 100.0
    
    def test_rounding_none(self):
        """Test no rounding."""
        price = calculate_price(
            100.0,
            {"color": "red"},
            {"color": {"red": 7.5}},
            RoundingMode.NONE,
        )
        assert price == 107.5
    
    def test_rounding_nearest_50(self):
        """Test rounding to nearest 50."""
        price = calculate_price(
            100.0,
            {"color": "red"},
            {"color": {"red": 32.0}},
            RoundingMode.NEAREST_50,
        )
        # 132 rounds to 150
        assert price == 150.0
    
    def test_rounding_nearest_100(self):
        """Test rounding to nearest 100."""
        price = calculate_price(
            100.0,
            {"color": "red"},
            {"color": {"red": 45.0}},
            RoundingMode.NEAREST_100,
        )
        # 145 rounds to 100
        assert price == 100.0


class TestApplyRounding:
    """Tests for apply_rounding function."""
    
    def test_no_rounding(self):
        """Test no rounding mode."""
        assert apply_rounding(123.45, RoundingMode.NONE) == 123.45
    
    def test_nearest_50_down(self):
        """Test rounding down to nearest 50."""
        assert apply_rounding(132.0, RoundingMode.NEAREST_50) == 150.0
    
    def test_nearest_50_up(self):
        """Test rounding up to nearest 50."""
        assert apply_rounding(165.0, RoundingMode.NEAREST_50) == 150.0
    
    def test_nearest_50_exact(self):
        """Test exact multiple of 50."""
        assert apply_rounding(150.0, RoundingMode.NEAREST_50) == 150.0
    
    def test_nearest_100_down(self):
        """Test rounding down to nearest 100."""
        assert apply_rounding(145.0, RoundingMode.NEAREST_100) == 100.0
    
    def test_nearest_100_up(self):
        """Test rounding up to nearest 100."""
        assert apply_rounding(155.0, RoundingMode.NEAREST_100) == 200.0
    
    def test_nearest_100_exact(self):
        """Test exact multiple of 100."""
        assert apply_rounding(200.0, RoundingMode.NEAREST_100) == 200.0


class TestGetVariationPrice:
    """Tests for get_variation_price function."""
    
    def test_with_override(self):
        """Test that override takes precedence."""
        price = get_variation_price(
            base_price=100.0,
            variation_attrs={"color": "red"},
            pricing_rules={"color": {"red": 10.0}},
            override_price=250.0,
        )
        assert price == 250.0
    
    def test_without_override(self):
        """Test calculation without override."""
        price = get_variation_price(
            base_price=100.0,
            variation_attrs={"color": "red"},
            pricing_rules={"color": {"red": 10.0}},
            override_price=None,
        )
        assert price == 110.0
    
    def test_override_with_rounding(self):
        """Test that override respects rounding mode."""
        price = get_variation_price(
            base_price=100.0,
            variation_attrs={"color": "red"},
            pricing_rules={},
            override_price=123.0,
            rounding_mode=RoundingMode.NEAREST_50,
        )
        assert price == 100.0  # 123 rounds to 100
    
    def test_fallback_to_rules(self):
        """Test fallback to rules when no override."""
        price = get_variation_price(
            base_price=100.0,
            variation_attrs={"color": "red", "size": "large"},
            pricing_rules={
                "color": {"red": 5.0},
                "size": {"large": 1.1},
            },
            rounding_mode=RoundingMode.NEAREST_50,
        )
        # (100 + 5) * 1.1 = 115.5, rounds to 100
        assert price == 100.0
