# AI coding agent guide for WooBulkUpload

This repo is a local Python + Streamlit app to bulk-create WooCommerce variable products from a folder of images. The authoritative design is defined in `projectscope.md`. Until more code lands, treat that file as the source of truth for structure, workflows, and constraints.

## Architecture and directories
- App: `wc_streamlit/app.py` (Streamlit UI + orchestration)
- Core modules (`wc_streamlit/core/`):
  - `wc_api.py`: Woo API client (attributes/terms/categories/media/products/variations) with pagination + retries
  - `parser.py`: filename → title + tokens (delimiters: block="__", kv="-")
  - `pricing.py`: base, adders/multipliers, rounding (none|nearest_50|nearest_100)
  - `product_builder.py`: build variable products, variation combos, payloads
  - `grouping.py`: group files into products by prefix/pattern
  - `jobstore.py`: SQLAlchemy models (Batch, Job) + repository methods
  - `config.py`: load .env, constants, rate limits
  - `validators.py`: pydantic request/DTO schemas
  - `utils.py`: slug/hash/retries helpers
- Tests live in `wc_streamlit/tests/` for parser, pricing, grouping.

## Key flows and contracts
- Connect: use `WOO_BASE_URL`, `WOO_CK`, `WOO_CS`; “Test Connection” should GET `/wc/v3/products/attributes` and cache attributes, terms, categories.
- Folder & Preview: parse filenames using block="__" to split groups and `-` for key-value tokens. Preview shows `[file, title, tokens]`.
- Variations: multi-select global attributes (by slug). Terms selected/entered; toggle create-missing terms.
- Categories: multi-select (by name); toggle create-missing categories.
- Pricing: rules + overrides. Adders map example: `{color: {red: 5, blue: 0.9}}` (>=1 flat add, <1 multiplier). Per-variation override blanks fall back to rules.
- Run pipeline (per Job): ensure terms/categories (when allowed) → upload media to `/wp/v2/media` (multipart, Content-Disposition) → create variable product → compute cartesian variation combos → price → create variations.
- Idempotency: `product_key = slug(title)`; `source_hash = md5(title + sorted(tokens) + file_count)`. Duplicate modes: `skip` (mark done), `update` (attach new media, merge attributes/terms, create only missing variations).
- Job states: `queued|processing|done|failed` with attempts, timestamps, error message. Retry failed only with exponential backoff and max_attempts.

## Implementation conventions
- Python 3.10+, strict typing + docstrings; pydantic for validation.
- Env via `python-dotenv`; never hardcode keys; read in `config.py`.
- Woo calls: handle pagination safely; retry on 429/5xx with jitter; keep concurrency small.
- Logging to file + console; include request IDs, product_key, job_id where possible.
- SQLite via SQLAlchemy; schema (in `jobstore.py`):
  - Batch(batch_id, config_json, created_at)
  - Job(id, batch_id, product_key, files_json, parsed_title, parsed_tokens_json, status, attempts, product_id, error_message, created_at, updated_at)

## Developer workflows
- Setup (expected): create `.env` with `WOO_BASE_URL`, `WOO_CK`, `WOO_CS`; install from `wc_streamlit/requirements.txt`; run `streamlit run wc_streamlit/app.py`.
- Tests: run `pytest -q` targeting `wc_streamlit/tests/`.
- Streamlit UX: Sidebar has credentials + Test; main has steps: 1) Folder & Preview 2) Attributes & Categories 3) Pricing 4) Overrides 5) Run. Use expanders for large grids; CSV import/export for overrides is a plus.

## Tips for contributors and AI agents
- Preserve idempotency and duplicate protection across runs.
- When updating existing products, only create missing variations; don’t duplicate.
- Use attribute/term IDs when available; fall back to names if IDs absent (per Woo API behavior).
- Include small, production-minded touches: progress counters, % bar, rolling log, actionable error messages.

If any of the above diverges from new code as it’s implemented, please update this file and `projectscope.md` together so future agents have accurate guidance.
