"""Quick test script for WooCommerce API connection."""
import os
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

base_url = os.getenv("WOO_BASE_URL", "").rstrip("/")
consumer_key = os.getenv("WOO_CK", "")
consumer_secret = os.getenv("WOO_CS", "")

print("=" * 60)
print("WooCommerce API Connection Test")
print("=" * 60)
print(f"Base URL: {base_url}")
print(f"Consumer Key: {consumer_key[:10]}...{consumer_key[-4:]}")
print(f"Consumer Secret: {consumer_secret[:10]}...{consumer_secret[-4:]}")
print()

# Construct full API URL
if not base_url.endswith("/wp-json"):
    api_url = f"{base_url}/wp-json"
else:
    api_url = base_url

test_endpoint = f"{api_url}/wc/v3/products/attributes"

print(f"Testing endpoint: {test_endpoint}")
print()

try:
    # Test connection
    response = requests.get(
        test_endpoint,
        auth=HTTPBasicAuth(consumer_key, consumer_secret),
        params={"per_page": 1},
        timeout=10,
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response Headers:")
    for key, value in response.headers.items():
        if key.lower() in ['content-type', 'x-wc-version', 'link']:
            print(f"  {key}: {value}")
    print()
    
    if response.status_code == 200:
        print("✅ SUCCESS!")
        print(f"Response: {response.json()}")
    elif response.status_code == 401:
        print("❌ AUTHENTICATION FAILED")
        print("Check your Consumer Key and Consumer Secret")
        print(f"Error: {response.text}")
    elif response.status_code == 404:
        print("❌ ENDPOINT NOT FOUND")
        print("WooCommerce REST API might not be enabled or URL is incorrect")
        print(f"Error: {response.text}")
    else:
        print(f"❌ ERROR: {response.status_code}")
        print(f"Response: {response.text}")
        
except requests.exceptions.Timeout:
    print("❌ CONNECTION TIMEOUT")
    print("Server took too long to respond")
except requests.exceptions.ConnectionError as e:
    print("❌ CONNECTION ERROR")
    print(f"Could not connect to {base_url}")
    print(f"Error: {e}")
except Exception as e:
    print(f"❌ UNEXPECTED ERROR: {type(e).__name__}")
    print(f"Details: {e}")

print()
print("=" * 60)
