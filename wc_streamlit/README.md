# WooCommerce Bulk Product Uploader

A powerful local Python + Streamlit application for bulk-creating WooCommerce variable products from a folder of images. Automatically parse product names and attributes from filenames, manage variations, set pricing rules, and track import progress with full retry capabilities.

## ✨ Features

- **Filename Parsing**: Extract product titles and attributes from structured filenames
- **Live WooCommerce Integration**: Fetch and cache attributes, terms, and categories
- **Flexible Variations**: Support 2+ variation attributes with cartesian product generation
- **Smart Pricing**: Base price + adders/multipliers + per-variation overrides + rounding modes
- **Idempotency**: Detect duplicates via product key and source hash
- **Job Tracking**: SQLite database tracks each product import with status and error messages
- **Progress UI**: Real-time progress bars, counters, and rolling logs
- **Retry Failed**: Automatically retry failed jobs with exponential backoff
- **Create Missing**: Toggle to create missing attribute terms and categories
- **Duplicate Handling**: Skip or update existing products

## 🚀 Quick Start

### Prerequisites

- Python 3.10 or higher
- WooCommerce store with REST API enabled
- Consumer Key and Consumer Secret from WooCommerce

### Installation

1. **Clone or download this repository**

2. **Install dependencies**

```bash
cd wc_streamlit
pip install -r requirements.txt
```

3. **Configure environment**

Create a `.env` file in the project root:

```bash
WOO_BASE_URL=https://yourstore.com
WOO_CK=ck_your_consumer_key_here
WOO_CS=cs_your_consumer_secret_here
```

You can copy `.env.example` as a starting point:

```bash
cp .env.example .env
```

**Getting WooCommerce Credentials:**
1. Go to WooCommerce → Settings → Advanced → REST API
2. Click "Add Key"
3. Set permissions to "Read/Write"
4. Copy Consumer Key and Consumer Secret

### Run the Application

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`

## 📝 Usage Guide

### Step 1: Connect to WooCommerce

1. Enter your store URL, Consumer Key, and Consumer Secret in the sidebar
2. Click "Test Connection"
3. The app will cache all attributes, terms, and categories

### Step 2: Select Folder & Preview Files

1. Enter the path to your folder containing product images
2. Configure delimiters (default: `__` for blocks, `-` for key-value pairs)
3. Click "Scan Folder"
4. Preview parsed titles and tokens

**Filename Convention:**

```
ProductName__attribute1-value1__attribute2-value2.jpg
```

**Examples:**

```
T-Shirt__color-red__size-M.jpg
T-Shirt__color-blue__size-L.jpg
Shoes__color-black__size-42__brand-nike.png
```

This creates:
- Product: "T-Shirt" with variations for color and size
- Product: "Shoes" with variations for color, size, and brand

### Step 3: Select Attributes & Categories

1. Multi-select which global attributes to use for variations
2. For each attribute, select or enter term values
3. Toggle "Create missing terms" if you want new terms auto-created
4. Select product categories
5. Toggle "Create missing categories" if needed

### Step 4: Configure Pricing Rules

1. Set base price (starting point for all variations)
2. Choose rounding mode:
   - **None**: No rounding
   - **Nearest 50**: Round to nearest 50 (e.g., 132 → 150)
   - **Nearest 100**: Round to nearest 100 (e.g., 145 → 100)
3. Add price modifiers per attribute term:
   - **Value ≥ 1**: Flat addition (e.g., `10` adds $10)
   - **Value < 1**: Multiplier (e.g., `1.2` increases by 20%, `0.8` decreases by 20%)

**Example:**
- Base price: $100
- Red color: +$10 (flat)
- Large size: ×1.2 (20% increase)
- Final price for red/large: (100 + 10) × 1.2 = $132

### Step 5: Run Import

1. Choose duplicate handling:
   - **Skip**: Ignore products that already exist
   - **Update**: Merge new images/attributes, create missing variations only
2. Click "Start Import"
3. Monitor progress bar and live logs
4. If any jobs fail, click "Retry Failed Jobs"

## 🗂️ Project Structure

```
wc_streamlit/
├── app.py                       # Streamlit UI & orchestration
├── core/
│   ├── __init__.py
│   ├── config.py                # Environment & logging config
│   ├── utils.py                 # Slug, hash, retry helpers
│   ├── validators.py            # Pydantic schemas
│   ├── parser.py                # Filename → title + tokens
│   ├── grouping.py              # Group files by product
│   ├── pricing.py               # Price calculation logic
│   ├── jobstore.py              # SQLAlchemy models & repo
│   ├── wc_api.py                # WooCommerce API client
│   └── product_builder.py       # Variation combos & payloads
├── tests/
│   ├── __init__.py
│   ├── test_parser.py           # Parser unit tests
│   ├── test_pricing.py          # Pricing unit tests
│   └── test_grouping.py         # Grouping unit tests
├── requirements.txt
├── .env.example
└── README.md
```

## 🧪 Running Tests

```bash
pytest -v
```

Run specific test files:

```bash
pytest wc_streamlit/tests/test_parser.py -v
pytest wc_streamlit/tests/test_pricing.py -v
pytest wc_streamlit/tests/test_grouping.py -v
```

## 🔧 Configuration

### Environment Variables

Create a `.env` file with:

```bash
WOO_BASE_URL=https://yourstore.com
WOO_CK=ck_your_consumer_key
WOO_CS=cs_your_consumer_secret
```

### Delimiters

Default delimiters can be changed in `core/config.py`:

```python
BLOCK_DELIMITER = "__"   # Separates blocks
KV_DELIMITER = "-"       # Separates keys from values
```

Or configure them in the UI when scanning folders.

### Rate Limits & Retries

Adjust in `core/config.py`:

```python
MAX_RETRIES = 3                  # API retry attempts
BACKOFF_FACTOR = 2.0            # Exponential backoff multiplier
MAX_CONCURRENT_UPLOADS = 3       # Parallel media uploads
TIMEOUT_SECONDS = 30             # Request timeout
MAX_JOB_ATTEMPTS = 3            # Job retry attempts
```

## 🐛 Troubleshooting

### Connection Issues

**Error: "Failed to connect to WooCommerce API"**

- Verify your store URL is correct (no trailing slash)
- Check Consumer Key and Consumer Secret
- Ensure REST API is enabled in WooCommerce
- Check firewall/security plugins aren't blocking API requests

### File Not Found

**Error: "Folder not found"**

- Use absolute paths: `C:\Users\YourName\Pictures\Products` (Windows) or `/home/user/products` (Linux/Mac)
- Ensure folder contains image files (.jpg, .jpeg, .png, .gif, .webp)

### Rate Limiting

**Error: "Rate limited: retry after 60s"**

- WooCommerce has rate limits (default: 100 requests/minute)
- The app automatically retries with backoff
- Reduce `MAX_CONCURRENT_UPLOADS` in config if needed

### Parsing Issues

**Filenames not parsing correctly**

- Ensure delimiters match your naming convention
- Check for extra spaces or special characters
- Use Preview to verify parsing before importing

### Failed Jobs

**Jobs stuck in "Failed" status**

- Check the error message in batch stats
- Common issues: invalid image files, missing attributes, network errors
- Click "Retry Failed Jobs" to retry with exponential backoff
- Check logs in `wc_streamlit.log` for details

## 📊 Database

The app uses SQLite (`wc_products.db`) to track batches and jobs.

**Schema:**

- **Batch**: Import configuration snapshots
- **Job**: Individual product import jobs with status tracking

Query the database directly:

```bash
sqlite3 wc_products.db "SELECT * FROM jobs WHERE status='failed';"
```

## 🔐 Security

- Never commit `.env` file to version control
- Consumer Key/Secret are stored in `.env` only
- Use "Read/Write" permissions (not "Read/Write/Delete")
- Rotate keys regularly

## 📈 Performance

- **100+ images**: Typically completes in 5-10 minutes
- **Pagination**: Safely handles large attribute/category lists
- **Retries**: Automatic retry on 429/5xx errors
- **Logging**: Comprehensive logs for debugging

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass: `pytest -v`
5. Submit a pull request

## 📄 License

MIT License - feel free to use and modify for your needs.

## 🆘 Support

For issues or questions:

1. Check the troubleshooting section
2. Review logs in `wc_streamlit.log`
3. Open an issue on GitHub with error details

---

Built with ❤️ using Python, Streamlit, and WooCommerce REST API
