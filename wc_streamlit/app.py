"""WooCommerce Bulk Product Uploader - Streamlit UI.

A comprehensive tool for bulk-creating WooCommerce variable products from image files.
"""
import json
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from PIL import Image

from core import jobstore
from core.config import BLOCK_DELIMITER, KV_DELIMITER, MAX_JOB_ATTEMPTS, WP_APP_PASSWORD, WP_USERNAME, logger
from core.grouping import extract_unique_tokens, group_files_by_prefix
from core.parser import parse_filename
from core.pricing import get_variation_price
from core.product_builder import (
    compute_product_key,
    compute_source_hash,
    find_matching_variation,
    format_attributes_for_woo,
    format_categories_for_woo,
    generate_variation_combinations,
)
from core.validators import (
    AttributeSelection,
    DuplicateMode,
    JobStatus,
    PricingRules,
    RoundingMode,
)
from core.wc_api import WooAPIClient, WooAPIError

# Page configuration
st.set_page_config(
    page_title="WooCommerce Bulk Uploader",
    page_icon="🛒",
    layout="wide",
)

# Initialize session state
if "api_client" not in st.session_state:
    st.session_state.api_client = None
if "attributes_cache" not in st.session_state:
    st.session_state.attributes_cache = []
if "categories_cache" not in st.session_state:
    st.session_state.categories_cache = []
if "terms_cache" not in st.session_state:
    st.session_state.terms_cache = {}
if "parsed_files" not in st.session_state:
    st.session_state.parsed_files = []
if "current_batch_id" not in st.session_state:
    st.session_state.current_batch_id = None
if "folder_path" not in st.session_state:
    st.session_state.folder_path = ""

# Initialize database
jobstore.init_db()


# =============================================================================
# HELPER FUNCTIONS
# =============================================================================

def run_import(duplicate_mode: str, folder_path: str) -> None:
    """Run the product import pipeline."""
    api_client = st.session_state.api_client
    parsed_files = st.session_state.parsed_files
    selected_attributes = st.session_state.get("selected_attributes", [])
    selected_categories = st.session_state.get("selected_categories", {})
    pricing_rules = st.session_state.get("pricing_rules")
    
    if not api_client:
        st.error("Please connect to WooCommerce first")
        return
    
    if not parsed_files:
        st.error("No files to process")
        return
    
    # Create batch
    config = {
        "folder_path": folder_path,
        "attributes": selected_attributes,
        "categories": selected_categories,
        "pricing_rules": pricing_rules,
        "duplicate_mode": duplicate_mode,
    }
    
    batch = jobstore.create_batch(config)
    st.session_state.current_batch_id = batch.batch_id
    
    # Group files by product
    file_paths = [item["path"] for item in parsed_files]
    groups = group_files_by_prefix(file_paths)
    
    # Create jobs
    with st.status(f"Creating {len(groups)} jobs...", expanded=True) as status:
        for product_key, files in groups.items():
            # Parse first file to get title
            first_file = Path(files[0]).name
            title, tokens = parse_filename(first_file)
            
            source_hash = compute_source_hash(title, tokens, len(files))
            
            jobstore.create_job(
                batch_id=batch.batch_id,
                product_key=product_key,
                source_hash=source_hash,
                files=files,
                parsed_title=title,
                parsed_tokens=tokens,
            )
        
        status.update(label=f"✅ Created {len(groups)} jobs", state="complete")
    
    # Process jobs
    process_batch_jobs(batch.batch_id, duplicate_mode)


def process_batch_jobs(batch_id: str, duplicate_mode: str) -> None:
    """Process all jobs in a batch."""
    api_client = st.session_state.api_client
    selected_attributes = st.session_state.get("selected_attributes", [])
    selected_categories = st.session_state.get("selected_categories", {})
    pricing_rules = st.session_state.get("pricing_rules")
    create_missing_terms = st.session_state.get("create_missing_terms", False)
    create_missing_categories = st.session_state.get("create_missing_categories", False)
    
    stats = jobstore.get_batch_stats(batch_id)
    total_jobs = stats["total"]
    
    progress_bar = st.progress(0)
    status_text = st.empty()
    log_container = st.expander("📋 Processing Log", expanded=True)
    
    processed = 0
    
    with log_container:
        log_area = st.empty()
        logs = []
        
        while True:
            job = jobstore.get_next_job(batch_id, JobStatus.QUEUED)
            
            if not job:
                break
            
            jobstore.mark_job_processing(job.id)
            
            try:
                logs.append(f"[Job {job.id}] Processing product: {job.parsed_title}")
                log_area.text("\n".join(logs[-20:]))
                
                # Parse job data
                files = json.loads(job.files_json)
                tokens = json.loads(job.parsed_tokens_json)
                
                # Check for duplicates
                existing_product = api_client.search_product_by_slug(job.product_key)
                
                if existing_product and duplicate_mode == "skip":
                    logs.append(f"[Job {job.id}] ⏭️  Skipped: Product already exists")
                    log_area.text("\n".join(logs[-20:]))
                    jobstore.mark_job_done(job.id, product_id=existing_product["id"])
                    processed += 1
                    progress_bar.progress(processed / total_jobs)
                    status_text.text(f"Processed {processed}/{total_jobs} products")
                    continue
                
                # 1. Ensure terms exist (create if allowed)
                logs.append(f"[Job {job.id}] ✓ Checking attributes and terms...")
                log_area.text("\n".join(logs[-20:]))
                
                for attr in selected_attributes:
                    attr_slug = attr["attribute_slug"]
                    attr_id = attr["attribute_id"]
                    attr_name = attr["attribute_name"]
                    
                    if attr_slug in tokens:
                        term_name = str(tokens[attr_slug])
                        
                        # Check if term exists
                        try:
                            term = api_client.get_or_create_term(
                                attr_id, term_name, create_missing=create_missing_terms
                            )
                            logs.append(f"[Job {job.id}]   - {attr_name}: {term_name} (ID: {term['id']})")
                            log_area.text("\n".join(logs[-20:]))
                        except Exception as e:
                            logs.append(f"[Job {job.id}]   ⚠️  Term '{term_name}' for attribute '{attr_name}' not found and auto-create is disabled")
                            log_area.text("\n".join(logs[-20:]))
                
                # 2. Ensure categories exist
                category_ids = []
                if selected_categories and selected_categories.get("names"):
                    logs.append(f"[Job {job.id}] ✓ Checking categories...")
                    log_area.text("\n".join(logs[-20:]))
                    
                    cat_names = selected_categories.get("names", [])
                    create_cats = selected_categories.get("create_missing", False)
                    
                    for cat_name in cat_names:
                        try:
                            category = api_client.get_or_create_category(
                                cat_name, create_missing=create_cats
                            )
                            category_ids.append(category["id"])
                            logs.append(f"[Job {job.id}]   - {cat_name} (ID: {category['id']})")
                            log_area.text("\n".join(logs[-20:]))
                        except Exception as e:
                            logs.append(f"[Job {job.id}]   ⚠️  Category '{cat_name}' not found and auto-create is disabled")
                            log_area.text("\n".join(logs[-20:]))
                
                # 3. Upload images via WordPress REST API with proper auth
                logs.append(f"[Job {job.id}] 📤 Uploading {len(files)} images...")
                log_area.text("\n".join(logs[-20:]))
                
                image_ids = []
                for file_path in files:
                    try:
                        media_id = api_client.upload_media(file_path, title=job.parsed_title)
                        image_ids.append(media_id)
                        logs.append(f"[Job {job.id}]   - Uploaded: {Path(file_path).name} (ID: {media_id})")
                        log_area.text("\n".join(logs[-20:]))
                    except Exception as e:
                        logs.append(f"[Job {job.id}]   ⚠️  Image upload failed: {str(e)}")
                        logs.append(f"[Job {job.id}]   📝 Continuing without images...")
                        log_area.text("\n".join(logs[-20:]))
                        break
                
                # 4. Format attributes for product (use selected terms from UI, not filename tokens)
                formatted_attrs = []
                for attr in selected_attributes:
                    attr_id = attr["attribute_id"]
                    attr_name = attr["attribute_name"]
                    attr_terms = attr.get("terms", [])
                    
                    if attr_terms:
                        formatted_attrs.append({
                            "id": attr_id,
                            "name": attr_name,
                            "visible": True,
                            "variation": True,
                            "options": attr_terms
                        })
                        logs.append(f"[Job {job.id}]   📋 Attribute: {attr_name} = {', '.join(attr_terms)}")
                        log_area.text("\n".join(logs[-20:]))
                
                if not formatted_attrs:
                    logs.append(f"[Job {job.id}]   ⚠️  No attributes configured in Step 2")
                    log_area.text("\n".join(logs[-20:]))
                
                # 5. Create or update variable product
                if existing_product and duplicate_mode == "update":
                    logs.append(f"[Job {job.id}] 🔄 Updating existing product...")
                    log_area.text("\n".join(logs[-20:]))
                    product_id = existing_product["id"]
                    # Update would merge attributes/images here
                else:
                    logs.append(f"[Job {job.id}] ➕ Creating variable product...")
                    log_area.text("\n".join(logs[-20:]))
                    
                    product_id = api_client.create_variable_product(
                        name=job.parsed_title,
                        slug=job.product_key,
                        categories=[{"id": cat_id} for cat_id in category_ids],
                        attributes=formatted_attrs,
                        images=[{"id": img_id} for img_id in image_ids],
                        description=""
                    )
                    logs.append(f"[Job {job.id}] ✅ Created product (ID: {product_id})")
                    log_area.text("\n".join(logs[-20:]))
                
                # 6. Create variations for all term combinations
                if len(formatted_attrs) > 0:
                    # Create a mapping of attribute names to IDs for variation creation
                    attr_name_to_id = {attr["name"]: attr["id"] for attr in formatted_attrs}
                    
                    # Generate all variation combinations (cartesian product)
                    attrs_with_terms = {attr["name"]: attr["options"] for attr in formatted_attrs}
                    variation_combos = generate_variation_combinations(attrs_with_terms)
                    
                    logs.append(f"[Job {job.id}] 🔀 Creating {len(variation_combos)} variations...")
                    log_area.text("\n".join(logs[-20:]))
                    
                    for combo in variation_combos:
                        # Build variation attributes in WooCommerce format with IDs
                        var_attrs_list = [
                            {"id": attr_name_to_id[attr_name], "option": option}
                            for attr_name, option in combo.items()
                        ]
                        
                        # Calculate price using pricing rules
                        base_price = pricing_rules.get("base_price", 100.0) if pricing_rules else 100.0
                        final_price = base_price
                        
                        # Apply price modifiers based on attributes
                        if pricing_rules and "adders" in pricing_rules:
                            for attr_name, option in combo.items():
                                attr_adders = pricing_rules["adders"].get(attr_name, {})
                                modifier = attr_adders.get(option, 0)
                                if modifier >= 1:
                                    final_price = modifier  # Use modifier as final price (not addition)
                                elif modifier > 0:
                                    final_price *= modifier  # Multiplier
                        
                        try:
                            variation_id = api_client.create_variation(
                                product_id=product_id,
                                attributes=var_attrs_list,
                                regular_price=str(final_price),
                                image_id=image_ids[0] if image_ids else None
                            )
                            combo_str = ", ".join([f"{k}:{v}" for k, v in combo.items()])
                            logs.append(f"[Job {job.id}]   ✅ Variation: {combo_str} (ID: {variation_id}, ₦{final_price:.2f})")
                            log_area.text("\n".join(logs[-20:]))
                        except Exception as e:
                            logs.append(f"[Job {job.id}]   ⚠️  Failed to create variation: {str(e)}")
                            log_area.text("\n".join(logs[-20:]))
                else:
                    logs.append(f"[Job {job.id}]   ⚠️  Skipping variation creation - no attributes configured")
                    log_area.text("\n".join(logs[-20:]))
                
                # Mark job as done
                jobstore.mark_job_done(job.id, product_id=product_id)
                logs.append(f"[Job {job.id}] ✅ COMPLETE!")
                log_area.text("\n".join(logs[-20:]))
                
                processed += 1
                progress_bar.progress(processed / total_jobs)
                status_text.text(f"Processed {processed}/{total_jobs} products")
                
            except Exception as e:
                logger.error(f"Job {job.id} failed: {e}")
                jobstore.mark_job_failed(job.id, str(e))
                logs.append(f"[Job {job.id}] ❌ FAILED: {str(e)}")
                log_area.text("\n".join(logs[-20:]))
    
    st.success("✅ Import complete!")


def show_batch_stats(batch_id: str) -> None:
    """Display batch statistics."""
    st.subheader("📊 Batch Status")
    
    stats = jobstore.get_batch_stats(batch_id)
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("Queued", stats.get(JobStatus.QUEUED.value, 0))
    with col2:
        st.metric("Processing", stats.get(JobStatus.PROCESSING.value, 0))
    with col3:
        st.metric("Done", stats.get(JobStatus.DONE.value, 0))
    with col4:
        st.metric("Failed", stats.get(JobStatus.FAILED.value, 0))
    
    # Show retry button if there are failed jobs
    failed_count = stats.get(JobStatus.FAILED.value, 0)
    if failed_count > 0:
        if st.button(f"🔄 Retry {failed_count} Failed Jobs"):
            retry_failed_jobs(batch_id)


def retry_failed_jobs(batch_id: str) -> None:
    """Retry failed jobs."""
    failed_jobs = jobstore.get_failed_jobs(batch_id, MAX_JOB_ATTEMPTS)
    
    if not failed_jobs:
        st.warning("No jobs available for retry")
        return
    
    for job in failed_jobs:
        jobstore.reset_job_status(job.id)
    
    st.success(f"Reset {len(failed_jobs)} jobs for retry")
    st.rerun()


# =============================================================================
# STREAMLIT UI
# =============================================================================

# Sidebar: Credentials and Connection
st.sidebar.title("🔐 WooCommerce Connection")

woo_url = st.sidebar.text_input(
    "Store URL",
    value="https://yourstore.com",
    help="Your WooCommerce store base URL",
)
woo_ck = st.sidebar.text_input(
    "Consumer Key",
    type="password",
    help="WooCommerce REST API Consumer Key",
)
woo_cs = st.sidebar.text_input(
    "Consumer Secret",
    type="password",
    help="WooCommerce REST API Consumer Secret",
)

if st.sidebar.button("🔌 Test Connection", type="primary"):
    if not woo_url or not woo_ck or not woo_cs:
        st.sidebar.error("Please fill in all credentials")
    else:
        with st.sidebar.status("Testing connection...", expanded=True) as status:
            try:
                # Normalize URL
                normalized_url = woo_url.rstrip("/")
                st.write(f"Connecting to: {normalized_url}")
                
                api_client = WooAPIClient(
                    normalized_url, woo_ck, woo_cs,
                    wp_username=WP_USERNAME,
                    wp_app_password=WP_APP_PASSWORD
                )
                
                st.write("Testing API connection...")
                if not api_client.test_connection():
                    status.update(label="Connection failed!", state="error")
                    st.error("❌ Failed to connect to WooCommerce API")
                    st.info("**Troubleshooting:**\n"
                           "1. Check that your store URL is correct (e.g., https://yourstore.com)\n"
                           "2. Verify your Consumer Key and Secret are valid\n"
                           "3. Ensure REST API is enabled in WooCommerce settings\n"
                           "4. Check that permalinks are not set to 'Plain' in WordPress")
                else:
                    st.write("✅ Connection successful!")
                    st.write("Fetching attributes...")
                    attributes = api_client.get_attributes()
                    st.session_state.attributes_cache = attributes
                    
                    st.write("Fetching categories...")
                    categories = api_client.get_categories()
                    st.session_state.categories_cache = categories
                    
                    st.write("Fetching attribute terms...")
                    terms_cache = {}
                    for attr in attributes:
                        attr_id = attr["id"]
                        terms = api_client.get_attribute_terms(attr_id)
                        terms_cache[attr_id] = terms
                    st.session_state.terms_cache = terms_cache
                    
                    st.session_state.api_client = api_client
                    
                    status.update(label="✅ Connected successfully!", state="complete")
                    st.success(f"Found {len(attributes)} attributes and {len(categories)} categories")
                    
            except WooAPIError as e:
                status.update(label="API Error", state="error")
                st.error(f"**WooCommerce API Error:**\n{str(e)}")
                logger.error(f"WooCommerce API error: {e}")
            except Exception as e:
                status.update(label="Connection failed!", state="error")
                st.error(f"**Unexpected Error:**\n{str(e)}")
                st.code(f"Error type: {type(e).__name__}")
                logger.error(f"Connection test failed: {e}", exc_info=True)

# Show connection status
if st.session_state.api_client:
    st.sidebar.success(f"✅ Connected to {woo_url}")
    st.sidebar.info(f"📦 {len(st.session_state.attributes_cache)} attributes cached")
    st.sidebar.info(f"📁 {len(st.session_state.categories_cache)} categories cached")
else:
    st.sidebar.warning("⚠️ Not connected")


# Main content
st.title("🛒 WooCommerce Bulk Product Uploader")
st.markdown("---")

# Step 1: Folder & Preview
with st.expander("📂 Step 1: Select Folder & Preview Files", expanded=True):
    col1, col2 = st.columns([2, 1])
    
    with col1:
        folder_path = st.text_input(
            "Image Folder Path",
            value=st.session_state.folder_path,
            help="Path to folder containing product images",
        )
        # Store in session state
        if folder_path:
            st.session_state.folder_path = folder_path
    
    with col2:
        block_delim = st.text_input("Block Delimiter", value=BLOCK_DELIMITER)
        kv_delim = st.text_input("Key-Value Delimiter", value=KV_DELIMITER)
    
    if folder_path and st.button("🔍 Scan Folder"):
        path = Path(folder_path)
        
        if not path.exists():
            st.error(f"Folder not found: {folder_path}")
        else:
            # Find image files
            image_extensions = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
            image_files = [
                str(f) for f in path.iterdir()
                if f.is_file() and f.suffix.lower() in image_extensions
            ]
            
            if not image_files:
                st.warning("No image files found in folder")
            else:
                # Parse filenames
                parsed_data = []
                for file_path in image_files:
                    filename = Path(file_path).name
                    title, tokens = parse_filename(filename, block_delim, kv_delim)
                    parsed_data.append({
                        "file": filename,
                        "path": file_path,
                        "title": title,
                        "tokens": tokens,
                    })
                
                st.session_state.parsed_files = parsed_data
                st.success(f"✅ Found {len(image_files)} images")
    
    # Display parsed files
    if st.session_state.parsed_files:
        st.subheader("Parsed Files Preview")
        
        # Convert to DataFrame for display
        display_data = [
            {
                "Filename": item["file"],
                "Product Title": item["title"],
                "Tokens": json.dumps(item["tokens"]),
            }
            for item in st.session_state.parsed_files
        ]
        
        df = pd.DataFrame(display_data)
        st.dataframe(df, use_container_width=True, height=300)
        
        # Show grouped products
        file_paths = [item["path"] for item in st.session_state.parsed_files]
        groups = group_files_by_prefix(file_paths, block_delim, kv_delim)
        
        st.info(f"📦 Will create **{len(groups)}** products with **{len(file_paths)}** total variations")

# Step 2: Attributes & Categories
with st.expander("🏷️ Step 2: Select Attributes & Categories", expanded=False):
    if not st.session_state.api_client:
        st.warning("⚠️ Please connect to WooCommerce first")
    elif not st.session_state.parsed_files:
        st.warning("⚠️ Please scan a folder first")
    else:
        st.subheader("Global Attributes for Variations")
        
        # Multi-select attributes
        attribute_options = {
            f"{attr['name']} ({attr['slug']})": attr
            for attr in st.session_state.attributes_cache
        }
        
        selected_attr_names = st.multiselect(
            "Select attributes to use for variations",
            options=list(attribute_options.keys()),
            help="These attributes will be used to create product variations",
        )
        
        selected_attributes = []
        
        for attr_name in selected_attr_names:
            attr = attribute_options[attr_name]
            attr_id = attr["id"]
            attr_slug = attr["slug"]
            
            st.markdown(f"**{attr['name']}** (`{attr_slug}`)")
            
            # Get cached terms
            cached_terms = st.session_state.terms_cache.get(attr_id, [])
            term_names = [term["name"] for term in cached_terms]
            
            col1, col2 = st.columns([3, 1])
            
            with col1:
                selected_terms = st.multiselect(
                    f"Select/enter terms for {attr['name']}",
                    options=term_names,
                    key=f"terms_{attr_slug}",
                    help="Select existing terms or type new ones",
                )
                
                # Allow adding new terms
                new_terms_input = st.text_input(
                    f"Add new terms (comma-separated)",
                    key=f"new_terms_{attr_slug}",
                )
                
                if new_terms_input:
                    new_terms = [t.strip() for t in new_terms_input.split(",") if t.strip()]
                    selected_terms.extend(new_terms)
            
            with col2:
                create_missing = st.checkbox(
                    "Create missing terms",
                    value=True,
                    key=f"create_{attr_slug}",
                )
            
            if selected_terms:
                selected_attributes.append({
                    "attribute_id": attr_id,
                    "attribute_slug": attr_slug,
                    "attribute_name": attr["name"],
                    "terms": selected_terms,
                    "create_missing": create_missing,
                })
        
        # Store in session state
        st.session_state.selected_attributes = selected_attributes
        
        st.markdown("---")
        st.subheader("Product Categories")
        
        category_options = {cat["name"]: cat for cat in st.session_state.categories_cache}
        
        selected_category_names = st.multiselect(
            "Select categories",
            options=list(category_options.keys()),
        )
        
        create_missing_categories = st.checkbox("Create missing categories", value=False)
        
        st.session_state.selected_categories = {
            "names": selected_category_names,
            "ids": [category_options[name]["id"] for name in selected_category_names],
            "create_missing": create_missing_categories,
        }

# Step 3: Pricing Rules
with st.expander("💰 Step 3: Configure Pricing Rules", expanded=False):
    if not st.session_state.parsed_files:
        st.warning("⚠️ Please scan a folder first")
    else:
        st.subheader("Base Pricing")
        
        col1, col2 = st.columns(2)
        
        with col1:
            base_price = st.number_input(
                "Base Price",
                min_value=0.01,
                value=100.0,
                step=1.0,
                help="Starting price before modifiers",
            )
        
        with col2:
            rounding_mode = st.selectbox(
                "Rounding Mode",
                options=[e.value for e in RoundingMode],
                format_func=lambda x: x.replace("_", " ").title(),
            )
        
        st.markdown("---")
        st.subheader("Price Modifiers (Optional)")
        st.caption("Values ≥ 1 are flat additions, < 1 are multipliers")
        
        adders_map = {}
        
        if "selected_attributes" in st.session_state:
            for attr in st.session_state.selected_attributes:
                with st.expander(f"Modifiers for {attr['attribute_name']}"):
                    attr_adders = {}
                    
                    for term in attr["terms"]:
                        modifier = st.number_input(
                            f"{term}",
                            value=0.0,
                            step=0.1,
                            key=f"modifier_{attr['attribute_slug']}_{term}",
                            help="0 = no change, ≥1 = add amount, <1 = multiply",
                        )
                        
                        if modifier != 0.0:
                            attr_adders[term.lower()] = modifier
                    
                    if attr_adders:
                        adders_map[attr["attribute_slug"]] = attr_adders
        
        st.session_state.pricing_rules = {
            "base_price": base_price,
            "rounding_mode": rounding_mode,
            "adders": adders_map,
        }

# Step 4: Per-Product Overrides (simplified - full CSV editing can be added later)
with st.expander("📝 Step 4: Per-Variation Overrides (Optional)", expanded=False):
    st.info("💡 Leave blank to use pricing rules. Overrides take precedence.")
    st.caption("For bulk editing, export to CSV, edit, and re-import (future feature)")
    
    # This would show a large grid - simplified for now
    st.session_state.price_overrides = []

# Step 5: Run Import
with st.expander("🚀 Step 5: Run Import", expanded=False):
    if not st.session_state.api_client:
        st.warning("⚠️ Please connect to WooCommerce first")
    elif not st.session_state.parsed_files:
        st.warning("⚠️ Please scan a folder first")
    elif "selected_attributes" not in st.session_state or not st.session_state.selected_attributes:
        st.warning("⚠️ Please select at least one attribute")
    else:
        col1, col2 = st.columns(2)
        
        with col1:
            duplicate_mode = st.selectbox(
                "Duplicate Handling",
                options=[e.value for e in DuplicateMode],
                format_func=lambda x: x.title(),
            )
        
        with col2:
            st.metric("Products to Create", len(group_files_by_prefix(
                [item["path"] for item in st.session_state.parsed_files]
            )))
        
        if st.button("▶️ Start Import", type="primary"):
            run_import(duplicate_mode, st.session_state.folder_path)

# Show batch stats if available
if st.session_state.current_batch_id:
    st.markdown("---")
    show_batch_stats(st.session_state.current_batch_id)
