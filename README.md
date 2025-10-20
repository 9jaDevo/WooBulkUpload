# WooCommerce Bulk Product Uploader

🛒 Automate bulk product uploads to WooCommerce by parsing structured image filenames.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/streamlit-1.28+-red.svg)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Overview

This tool simplifies bulk product uploads by:
- **Parsing filenames** to extract product names and variation attributes
- **Auto-creating** variable products with all variation combinations
- **Managing pricing** with rules, modifiers, and per-variation overrides
- **Tracking progress** with SQLite job queue and retry capabilities
- **Handling duplicates** intelligently (skip or merge)

Perfect for stores with hundreds of product images that follow a naming convention.

## Quick Start

```bash
# 1. Install dependencies
cd wc_streamlit
pip install -r requirements.txt

# 2. Configure credentials
cp .env.example .env
# Edit .env with your WooCommerce credentials

# 3. Test connection (optional but recommended)
python test_connection.py

# 4. Run the app
streamlit run app.py
```

The app opens at `http://localhost:8501`

**Connection Issue?** See [CONNECTION_FIX.md](CONNECTION_FIX.md) for troubleshooting.

## Example Workflow

**Your image files:**
```
T-Shirt__color-red__size-M.jpg
T-Shirt__color-red__size-L.jpg
T-Shirt__color-blue__size-M.jpg
T-Shirt__color-blue__size-L.jpg
```

**Result:** One variable product "T-Shirt" with 4 variations (2 colors × 2 sizes)

## Features

✅ Filename parsing with configurable delimiters  
✅ Live WooCommerce attribute/term/category caching  
✅ Cartesian product variation generation  
✅ Flexible pricing (base + adders + multipliers + overrides)  
✅ SQLite job queue with status tracking  
✅ Progress UI with real-time logs  
✅ Retry failed jobs with exponential backoff  
✅ Idempotency and duplicate detection  
✅ Create missing terms/categories on-the-fly  

## Documentation

- [Quick Start Guide](QUICK_START.md) - Testing and workflow steps
- [Connection Troubleshooting](CONNECTION_FIX.md) - Resolve API issues
- [Full README with setup](wc_streamlit/README.md)
- [Project Scope & Design](projectscope.md)
- [AI Agent Instructions](.github/copilot-instructions.md)
- [Implementation Summary](IMPLEMENTATION.md)

## Project Structure

```
wc_streamlit/           # Main application
├── app.py              # Streamlit UI
├── core/               # Core business logic
│   ├── wc_api.py       # WooCommerce API client
│   ├── parser.py       # Filename parsing
│   ├── pricing.py      # Price calculation
│   ├── product_builder.py  # Variation logic
│   └── jobstore.py     # Database models
└── tests/              # Unit tests

.github/                # GitHub metadata
projectscope.md         # Design document
```

## Tech Stack

- **Python 3.10+**
- **Streamlit** - Web UI
- **SQLAlchemy** - Database ORM
- **Requests** - HTTP client
- **Pydantic** - Data validation
- **Pillow** - Image processing
- **pytest** - Testing

## Requirements

- Python 3.10+
- WooCommerce store with REST API enabled
- Consumer Key & Consumer Secret (Read/Write permissions)

## Contributing

1. Fork the repo
2. Create a feature branch
3. Add tests for new features
4. Run `pytest -v` to ensure all tests pass
5. Submit a pull request

## License

MIT License - Use freely for commercial or personal projects.

## Support

- 📖 [Read the docs](wc_streamlit/README.md)
- 🐛 [Report issues](https://github.com/yourusername/WooBulkUpload/issues)
- 💬 [Discussions](https://github.com/yourusername/WooBulkUpload/discussions)

---

**Made with ❤️ for WooCommerce store owners who value automation**
