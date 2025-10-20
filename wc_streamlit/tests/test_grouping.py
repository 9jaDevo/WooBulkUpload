"""Unit tests for file grouping."""
import pytest

from wc_streamlit.core.grouping import extract_unique_tokens, group_files_by_prefix


class TestGroupFilesByPrefix:
    """Tests for group_files_by_prefix function."""
    
    def test_basic_grouping(self):
        """Test basic grouping by product title."""
        files = [
            "Shirt__color-red.jpg",
            "Shirt__color-blue.jpg",
            "Pants__size-32.jpg",
        ]
        
        groups = group_files_by_prefix(files)
        
        assert "shirt" in groups
        assert "pants" in groups
        assert len(groups["shirt"]) == 2
        assert len(groups["pants"]) == 1
    
    def test_single_file_per_group(self):
        """Test grouping with one file per product."""
        files = [
            "Product1__color-red.jpg",
            "Product2__color-blue.jpg",
            "Product3__size-M.jpg",
        ]
        
        groups = group_files_by_prefix(files)
        
        assert len(groups) == 3
        assert all(len(files) == 1 for files in groups.values())
    
    def test_multiple_files_same_product(self):
        """Test grouping multiple files for same product."""
        files = [
            "Shoes__color-black__size-42.jpg",
            "Shoes__color-brown__size-42.jpg",
            "Shoes__color-black__size-43.jpg",
            "Shoes__color-brown__size-43.jpg",
        ]
        
        groups = group_files_by_prefix(files)
        
        assert len(groups) == 1
        assert "shoes" in groups
        assert len(groups["shoes"]) == 4
    
    def test_case_insensitive_grouping(self):
        """Test that grouping is case-insensitive via slugification."""
        files = [
            "Product__color-red.jpg",
            "PRODUCT__color-blue.jpg",
            "product__size-M.jpg",
        ]
        
        groups = group_files_by_prefix(files)
        
        # All should be grouped under "product"
        assert len(groups) == 1
        assert "product" in groups
        assert len(groups["product"]) == 3
    
    def test_spaces_in_title(self):
        """Test grouping with spaces in product title."""
        files = [
            "My Product__color-red.jpg",
            "My Product__color-blue.jpg",
        ]
        
        groups = group_files_by_prefix(files)
        
        # Spaces should be converted to dashes in slug
        assert "my-product" in groups
        assert len(groups["my-product"]) == 2
    
    def test_special_characters(self):
        """Test grouping with special characters."""
        files = [
            "Product & Co__color-red.jpg",
            "Product & Co__size-M.jpg",
        ]
        
        groups = group_files_by_prefix(files)
        
        # Special chars should be handled by slugify
        assert len(groups) == 1
    
    def test_empty_file_list(self):
        """Test grouping with empty file list."""
        groups = group_files_by_prefix([])
        assert groups == {}
    
    def test_custom_delimiters(self):
        """Test grouping with custom delimiters."""
        files = [
            "Product||color=red.jpg",
            "Product||color=blue.jpg",
        ]
        
        groups = group_files_by_prefix(files, block_delim="||", kv_delim="=")
        
        assert "product" in groups
        assert len(groups["product"]) == 2
    
    def test_preserves_original_paths(self):
        """Test that original file paths are preserved."""
        files = [
            "/path/to/Product__color-red.jpg",
            "/path/to/Product__color-blue.jpg",
        ]
        
        groups = group_files_by_prefix(files)
        
        assert groups["product"] == files


class TestExtractUniqueTokens:
    """Tests for extract_unique_tokens function."""
    
    def test_basic_extraction(self):
        """Test basic extraction of unique token values."""
        files = [
            "Product__color-red__size-M.jpg",
            "Product__color-blue__size-L.jpg",
        ]
        
        tokens = extract_unique_tokens(files)
        
        assert tokens == {
            "color": {"red", "blue"},
            "size": {"M", "L"},
        }
    
    def test_duplicate_values(self):
        """Test that duplicate values are deduplicated."""
        files = [
            "Product__color-red__size-M.jpg",
            "Product__color-red__size-L.jpg",
            "Product__color-blue__size-M.jpg",
        ]
        
        tokens = extract_unique_tokens(files)
        
        assert tokens["color"] == {"red", "blue"}
        assert tokens["size"] == {"M", "L"}
    
    def test_single_token_type(self):
        """Test extraction with only one token type."""
        files = [
            "Product__color-red.jpg",
            "Product__color-blue.jpg",
            "Product__color-green.jpg",
        ]
        
        tokens = extract_unique_tokens(files)
        
        assert tokens == {"color": {"red", "blue", "green"}}
    
    def test_no_tokens(self):
        """Test extraction from files without tokens."""
        files = [
            "Product1.jpg",
            "Product2.jpg",
        ]
        
        tokens = extract_unique_tokens(files)
        
        assert tokens == {}
    
    def test_boolean_flags(self):
        """Test extraction of boolean flags."""
        files = [
            "Product__featured__color-red.jpg",
            "Product__sale__color-blue.jpg",
        ]
        
        tokens = extract_unique_tokens(files)
        
        assert tokens["featured"] == {True}
        assert tokens["sale"] == {True}
        assert tokens["color"] == {"red", "blue"}
    
    def test_mixed_value_types(self):
        """Test extraction with mixed value types."""
        files = [
            "Product__color-red__quantity-5.jpg",
            "Product__color-blue__quantity-10.jpg",
        ]
        
        tokens = extract_unique_tokens(files)
        
        # All values are strings from parser
        assert tokens["color"] == {"red", "blue"}
        assert tokens["quantity"] == {"5", "10"}
    
    def test_empty_file_list(self):
        """Test extraction from empty file list."""
        tokens = extract_unique_tokens([])
        assert tokens == {}
    
    def test_partial_tokens(self):
        """Test extraction when not all files have all tokens."""
        files = [
            "Product__color-red__size-M.jpg",
            "Product__color-blue.jpg",  # No size
            "Product__size-L.jpg",  # No color
        ]
        
        tokens = extract_unique_tokens(files)
        
        assert tokens["color"] == {"red", "blue"}
        assert tokens["size"] == {"M", "L"}
