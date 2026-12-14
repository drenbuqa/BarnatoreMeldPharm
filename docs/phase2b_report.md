# Meld Pharm — Phase 2B Report

> Phase 2B addressed a confirmed HIGH-severity security issue, added a backup verification test suite, improved the catalogue statistics script, produced a documentation ZIP, and specified the AI-assisted catalogue improvement architecture.
>
> **Production actions still required:** credential rotation and Worker deactivation (see Section 1.3).

---

## 1. R2 Credential Security Fix

### 1.1 What changed

**Severity before fix:** HIGH — `WORKER_UPLOAD_SECRET` was serialised into every admin product-form page load as a browser-visible JavaScript constant.

#### `routes/admin.py`

| Change | Description |
|---|---|
| New route `POST /admin/upload_image_secure` | Server-side upload with magic-bytes validation, 10 MB size cap, UUID object keys, and full Pillow processing. `@login_required` + `@admin_required`. |
| Removed `worker_url=` and `worker_secret=` kwargs | Stripped from all three `render_template('admin/product_form.html', …)` calls in `new_product`, `edit_product`, and their error paths. |

#### `templates/admin/product_form.html`

| Change | Lines (before fix) |
|---|---|
| Removed `const _WORKER_URL = "{{ worker_url }}";` | 1692 |
| Removed `const _WORKER_SECRET = "{{ worker_secret }}";` | 1693 |
| Removed `const _USE_WORKER = !!_WORKER_URL;` | 1694 |
| `_R2_UPLOAD_URL` now hardwired to `url_for('admin.upload_image_secure')` | 1695 |
| `_buildFetchOpts` now always appends CSRF token; Bearer header removed | 1701–1708 |

### 1.2 Why it is now safe

No credential ever leaves the server. The browser sends a multipart POST to `/admin/upload_image_secure`, protected by Flask-Login session cookies and CSRF. The server validates the file (content-type prefix, size, magic bytes), processes it with Pillow, and uploads to R2 via boto3 using server-side environment variables.

### 1.3 Production actions still required

1. **Rotate `WORKER_UPLOAD_SECRET`** — the old value was exposed to any admin who ever loaded the product form before this fix. Generate a new 32-byte random secret.
2. **Remove `WORKER_UPLOAD_SECRET` and `WORKER_UPLOAD_URL` from Fly.io secrets:**
   ```
   fly secrets unset WORKER_UPLOAD_SECRET WORKER_UPLOAD_URL
   ```
3. **Update or deactivate the Cloudflare Worker** — it is no longer used by the admin upload flow. If nothing else uses it, delete the Worker in the Cloudflare dashboard.
4. **Verify:** `grep -r "WORKER_UPLOAD_SECRET\|WORKER_UPLOAD_URL" .` should return zero results after the fix.

Full rotation steps: see `docs/r2_security_fix.md`.

---

## 2. Backup Verification

### 2.1 Test script

`scripts/test_backup_restore.py` — created in Phase 2B. No production DB is used; it always targets `meldpharm_test`.

**To run:**
```bash
python scripts/test_backup_restore.py
```
(requires `MONGO_URI` in environment; the test swaps the database name automatically)

### 2.2 Synthetic dataset

| # | Product | Key attribute |
|---|---|---|
| 1 | Test Simple Product | No variants |
| 2 | Test Variant Product | 2 variants: 200ml / 400ml with separate SKUs |
| 3 | Test Deleted Product | `is_deleted: true` |
| 4 | Test Discounted Product | `discount_start` / `discount_end` datetime fields |
| 5 | Test No Image Product | `image_url: ""`, `images: []` |

### 2.3 Assertions (10 total)

| ID | Assertion | Expected |
|---|---|---|
| A1 | All 5 products exported | total == 5 |
| A2 | Active count | 4 |
| A3 | Deleted in `deleted_products.json` | 1 |
| A4 | Deleted product SKU | TST-003 |
| A5 | ObjectIds as `{"$oid": "..."}` | all docs |
| A6 | Datetimes as `{"$date": "..."}` | discount_start, discount_end |
| A7 | Image inventory has 5 entries | len == 5 |
| A8 | No-image product flagged | at least 1 entry with "no_image" flag |
| A9 | All 3 JSON files parse | products_full, deleted_products, image_inventory |
| A10 | Variant product has 2 variants | TST-002 variants len == 2 |

**Run results (Phase 2B.1 — isolated local MongoDB, port 37017):**

| ID | Assertion | Result |
|---|---|---|
| A1 | All 5 products exported | **PASS** |
| A2 | 4 active products | **PASS** |
| A3 | 1 deleted in deleted_products.json | **PASS** |
| A4 | Deleted product SKU is TST-003 | **PASS** |
| A5 | ObjectIds as `{"$oid": "..."}` | **PASS** |
| A6 | Datetimes as `{"$date": "..."}` | **PASS** |
| A7 | Image inventory has 5 entries | **PASS** |
| A8 | No-image product flagged | **PASS** |
| A9-products_full.json | File parses to list | **PASS** |
| A9-deleted_products.json | File parses to list | **PASS** |
| A9-image_inventory.json | File parses to list | **PASS** |
| A10 | Variant product has 2 variants | **PASS** |

**12 / 12 assertions passed.** Test ran against an isolated `mongod` instance on `127.0.0.1:37017` with no production credentials. `meldpharm_test` database was dropped and temp backup directory deleted after the run.

### 2.4 R2 image file backup (rclone / aws CLI)

The `backup_full.py` script backs up MongoDB documents (URLs, metadata). To back up the actual image bytes stored in Cloudflare R2:

**Option A — rclone (recommended)**
```bash
# 1. Install rclone: https://rclone.org/install/
# 2. Configure an S3-compatible remote pointing to your R2 bucket:
rclone config
#    Choose: New remote > S3 > Cloudflare > enter endpoint, access key, secret key
# 3. Sync:
rclone sync r2:your-bucket-name ./backups/$(date +%Y-%m-%dT%H-%M-%S)/r2-images/ --progress
```

**Option B — AWS CLI**
```bash
AWS_ACCESS_KEY_ID=<R2_ACCESS_KEY_ID> \
AWS_SECRET_ACCESS_KEY=<R2_SECRET_ACCESS_KEY> \
aws s3 sync s3://your-bucket-name ./backups/$(date +%Y-%m-%dT%H-%M-%S)/r2-images/ \
    --endpoint-url https://<account-id>.r2.cloudflarestorage.com
```

Both commands should be run with credentials supplied via environment variables, never hardcoded. The backup directory should match the MongoDB backup timestamp so the two can be correlated during a restore.

---

## 2B. R2 Security Fix — Verification

### Validation logic tests (12/12 PASS)

Tested against the actual `upload_image_secure` magic-bytes and size-check logic:

| Test | Result |
|---|---|
| T1: JPEG magic bytes accepted | PASS |
| T2: PNG magic bytes accepted | PASS |
| T3: WebP magic bytes accepted | PASS |
| T4: Random bytes rejected | PASS |
| T5: Truncated header rejected | PASS |
| T6: PDF header rejected | PASS |
| T7: EXE/MZ header rejected | PASS |
| T8: Plain text rejected | PASS |
| T9: >10 MB rejected by size check | PASS |
| T10: 10 MB exactly passes | PASS |
| T11: AVIF ftyp magic accepted | PASS |
| T12: GIF89a magic accepted | PASS |

### Template verification

- `WORKER_UPLOAD_SECRET` and `WORKER_UPLOAD_URL` confirmed absent from all template output (`grep` returns zero results)
- `_R2_UPLOAD_URL` hardwired to `url_for('admin.upload_image_secure')` in template
- `_buildFetchOpts` always appends CSRF token; no Bearer header path remains
- Three `render_template` calls in `admin.py` confirmed cleaned of `worker_secret=` and `worker_url=` kwargs

### Cloudflare Worker status

The Worker (`cloudflare-worker/worker.js`) had two paths:
1. **File upload (multipart)** — replaced by `/admin/upload_image_secure`
2. **URL fetch (JSON)** — handled by `cloudinary_import.py` on the Flask server (never went through the Worker in production)

**The Worker is not used by any server-side or browser-side code after this fix.** It may be deactivated.

### Production deployment sequence

**Prerequisites:** no production changes should be made without backing up first.

```
Step 1 — Backup (read-only, safe to run now)
  python scripts/backup_full.py --confirm-production

Step 2 — Deploy the code change
  git push origin main
  fly deploy
  # (or however you deploy — do NOT deploy yet)

Step 3 — Verify deployment
  curl -s https://barnatoremeldpharm.com/admin/product/new
  # Page should load; check DevTools > Sources — no WORKER_SECRET constant

Step 4 — Rotate WORKER_UPLOAD_SECRET
  fly secrets unset WORKER_UPLOAD_SECRET WORKER_UPLOAD_URL
  # App restarts; confirm healthy

Step 5 — Update / deactivate the Cloudflare Worker
  Cloudflare dashboard → Workers & Pages → upload worker
  Either: update UPLOAD_SECRET binding to new value (if keeping Worker)
  Or:     deactivate / delete the Worker route

Step 6 — Smoke-test image upload
  Admin → new product → upload a test image
  Verify: image appears, URL is r2.dev/products/<uuid>.jpg
  Verify: DevTools → Network → no request to Cloudflare Worker URL

Step 7 — Rollback plan (if Step 2 breaks something)
  fly deploy --image <previous-image-tag>
  Revert: git revert HEAD, deploy again
  WORKER_UPLOAD_SECRET is already rotated by Step 4 — do NOT re-add it
```

---

## 3. Catalogue Statistics

### 3.1 Script status

`scripts/catalogue_stats.py` was updated in Phase 2B to add brand distribution. The script is confirmed read-only (only `db.products.find({})` and `client.close()` — zero write operations). It requires the production `MONGO_URI` to run. Run it and paste the output into `docs/catalogue_health_report.md`.

**To run and populate `docs/catalogue_health_report.md`:**
```bash
python scripts/catalogue_stats.py --confirm-production
# Paste output into docs/catalogue_health_report.md

# For full machine-readable data:
python scripts/catalogue_stats.py --confirm-production --json-only > docs/catalogue_stats.json
```

### 3.2 What the report covers

After running, `docs/catalogue_health_report.md` will show:
- Total active / soft-deleted products
- Variant structure breakdown (no variants / 1 group / multiple groups)
- Content completeness (missing description, how_to_use, key_ingredients)
- Image coverage (no image, only one image)
- SKU health (missing, duplicate, sample values)
- Price health (zero/null price, variant outliers >20%)
- Category health (stale category strings)
- **Brand distribution** — top 20 brands by product count *(new in Phase 2B)*
- Category distribution — all top-level categories
- Subcategory distribution — top 20 category/subcategory pairs

---

## 4. Documentation ZIP

**File:** `Meld_Pharm_Catalogue_Review.zip`

| File in ZIP | Actual path | Status |
|---|---|---|
| `redesign_reference.md` | `docs/redesign_reference.md` | Exists, clean of credentials |
| `variant_system.md` | `docs/variant_system.md` | Exists, clean |
| `phase2_report.md` | `docs/phase2_report.md` | Exists, clean |
| `catalogue_health_report.md` | `docs/catalogue_health_report.md` | Exists (placeholder; fill after running stats script) |

The files `redesign_reference.md` and `phase2_report.md` mention `WORKER_UPLOAD_SECRET` by name in security-finding notes — these are documentation references, not actual credential values.

---

## 4B. Storefront Variant Consistency Fix

### Bugs found

**Bug 1 (HIGH) — Sticky bar thumbnail not updated on variant selection**
The `.spb-thumb` `<img>` in `#sticky-product-bar` was static HTML rendered by Jinja2. When a customer selected a different variant (e.g. 400 ml), the main gallery and prices updated correctly but the sticky bar thumbnail continued showing the first product image (200 ml).

**Bug 2 (MEDIUM) — Sticky bar variant name not shown**
The sticky bar `.spb-name` element always showed `product.name` with no variant size suffix, even after a variant was selected.

**Bug 3 (MEDIUM) — `spb-has-discount` class was static**
The CSS class controlling the sticky bar's discount layout was set once at server render time (`{% if product.discount_price %}`). When a variant with a discount was selected on a product whose base price has no discount, the class never toggled, breaking the CSS layout for prices.

**Bug 4 (MEDIUM) — Initial page load: sticky bar not synced to auto-selected variant**
The variant IIFE runs before the sticky bar IIFE. The variant IIFE calls `window._spbSyncPrice()` during auto-selection of the first variant, but `_spbSyncPrice` is not yet defined (it's defined later in the sticky bar IIFE). So on page load, the sticky bar always showed the server-rendered product price — not the auto-selected variant's price. This meant variant discount prices were invisible on page load, even though they would appear after the user clicked a different variant.

### Fix applied (`templates/product_detail.html`)

| Location | Change |
|---|---|
| `applyVariant` (line ~1664) | Added `_spbSyncImage(spbImg)` and `_spbSyncVariantName(v)` calls after gallery swap |
| Sticky bar IIFE — `_spbSyncPrice` (line ~1974) | Added `bar.classList.toggle('spb-has-discount', !!(discount && …))` to toggle discount class dynamically |
| Sticky bar IIFE — after `_spbSyncPrice` | Added `window._spbSyncImage(url)` — updates `.spb-thumb src` |
| Sticky bar IIFE — after `_spbSyncImage` | Added `window._spbSyncVariantName(v)` — appends variant attributes to `.spb-name` |
| Sticky bar IIFE — end | Added initial-sync IIFE that re-calls `_spbSyncPrice`, `_spbSyncImage`, `_spbSyncVariantName` for the already-auto-selected variant, now that all functions are defined |

### Discount display investigation

Variant `discount_price` values **are** stored in MongoDB and **are** serialised into the page's `product-variants-json` script tag. The JS at `applyVariant` reads them directly: `let discount = v ? (v.discount_price || null) : BASE_DISCOUNT`. Discounts were not "missing" from the data — they were missing from the sticky bar on initial load due to Bug 4 above. The fix resolves all four issues atomically.

---

## 5. AI-Assisted Catalogue Improvement Architecture

### 5.1 Goal

Enable an external AI pipeline (or manual editor) to propose improved content for products, with field-level review, approval, and rollback — without modifying the live product record until approved, and without exposing commercial fields (price, stock, SKU) to the AI path.

### 5.2 Data model — `product_revisions` collection

```json
{
  "_id": ObjectId,
  "product_id": ObjectId,          // ref to products._id
  "batch_id": "string",            // groups revisions from one AI run
  "status": "pending|approved|rejected|partial",
  "source": "ai|manual",
  "created_at": ISODate,
  "reviewed_at": ISODate,
  "reviewed_by": "string",         // admin username

  "fields": {
    "description": {
      "original": "...",
      "proposed": "...",
      "status": "pending|approved|rejected",  // per-field
      "reviewed_at": ISODate
    },
    "how_to_use":     { ... },
    "key_ingredients": { ... },
    "name":           { ... },
    "meta_title":     { ... },
    "meta_description": { ... }
  },

  // AI provenance (optional)
  "ai_model": "gemini-2.5-flash",
  "ai_prompt_hash": "sha256:...",
  "ai_tokens_used": 1240
}
```

**Locked fields** (never included in `fields`, always rejected if submitted):
`price`, `discount_price`, `in_stock`, `sku`, `offer_name`, `discount_start`, `discount_end`, `is_deleted`.

**Batch progress record** (separate `revision_batches` collection or embedded in a batch doc):
```json
{
  "_id": "batch-id",
  "total": 150,
  "completed": 72,       // products where revision was created
  "pending_review": 15,
  "approved": 55,
  "rejected": 2,
  "created_at": ISODate,
  "last_updated": ISODate
}
```

### 5.3 Flask API endpoints

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/admin/api/products/export` | Export products (paginated, by category/brand/filter) with `_id` identifiers. Query params: `category`, `brand`, `limit`, `skip`, `fields` (comma-separated field names). Returns `{products: [...], total: N}`. |
| `POST` | `/admin/api/revisions` | Submit one or more proposed revisions. Body: `{product_id, batch_id, source, fields: {field_name: proposed_value}}`. Locked fields are stripped server-side before storing. Returns `{revision_id}`. |
| `GET` | `/admin/api/revisions` | List revisions. Query params: `status` (pending/approved/rejected), `batch_id`, `product_id`. Returns paginated list. |
| `POST` | `/admin/api/revisions/<id>/review` | Approve or reject individual fields. Body: `{fields: {field_name: "approved"|"rejected"}}`. Writes approved fields back to the product doc with `updated_at`. |
| `GET` | `/admin/api/revisions/<id>/diff` | Return field-level diff (original vs proposed) for a single revision. |
| `POST` | `/admin/api/revisions/<id>/restore` | Restore the product's fields to the values captured in `fields[*].original` at revision creation time. |

All routes: `@login_required`, `@admin_required`, JSON responses.

### 5.4 How an external AI pipeline calls these endpoints

```
1. GET /admin/api/products/export?category=dermokozmetik&limit=50&skip=0
   → {products: [{_id, name, description, how_to_use, ...}], total: 320}

2. For each product, generate improved content (AI call or manual edit).

3. POST /admin/api/revisions
   Body: {
     "product_id": "6650abc...",
     "batch_id": "ai-run-2026-12-13",
     "source": "ai",
     "fields": {
       "description": "Improved text...",
       "how_to_use": "Apply morning and evening..."
     }
   }
   → {"revision_id": "6650def..."}

4. Advance cursor (skip += 50) and repeat until all products covered.
   Resume safely: check batch progress, skip products already with a revision in this batch.

5. Admin reviews via /admin/api/revisions?status=pending&batch_id=ai-run-2026-12-13
   POST /admin/api/revisions/<id>/review
   Body: {"fields": {"description": "approved", "how_to_use": "rejected"}}
   → Approved fields written to product, revision status updated.
```

The pipeline uses the same session cookie auth as the admin UI (or a dedicated service account token if added later). No new auth mechanism is required for internal use.

### 5.5 Integration with the existing product form

- The existing `GET /admin/product/edit/<id>` renders the product form unchanged.
- A new sidebar panel in the form (Phase 3+) can show pending revisions for that product, linking to the per-field diff.
- Approved revisions are already written to the product doc, so the form always shows current approved values.
- No form logic or save path changes are needed — revisions are a parallel track, not a replacement.

### 5.6 Resumability and batch progress

Before starting a batch run, the pipeline queries `revision_batches` to find the last completed position. Products that already have a revision in the batch are skipped (checked via `GET /admin/api/revisions?product_id=...&batch_id=...`). This makes runs idempotent: a failed or interrupted run restarts from where it stopped without duplicating work.

---

## 6. Files Modified in Phase 2B

| File | Change |
|---|---|
| `routes/admin.py` | Added `upload_image_secure` route; removed `worker_url` / `worker_secret` from all `render_template` calls |
| `templates/admin/product_form.html` | Removed `_WORKER_URL`, `_WORKER_SECRET`, `_USE_WORKER` JS constants; wired `_R2_UPLOAD_URL` to new secure route; `_buildFetchOpts` now always sends CSRF token |
| `templates/product_detail.html` | Fixed 4 variant sticky-bar bugs: thumbnail sync, variant name label, `spb-has-discount` toggle, initial-load sync |
| `scripts/catalogue_stats.py` | Added brand distribution (counter, stats dict entry, human-readable output section) |

---

## 7. New Files Created in Phase 2B

| File | Description |
|---|---|
| `docs/r2_security_fix.md` | Full write-up of the credential exposure: what it was, what changed, Worker status, credential rotation steps |
| `docs/catalogue_health_report.md` | Placeholder for catalogue stats output; fill after running `catalogue_stats.py` |
| `docs/phase2b_report.md` | This report |
| `scripts/test_backup_restore.py` | Synthetic backup/restore test for `backup_full.py` against `meldpharm_test` DB |
| `docs/media_management_requirements.md` | 14 media management requirements with current-structure analysis and schema addition notes |
| `Meld_Pharm_Catalogue_Review.zip` | ZIP of six docs for external review |

---

## 8. Remaining Risks and Production Actions Required

The following must be completed before the product editor redesign (Phase 3) begins:

| Priority | Action | Owner |
|---|---|---|
| **CRITICAL** | Rotate `WORKER_UPLOAD_SECRET` — old value was browser-visible to any admin | Dev |
| **HIGH** | `fly secrets unset WORKER_UPLOAD_SECRET WORKER_UPLOAD_URL` and redeploy | Dev |
| **HIGH** | Deactivate or delete the Cloudflare Worker if no longer used | Dev |
| **MEDIUM** | Run `scripts/test_backup_restore.py` and verify all 10 assertions PASS | Dev |
| **MEDIUM** | Run `scripts/catalogue_stats.py --confirm-production` and populate `docs/catalogue_health_report.md` | Dev |
| **LOW** | Update `Meld_Pharm_Catalogue_Review.zip` once catalogue_health_report.md is populated | Dev |
| **LOW** | Add `--output-md` flag to `catalogue_stats.py` to write Markdown directly (optional convenience) | Dev |

No code in Phase 2B touches the production database, deploys anything, or rotates any credential. All production actions in this table are intentionally left for the developer to execute with appropriate access.

---

*No credentials, secrets, customer data, or database dumps in this file.*
