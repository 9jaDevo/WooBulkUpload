"""Unit tests for filename parser."""
import pytest

from wc_streamlit.core.parser import parse_filename


class TestParseFilename:
    """Tests for parse_filename function."""
    
    def test_basic_parsing(self):
        """Test basic filename parsing with default delimiters."""
        title, tokens = parse_filename("ProductName__color-red__size-large.jpg")
        
        assert title == "ProductName"
        assert tokens == {"color": "red", "size": "large"}
    
    def test_single_token(self):
        """Test parsing with single token."""
        title, tokens = parse_filename("Shirt__color-blue.jpg")
        
        assert title == "Shirt"
        assert tokens == {"color": "blue"}
    
    def test_no_tokens(self):
        """Test parsing filename without tokens."""
        title, tokens = parse_filename("SimpleProduct.jpg")
        
        assert title == "SimpleProduct"
        assert tokens == {}
    
    def test_multiple_tokens(self):
        """Test parsing with multiple tokens."""
        title, tokens = parse_filename("Shoes__color-black__size-42__brand-nike.png")
        
        assert title == "Shoes"
        assert tokens == {"color": "black", "size": "42", "brand": "nike"}
    
    def test_custom_delimiters(self):
        """Test parsing with custom delimiters."""
        title, tokens = parse_filename(
            "Product||color=red||size=M.jpg",
            block_delim="||",
            kv_delim="=",
        )
        
        assert title == "Product"
        assert tokens == {"color": "red", "size": "M"}
    
    def test_spaces_in_title(self):
        """Test parsing title with spaces."""
        title, tokens = parse_filename("My Product Name__color-red.jpg")
        
        assert title == "My Product Name"
        assert tokens == {"color": "red"}
    
    def test_boolean_flag(self):
        """Test parsing block without kv delimiter as boolean."""
        title, tokens = parse_filename("Product__featured__color-red.jpg")
        
        assert title == "Product"
        assert tokens == {"featured": True, "color": "red"}
    
    def test_empty_blocks(self):
        """Test handling of empty blocks."""
        title, tokens = parse_filename("Product____color-red.jpg")
        
        assert title == "Product"
        assert tokens == {"color": "red"}
    
    def test_malformed_kv_pair(self):
        """Test handling malformed key-value pairs."""
        title, tokens = parse_filename("Product__color__size-M.jpg")
        
        assert title == "Product"
        # "color" without value should be treated as boolean
        assert tokens == {"color": True, "size": "M"}
    
    def test_case_sensitivity(self):
        """Test that keys are converted to lowercase."""
        title, tokens = parse_filename("Product__Color-Red__SIZE-Large.jpg")
        
        assert title == "Product"
        assert tokens == {"color": "Red", "size": "Large"}
    
    def test_numeric_values(self):
        """Test parsing numeric values."""
        title, tokens = parse_filename("Product__price-1999__quantity-5.jpg")
        
        assert title == "Product"
        assert tokens == {"price": "1999", "quantity": "5"}
    
    def test_special_characters(self):
        """Test handling special characters in values."""
        title, tokens = parse_filename("Product__desc-20%off__code-ABC123.jpg")
        
        assert title == "Product"
        assert tokens == {"desc": "20%off", "code": "ABC123"}
    
    def test_without_extension(self):
        """Test parsing filename without extension."""
        title, tokens = parse_filename("Product__color-red")
        
        assert title == "Product"
        assert tokens == {"color": "red"}
    
    def test_multiple_extensions(self):
        """Test parsing with multiple extensions."""
        title, tokens = parse_filename("Product__color-red.tar.gz")
        
        # Path.stem removes last extension only (.gz), leaving .tar which becomes part of filename
        # Parser then processes Product__color-red.tar
        assert title == "Product"
        assert "color" in tokens
    
    def test_kv_with_delimiter_in_value(self):
        """Test key-value where value contains the delimiter."""
        # Parser splits on first delimiter occurrence within each block
        title, tokens = parse_filename("Product__note-test-value.jpg", kv_delim="-")
        
        assert title == "Product"
        # Split on first "-" gives note="test-value" 
        assert tokens.get("note") == "test-value"
