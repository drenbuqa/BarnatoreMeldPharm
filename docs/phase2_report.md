# Phase 2 Implementation Report — Meld Pharm

---

## 1. Files Modified

### `models/product.py`
- **`Product.create()`**: Now injects `created_at: datetime.utcnow()` (via `setdefault` — will not overwrite an existing value) and `updated_at: datetime.utcnow()` before `insert_one`.
- **`Product.update()`**: Now sets `updated_at: datetime.utcnow()` in the data passed to `$set`. Never touches `created_at`.

### `routes/admin.py`
- **`product_details_json()`**: Fixed variant list comprehension. Now uses `v.get('variant_name')` as primary name, falls back to `' / '.join(v.get('attributes', {}).values())`, then `'Variant'`. Also exposes `attributes` dict in each variant object for the modal.
- **`_build_product_data()`**: Added comment documenting Kosovo timezone assumption for `discount_from` / `discount_until` date fields.
- **`check_sku()` (new route)**: Added `GET /admin/check_sku?sku=<value>&exclude_id=<product_id>` with `@login_required @admin_required`. Queries for any active product with a matching top-level `sku` or `variants.sku`, excluding the current product by ID. Returns `{duplicate: bool, count: int}`.

### `routes/main.py`
- **`_CATEGORY_HINTS`**: Updated all stale category/subcategory strings to match the current `CATEGORIES` dict exactly:
  - `'Mbrojtje nga Dielli'` → `'Kremra Dielli (SPF)'`
  - Hair hints: moved from standalone `'Flokët'` category to `'Dermokozmetikë'` / `'Kujdes për flokët'`
  - `'Suplementë & Vitamina'` → `'Suplemente & Vitamina'` (with correct accent)
  - `'Baby & Mami'` → `'Nënë & Fëmijë'`
  - `'Higjiena Gojore'` → `'Kujdes Personal & Higjienë'` / `'Kujdes Oral'`
  - Added subcategory hints for serum, spots, sensitive skin, face care, omega, minerals, immunity, energy, pregnancy, oral care.

### `templates/admin/product_form.html`
- **`_uploadInProgress` counter**: Added global `let _uploadInProgress = 0`. Incremented at start of each of the three upload functions (`r2DoUpload`, `r2DoUploadAppend`, `r2DoUploadVariant`), decremented in `finally` blocks.
- **Upload failure resilience**: On upload failure, the existing image URL is no longer cleared (the `catch` blocks no longer touch the URL field).
- **Form submit guard**: Added a `submit` event listener (capture phase) that blocks the submit and shows an Albanian toast if `_uploadInProgress > 0`: *"Ju lutemi prisni të përfundojë ngarkimi i imazhit para se të ruani."*
- **Double-submit prevention**: Added `_formSubmitting` flag. On first submit, the flag is set and the submit button is disabled with a spinner. Subsequent submit events are blocked.
- **SKU duplicate warning**: Added `<small id="sku-duplicate-warning">` below the SKU input. Added JS `blur` handler on `#sku` that calls `/admin/check_sku` (debounced 400ms) and shows the warning `"⚠ Ky SKU ekziston tek një produkt tjetër."` if a duplicate is found. Warning clears on any `input` event. Non-blocking — does not prevent form submission.

---

## 2. New Files Created

| File | Purpose |
|---|---|
| `scripts/backup_full.py` | Full MongoDB product backup with image inventory. Requires `--confirm-production`. |
| `scripts/catalogue_stats.py` | Read-only catalogue health statistics. Requires `--confirm-production`. |
| `docs/variant_system.md` | Detailed documentation of the variant builder system. |
| `docs/redesign_reference.md` | Complete CATEGORIES dict, form field inventory, and frontend architecture summary. |
| `docs/phase2_report.md` | This file. |

---

## 3. Bug Status

### A — Timestamps (`created_at` / `updated_at` never set)
**Status: Fixed.**
- `Product.create()`: injects both fields. `created_at` uses `setdefault` so it is never overwritten.
- `Product.update()`: injects `updated_at`. `created_at` is never touched during edits.
- Older products with no timestamps continue to work — all read paths already handle `None` timestamps gracefully (e.g., `created_str = created.strftime(…) if hasattr(created, 'strftime') else str(created or '')`).

### B — Variant name always blank in deleted products modal
**Status: Fixed.**
- Root cause: `product_details_json` built variant list as `[{'name': v.get('name',''), ...}]`. Variants have no `name` field; the display name is stored as `variant_name`.
- Fix: primary source is `v.get('variant_name')`, fallback is `' / '.join(attributes.values())`, final fallback is `'Variant'`.
- Also added `attributes` dict to the variant JSON so the modal can display individual dimension values.

### C — Stale chatbot category hints
**Status: Fixed.**
- Five category strings were stale (did not match CATEGORIES keys/subcategories). All updated. Subcategory hints were also improved for serum, spots, sensitive skin, face, omega, minerals, immunity, energy, pregnancy, and oral care.

### D — Image upload async race condition
**Status: Fixed.**
- Added `_uploadInProgress` counter across all three upload code paths.
- Form submit is blocked (with user-visible Albanian toast) while any upload is in flight.
- Upload failure no longer clears the existing image URL.
- Added `_formSubmitting` double-submit prevention flag.

### E — Discount dates stored as strings instead of BSON dates
**Status: Pre-existing fix confirmed; comment added.**
- Investigation found that `_form_optional_date()` (line 78–85 of `routes/admin.py`) already returns a Python `datetime` object via `datetime.strptime(raw_value, '%Y-%m-%d')`. PyMongo serialises this as a BSON Date automatically.
- The confirmed bug (plain strings in DB) may apply only to products created before `_form_optional_date` was introduced. No migration was performed (out of scope for Phase 2).
- Added an inline comment in `_build_product_data` documenting the Kosovo timezone assumption: *"Date entered as local Kosovo time (Europe/Belgrade / CET+1) but stored as naive UTC midnight — acceptable for daily granularity."*

### F — No duplicate SKU detection
**Status: Fixed.**
- Server route `GET /admin/check_sku` added, checking both top-level `sku` and `variants.sku` fields.
- Client-side debounced blur handler on the SKU input shows an inline warning (non-blocking).

---

## 4. Security Findings

### FINDING-001 — `WORKER_UPLOAD_SECRET` Exposed in Browser

**Severity: HIGH**

**Location:** `templates/admin/product_form.html`, line 1642 (in the R2 upload script block):
```javascript
const _WORKER_SECRET = "{{ worker_secret }}";
```

**Source:** `routes/admin.py` lines 809–810, 834–835, 896–897:
```python
worker_secret=os.environ.get('WORKER_UPLOAD_SECRET', '')
```

**Is it a permanent reusable credential?** Yes. `WORKER_UPLOAD_SECRET` is a static Bearer token set in the server environment. It is used to authenticate all direct-to-R2 uploads. Any user who can open the browser DevTools on an admin product form page can read this token from the page source or the JavaScript context. Because the admin is protected by login, the exposure is currently limited to authenticated admin accounts — but the token cannot be scoped further, so a compromised admin session permanently exposes the upload endpoint.

**Recommended fix — server-side pre-signed URL pattern:**
1. Remove `worker_secret` from all `render_template` calls and from the template entirely.
2. Add a server-side route `POST /admin/upload_presign` (login + admin required) that:
   - Accepts `{filename, content_type}` as JSON.
   - Calls the Cloudflare R2 API to generate a short-lived pre-signed upload URL (valid for ~60 seconds, single-use if R2 supports it, or limited to one upload).
   - Returns `{upload_url, final_url}` to the browser.
3. The browser JS calls `/admin/upload_presign` first, then PUTs the file directly to `upload_url`, then uses `final_url` as the image URL.
4. The Worker secret never leaves the server. The pre-signed URL expires after the upload window.

**No action taken on this in Phase 2** (code changes to secrets require a separate review and deployment step).

---

### FINDING-002 — `_build_product_data` Has No Field Allowlist (Future Product Editor Role)

**Severity: LOW (future risk)**

`_build_product_data` builds the product document from an explicit whitelist of `request.form.get(...)` calls, which is correct. However, if a "Product Editor" role is ever added (a non-admin user who can edit products), the same function would be called without additional filtering. Fields like `is_pharmacist_choice`, `is_best_seller`, `featured`, and `labels` could be set by any user who can reach the edit form.

**Recommendation:** Before adding a Product Editor role, refactor `_build_product_data` to accept a `permitted_fields` set parameter. Admin-only fields (`is_best_seller`, `is_pharmacist_choice`, `featured`, `labels`, `offer_*`) are only included when `permitted_fields` contains them. This makes the allowlist explicit and auditable per role.

---

## 5. Remaining Issues Requiring Production Migration or Manual Approval

### 5.1 Pre-existing products with string `discount_from` / `discount_until`
Products created before `_form_optional_date` was introduced may have these fields stored as plain strings (e.g., `"2024-03-15"`). `Product._offer_deadline_date()` already handles string parsing as a fallback, so these products continue to work. A one-time migration script to convert strings to BSON dates would clean this up but requires production DB access and careful testing.

### 5.2 Products with no `created_at` / `updated_at`
All products created before this fix have no timestamps. The admin product list and any future sorting/filtering by creation date will show blank values for these. A backfill migration using `_id.generation_time` (the ObjectId encodes creation time) would be safe and reversible but requires production DB access.

### 5.3 `WORKER_UPLOAD_SECRET` rotation
After the pre-signed URL refactor (FINDING-001) is implemented, the existing `WORKER_UPLOAD_SECRET` should be rotated, since it has been exposed in browser HTML to all admin users who have ever opened a product form page.

### 5.4 Cart link breakage from variant attribute renames
As documented in `docs/variant_system.md` §3, renaming an attribute value silently orphans all cart items referencing that variant. No runtime protection exists. This requires either a redirect table in MongoDB or a user-facing warning in the product form before saving.

---

## 6. Complete CATEGORIES Dict

See `docs/redesign_reference.md` §1 for the verbatim dict.

---

## 7. Complete Form Field Inventory

See `docs/redesign_reference.md` §2 for the full table.

---

## 8. Frontend Architecture Summary

See `docs/redesign_reference.md` §3 for the full summary.

**Key points:**
- Custom CSS only (no utility framework). Two-column grid layout.
- Vanilla JS, inline scripts. State in `optionGroups` array and `activeLabels` Set.
- Quill 1.3.7 (CDN) for `description`, `how_to_use`, `key_ingredients`.
- R2 upload via Cloudflare Worker (Bearer token, currently exposed — see FINDING-001) or fallback to `/admin/upload_image`.
- Three upload code paths: main image, additional images, variant images — all share `_uploadInProgress` counter after Phase 2 fix.
