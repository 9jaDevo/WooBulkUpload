Build a local Python + Streamlit app that bulk-creates WooCommerce variable products from a folder of images. It must support: filename parsing for titles/tokens, live fetch of Woo attributes/terms/categories, create-missing terms/categories toggles, per-product per-variation price overrides, job tracking with SQLite, progress UI, and retry-failed. Ship with production-minded structure, error handling, config, and tests.

Tech constraints

Python 3.10+

Streamlit for UI (runs locally)

requests, pydantic, Pillow (image checks), python-slugify, sqlalchemy, tqdm

Strict typing + docstrings

.env via python-dotenv

Logging to file + console

Idempotency and duplicate protection

Pagination-safe Woo calls

Project structure

wc_streamlit/
  app.py                       # Streamlit UI & orchestration
  core/
    wc_api.py                  # Woo API client (attrs/terms/cats/media/products/variations)
    parser.py                  # filename → title + tokens
    pricing.py                 # base + adders/multipliers + rounding
    product_builder.py         # create variable products + variations
    jobstore.py                # SQLAlchemy models + repo (batches, jobs)
    grouping.py                # group files into products (prefix/pattern)
    config.py                  # load env + constants
    validators.py              # pydantic schemas for UI payloads
    utils.py                   # common helpers (slug, hash, retries)
  tests/
    test_parser.py
    test_pricing.py
    test_grouping.py
  requirements.txt
  .env.example
  README.md


Key features & flows

Connect: enter WOO_BASE_URL, WOO_CK, WOO_CS → Test button pings /wc/v3/products/attributes and caches attributes + terms + categories.

Folder & Preview: pick folder path; parse filenames with configurable delimiters: block="__", kv="-". Preview table shows [file, title, tokens].

Attributes & Categories:

Multi-select global attributes to use for variations (by slug).

For each selected attribute, pick/enter terms (chips input). Toggle create-missing terms.

Category multi-select (by name). Toggle create-missing categories.

Pricing:

Base price, rounding (none|nearest_50|nearest_100).

Optional adders/multipliers map: {attr: {term: number}} where <1 = multiplier, >=1 = flat add.

Per-product overrides: for each product show a compact grid (or paginated form) with each variation combo row and a price input. If blank → fallback to rules.

Run:

Stores a batch config snapshot and jobs (one per product) in SQLite.

For each job: ensure terms (if allowed), ensure categories (if allowed), upload images to /wp/v2/media, create variable product, compute variation combos and prices, create variations.

Progress: counters, % bar, rolling log.

Retry: button Retry failed only (respect max_attempts with exponential backoff).

Idempotency/Duplicates:

Compute product_key = slug(title) and source_hash = md5(title + sorted(tokens) + file_count).

Before create, search Woo by slug/title. If exists:

duplicate_mode=skip: mark done with note.

duplicate_mode=update: attach new images, merge attributes/terms, create missing variations only.

Acceptance criteria

Imports 100+ images reliably with progress and final summary.

Handles 2+ variation attributes and per-variation override prices per product.

Creates missing attribute terms/categories when toggled on.

Logs errors with actionable messages. No unhandled exceptions.

Job table shows queued|processing|done|failed with attempts and timestamps.

Rerun supports retry failed only and skip duplicates.

Unit tests pass for parser/pricing/grouping.

Implementation details to follow

wc_api.py: wrap Woo endpoints with robust pagination + error raise; media upload via /wp/v2/media with Content-Disposition and multipart/form-data.

product_builder.py: cartesian product of selected terms; attribute payload uses attribute id and term id (or name if id absent).

jobstore.py: SQLAlchemy models:

Batch(batch_id, config_json, created_at)

Job(id, batch_id, product_key, files_json, parsed_title, parsed_tokens_json, status, attempts, product_id, error_message, created_at, updated_at)

convenience repo methods for stats, next job, mark done/failed.

Streamlit UX niceties:

Sidebar: credentials & “Test Connection”

Main: 1) Folder & Preview, 2) Attributes & Categories, 3) Pricing, 4) Overrides, 5) Run

Expander for large override grids; CSV import/export for overrides is a plus.

Config & security:

.env → default values; never hardcode keys in repo.

Rate limit friendly: small concurrency (optional threads) + retry with backoff on 429/5xx.

Deliverables

Fully working Streamlit app.

Tests: parser/pricing/grouping.

README with setup, env, how to run, and troubleshooting.