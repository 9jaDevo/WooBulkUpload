"""WooCommerce API client for managing products, attributes, categories, and media.

Provides robust pagination, retry logic, and comprehensive error handling.
"""
import mimetypes
from pathlib import Path
from typing import Any

import requests
from requests.auth import HTTPBasicAuth

from .config import MAX_RETRIES, TIMEOUT_SECONDS, logger
from .utils import retry_with_backoff


class WooAPIError(Exception):
    """WooCommerce API error."""
    pass


class WooAPIClient:
    """WooCommerce REST API client with authentication and retry logic."""
    
    def __init__(
        self,
        base_url: str,
        consumer_key: str,
        consumer_secret: str,
        wp_username: str | None = None,
        wp_app_password: str | None = None,
    ):
        """Initialize WooCommerce API client.
        
        Args:
            base_url: WooCommerce store base URL.
            consumer_key: WooCommerce consumer key.
            consumer_secret: WooCommerce consumer secret.
            wp_username: WordPress username (for media uploads).
            wp_app_password: WordPress application password (for media uploads).
        """
        self.base_url = base_url.rstrip("/")
        # Ensure /wp-json is included for REST API access
        if not self.base_url.endswith("/wp-json"):
            self.base_url = f"{self.base_url}/wp-json"
        self.auth = HTTPBasicAuth(consumer_key, consumer_secret)
        self.session = requests.Session()
        self.session.auth = self.auth
        
        # WordPress credentials for media uploads
        self.wp_username = wp_username
        self.wp_app_password = wp_app_password
        
        logger.info(f"Initialized WooCommerce API client for {self.base_url}")
    
    @retry_with_backoff(
        max_attempts=MAX_RETRIES,
        retry_on=(requests.exceptions.RequestException, WooAPIError),
    )
    def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> dict[str, Any] | list[Any]:
        """Make authenticated request to WooCommerce API.
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE).
            endpoint: API endpoint (e.g., '/wc/v3/products').
            params: Query parameters.
            data: JSON request body.
            files: Files to upload.
            
        Returns:
            Response JSON data.
            
        Raises:
            WooAPIError: If request fails.
        """
        url = f"{self.base_url}{endpoint}"
        
        try:
            logger.debug(f"Making {method} request to: {url}")
            response = self.session.request(
                method=method,
                url=url,
                params=params,
                json=data,
                files=files,
                timeout=TIMEOUT_SECONDS,
            )
            
            # Check for rate limiting
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "60")
                logger.warning(f"Rate limited. Retry after {retry_after}s")
                raise WooAPIError(f"Rate limited: retry after {retry_after}s")
            
            # Check for server errors (will trigger retry)
            if 500 <= response.status_code < 600:
                logger.error(f"Server error {response.status_code}: {response.text}")
                raise WooAPIError(f"Server error: {response.status_code}")
            
            # Check for client errors (won't retry)
            if 400 <= response.status_code < 500:
                error_msg = f"Client error {response.status_code}: {response.text}"
                logger.error(error_msg)
                raise WooAPIError(error_msg)
            
            response.raise_for_status()
            
            return response.json()
        
        except requests.exceptions.Timeout:
            error_msg = f"Request timeout after {TIMEOUT_SECONDS}s for {method} {url}"
            logger.error(error_msg)
            raise WooAPIError(error_msg)
        except requests.exceptions.ConnectionError as e:
            error_msg = f"Connection error for {method} {url}: {e}"
            logger.error(error_msg)
            raise WooAPIError(error_msg)
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed for {method} {endpoint}: {e}")
            raise
    
    def _paginated_get(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        per_page: int = 100,
    ) -> list[Any]:
        """Fetch all pages from a paginated endpoint.
        
        Args:
            endpoint: API endpoint.
            params: Query parameters.
            per_page: Items per page.
            
        Returns:
            List of all items across all pages.
        """
        if params is None:
            params = {}
        
        params["per_page"] = per_page
        params["page"] = 1
        
        all_items: list[Any] = []
        
        while True:
            response = self.session.get(
                f"{self.base_url}{endpoint}",
                params=params,
                timeout=TIMEOUT_SECONDS,
            )
            
            response.raise_for_status()
            items = response.json()
            
            if not items:
                break
            
            all_items.extend(items)
            
            # Check if there are more pages
            total_pages = int(response.headers.get("X-WP-TotalPages", "1"))
            
            if params["page"] >= total_pages:
                break
            
            params["page"] += 1
            logger.debug(f"Fetching page {params['page']} of {total_pages} from {endpoint}")
        
        logger.info(f"Fetched {len(all_items)} items from {endpoint}")
        return all_items
    
    # Attributes and Terms
    
    def get_attributes(self) -> list[dict[str, Any]]:
        """Get all product attributes.
        
        Returns:
            List of attributes with id, name, slug.
        """
        return self._paginated_get("/wc/v3/products/attributes")
    
    def get_attribute_terms(self, attribute_id: int) -> list[dict[str, Any]]:
        """Get all terms for an attribute.
        
        Args:
            attribute_id: Attribute ID.
            
        Returns:
            List of terms with id, name, slug.
        """
        return self._paginated_get(f"/wc/v3/products/attributes/{attribute_id}/terms")
    
    def create_attribute_term(
        self,
        attribute_id: int,
        term_name: str,
    ) -> dict[str, Any]:
        """Create a new attribute term.
        
        Args:
            attribute_id: Attribute ID.
            term_name: Term name.
            
        Returns:
            Created term with id, name, slug.
        """
        payload = {"name": term_name}
        term = self._request(
            "POST",
            f"/wc/v3/products/attributes/{attribute_id}/terms",
            data=payload,
        )
        logger.info(f"Created term '{term_name}' for attribute {attribute_id}")
        return term
    
    def get_or_create_term(
        self,
        attribute_id: int,
        term_name: str,
        create_missing: bool = False,
    ) -> dict[str, Any]:
        """Get a term by name, optionally creating it if missing.
        
        Args:
            attribute_id: Attribute ID.
            term_name: Term name to find or create.
            create_missing: If True, create the term if it doesn't exist.
            
        Returns:
            Term data with id, name, slug.
            
        Raises:
            WooAPIError: If term not found and create_missing is False.
        """
        # Get all terms for this attribute
        terms = self.get_attribute_terms(attribute_id)
        
        # Search for matching term (case-insensitive)
        term_name_lower = term_name.lower()
        for term in terms:
            if term["name"].lower() == term_name_lower:
                return term
        
        # Not found
        if not create_missing:
            raise WooAPIError(f"Term '{term_name}' not found for attribute {attribute_id}")
        
        # Create new term
        return self.create_attribute_term(attribute_id, term_name)
    
    # Categories
    
    def get_categories(self) -> list[dict[str, Any]]:
        """Get all product categories.
        
        Returns:
            List of categories with id, name, slug.
        """
        return self._paginated_get("/wc/v3/products/categories")
    
    def create_category(
        self,
        name: str,
        parent_id: int | None = None,
    ) -> dict[str, Any]:
        """Create a new category.
        
        Args:
            name: Category name.
            parent_id: Parent category ID (optional).
            
        Returns:
            Created category with id, name, slug.
        """
        payload: dict[str, Any] = {"name": name}
        if parent_id is not None:
            payload["parent"] = parent_id
        
        category = self._request("POST", "/wc/v3/products/categories", data=payload)
        logger.info(f"Created category '{name}' (parent: {parent_id})")
        return category
    
    def get_or_create_category(
        self,
        name: str,
        parent_id: int | None = None,
        create_missing: bool = False,
    ) -> dict[str, Any]:
        """Get a category by name, optionally creating it if missing.
        
        Args:
            name: Category name to find or create.
            parent_id: Parent category ID (optional, used when creating).
            create_missing: If True, create the category if it doesn't exist.
            
        Returns:
            Category data with id, name, slug.
            
        Raises:
            WooAPIError: If category not found and create_missing is False.
        """
        # Get all categories
        categories = self.get_categories()
        
        # Search for matching category (case-insensitive)
        name_lower = name.lower()
        for category in categories:
            if category["name"].lower() == name_lower:
                return category
        
        # Not found
        if not create_missing:
            raise WooAPIError(f"Category '{name}' not found")
        
        # Create new category
        return self.create_category(name, parent_id)
    
    # Media Upload
    
    def upload_media(
        self,
        file_path: str,
        title: str | None = None,
        alt_text: str | None = None,
    ) -> int:
        """Upload media file to WordPress media library.
        
        NOTE: WordPress REST API /wp/v2/media requires WordPress Application Passwords,
        not WooCommerce Consumer Keys. WooCommerce API keys don't have permission to
        upload media directly.
        
        Alternative approaches:
        1. Enable WordPress Application Passwords in WordPress settings
        2. Use external image URLs (upload to CDN/hosting first)
        3. Use WooCommerce's external image URL feature in product creation
        
        Args:
            file_path: Path to image file.
            title: Media title (defaults to filename).
            alt_text: Alt text for accessibility.
            
        Returns:
            Media ID.
            
        Raises:
            WooAPIError: If authentication fails (401 Unauthorized).
        """
        path = Path(file_path)
        
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        # Determine MIME type
        mime_type, _ = mimetypes.guess_type(file_path)
        if mime_type is None:
            mime_type = "image/jpeg"  # Default
        
        # Read file
        with open(file_path, "rb") as f:
            file_content = f.read()
        
        # Prepare headers
        headers = {
            "Content-Disposition": f'attachment; filename="{path.name}"',
            "Content-Type": mime_type,
        }
        
        # Add title and alt text if provided
        if title:
            headers["X-WP-Title"] = title
        if alt_text:
            headers["X-WP-Alt-Text"] = alt_text
        
        # Upload to WordPress media endpoint
        # Note: This requires WordPress Application Password, not WooCommerce keys
        try:
            # Use WordPress credentials if available
            if self.wp_username and self.wp_app_password:
                wp_auth = HTTPBasicAuth(self.wp_username, self.wp_app_password)
                response = requests.post(
                    f"{self.base_url}/wp/v2/media",
                    headers=headers,
                    data=file_content,
                    auth=wp_auth,
                    timeout=TIMEOUT_SECONDS * 2,  # Longer timeout for uploads
                )
            else:
                # Try with WooCommerce credentials (will likely fail with 401)
                response = self.session.post(
                    f"{self.base_url}/wp/v2/media",
                    headers=headers,
                    data=file_content,
                    timeout=TIMEOUT_SECONDS * 2,
                )
            
            if response.status_code == 401:
                raise WooAPIError(
                    "401 Unauthorized: WordPress media upload requires Application Password. "
                    "Please add WP_USERNAME and WP_APP_PASSWORD to your .env file. "
                    "Generate at: WordPress → Users → Your Profile → Application Passwords"
                )
            
            response.raise_for_status()
            media = response.json()
            
            media_id = media["id"]
            logger.info(f"Uploaded media: {path.name} (ID: {media_id})")
            
            return media_id
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                raise WooAPIError(
                    "401 Unauthorized: WordPress media upload requires Application Password. "
                    "WooCommerce Consumer Keys cannot upload media. "
                    "See: https://developer.wordpress.org/rest-api/using-the-rest-api/authentication/"
                )
            raise
    
    # Products
    
    def search_product_by_slug(self, slug: str) -> dict[str, Any] | None:
        """Search for a product by slug.
        
        Args:
            slug: Product slug.
            
        Returns:
            Product data or None if not found.
        """
        products = self._request("GET", "/wc/v3/products", params={"slug": slug})
        
        if isinstance(products, list) and len(products) > 0:
            return products[0]
        
        return None
    
    def create_variable_product(
        self,
        name: str,
        slug: str,
        categories: list[dict[str, int]],
        attributes: list[dict[str, Any]],
        images: list[dict[str, int]],
        description: str = "",
    ) -> int:
        """Create a variable product.
        
        Args:
            name: Product name.
            slug: Product slug.
            categories: List of category dicts with 'id'.
            attributes: List of attribute dicts with proper WooCommerce format.
            images: List of image dicts with 'id'.
            description: Product description.
            
        Returns:
            Created product ID.
        """
        payload = {
            "name": name,
            "slug": slug,
            "type": "variable",
            "description": description,
            "categories": categories,
            "attributes": attributes,
            "images": images,
        }
        
        product = self._request("POST", "/wc/v3/products", data=payload)
        product_id = product["id"]
        
        logger.info(f"Created variable product: {name} (ID: {product_id})")
        return product_id
    
    def create_variation(
        self,
        product_id: int,
        attributes: list[dict[str, Any]],
        regular_price: str,
        image_id: int | None = None,
    ) -> int:
        """Create a product variation.
        
        Args:
            product_id: Parent product ID.
            attributes: Variation attributes in WooCommerce format.
            regular_price: Variation price as string.
            image_id: Variation image ID (optional).
            
        Returns:
            Created variation ID.
        """
        payload: dict[str, Any] = {
            "regular_price": str(regular_price),
            "attributes": attributes,
            "manage_stock": False,
        }
        
        if image_id:
            payload["image"] = {"id": image_id}
        
        variation = self._request(
            "POST",
            f"/wc/v3/products/{product_id}/variations",
            data=payload,
        )
        
        variation_id = variation["id"]
        logger.info(f"Created variation {variation_id} for product {product_id}")
        
        return variation_id
    
    def update_product(
        self,
        product_id: int,
        images: list[dict[str, int]] | None = None,
        attributes: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Update existing product (merge images and attributes).
        
        Args:
            product_id: Product ID to update.
            images: New images to add (list of {'id': media_id}).
            attributes: New attributes to merge.
            
        Returns:
            Updated product data.
        """
        # First, get existing product
        existing = self._request("GET", f"/wc/v3/products/{product_id}")
        
        payload: dict[str, Any] = {}
        
        # Merge images
        if images:
            existing_images = existing.get("images", [])
            existing_image_ids = {img["id"] for img in existing_images}
            
            # Add new images that don't exist
            new_images = [img for img in images if img["id"] not in existing_image_ids]
            payload["images"] = existing_images + new_images
        
        # Merge attributes
        if attributes:
            existing_attrs = existing.get("attributes", [])
            # Merge logic: update existing or add new
            attr_map = {attr["id"]: attr for attr in existing_attrs}
            
            for new_attr in attributes:
                attr_id = new_attr.get("id")
                if attr_id in attr_map:
                    # Merge options
                    existing_options = set(attr_map[attr_id].get("options", []))
                    new_options = set(new_attr.get("options", []))
                    attr_map[attr_id]["options"] = list(existing_options | new_options)
                else:
                    attr_map[attr_id] = new_attr
            
            payload["attributes"] = list(attr_map.values())
        
        if payload:
            product = self._request("PUT", f"/wc/v3/products/{product_id}", data=payload)
            logger.info(f"Updated product {product_id}")
            return product
        
        return existing
    
    def get_product_variations(self, product_id: int) -> list[dict[str, Any]]:
        """Get all variations for a product.
        
        Args:
            product_id: Product ID.
            
        Returns:
            List of variations.
        """
        return self._paginated_get(f"/wc/v3/products/{product_id}/variations")
    
    # Connection test
    
    def test_connection(self) -> bool:
        """Test WooCommerce API connection.
        
        Returns:
            True if connection successful, False otherwise.
        """
        try:
            self._request("GET", "/wc/v3/products/attributes", params={"per_page": 1})
            logger.info("WooCommerce API connection successful")
            return True
        except Exception as e:
            logger.error(f"WooCommerce API connection failed: {e}")
            return False
