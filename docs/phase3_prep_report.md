# Phase 3 Preparation Report

> Generated: 2026-12-13
> Status: preparation complete — no production changes made

---

## 1. Backup Restoration Test — 37/37 PASS

### What was tested

A new test script (`scripts/test_backup_restore_full.py`) creates 6 synthetic source
documents in an isolated MongoDB database (`meldpharm_source` on `127.0.0.1:37017`),
exports them using `backup_full.py`, restores them into a second isolated database
(`meldpharm_restore`), and compares every field.

Both databases are on a local `mongod` instance with no network access and no
credentials. Both are dropped after the test completes.

### Documents tested

| # | Type | Variants |
|---|---|---|
| 1 | Simple product, no variants | — |
| 2 | Volume variant product (200ml / 400ml) | 2 |
| 3 | Color variant product (Red / Blue; Blue out-of-stock) | 2 |
| 4 | Soft-deleted product | — |
| 5 | Discounted product with `discount_from` / `discount_until` date window | — |
| 6 | Minimal product (null SKU, null brand, empty images) | — |

### Assertions

| Range | What was checked | Result |
|---|---|---|
| C1–C4 | Counts: total, active (5), deleted (1), restored | 4/4 PASS |
| C5–C6 | Type fidelity: `_id` as `ObjectId`, `created_at` as `datetime` | 2/2 PASS |
| C7 | Zero field differences across all 6 documents (ms-precision comparison) | 1/1 PASS |
| C8–C20 | Variant IDs stable; prices, discount_prices, SKUs, barcodes, in_stock, image order per variant; `variant_name` | 13/13 PASS |
| C21–C24 | Color variants: `in_stock=False` for Blue, `color_hex`, `None` barcode | 4/4 PASS |
| C25–C27 | Deleted product: restored, `is_deleted=True`, `deleted_at` is `datetime` | 3/3 PASS |
| C28–C31 | Discount dates: `discount_from`/`discount_until` are `datetime`, `offer_status` preserved, year correct | 4/4 PASS |
| C32–C34 | Minimal product: `None` SKU, `None` brand, empty `images[]` round-trip | 3/3 PASS |
| C35–C36 | Product-level image order, barcode | 2/2 PASS |
| C37 | Source DB unchanged after export | 1/1 PASS |

**Total: 37/37 PASS**

### One note on datetime precision

MongoDB BSON Date stores millisecond precision. Python `datetime.now()` has
microsecond precision. The test normalises both sides to millisecond precision
before comparison. This is a known, correct behaviour: backup timestamps are
faithful to milliseconds, which is the MongoDB-native precision.

### Previous test results (original test_backup_restore.py — 12/12 PASS)

The original 12-assertion test verified export file structure and JSON validity
but did not perform an actual restore into a second database. That gap is now
closed by the new test above.

---

## 2. Catalogue Statistics Availability

### No dedicated read-only connection exists

The application uses a single `MONGO_URI` environment variable (set in `app.py`
line 55). There is no separate read-only user, replica set secondary, or
connection string in the codebase.

### Simplest safe method to obtain statistics

The `catalogue_stats.py` script performs only read operations (`find`, `count_documents`,
`distinct`). It does not write to or modify any collection. It was reviewed and
confirmed read-only before Phase 2B.

**To run it**, open a terminal with your production `MONGO_URI` available in the
environment:

```bash
MONGO_URI="<your production URI>" python scripts/catalogue_stats.py --confirm-production
```

Or if `MONGO_URI` is already set in your shell environment or a local `.env` file:

```bash
python scripts/catalogue_stats.py --confirm-production
```

The `--confirm-production` flag is a safety gate that prompts you to type `yes`
before connecting. The script prints statistics to stdout without logging the
connection string.

The output goes into `docs/catalogue_health_report.md`. Brand distribution is
not truncated (the top-20 limit was removed in the Phase 2B update).

### Configuring a dedicated read-only reporting user (optional)

If you want a credential that can only read:

1. Connect to your MongoDB Atlas (or self-hosted) cluster with an admin account.
2. Create a new database user with the built-in `read` role on the `meldpharm`
   database (Atlas: Database Access → Add New Database User → role: "Read Only").
3. Set that user's connection string as `MONGO_URI_READONLY` in your environment.
4. Update `catalogue_stats.py` to prefer `MONGO_URI_READONLY` over `MONGO_URI`.

This is optional. The existing script is safe to run with the full `MONGO_URI`
because it performs no writes.

---

## 3. Variant Architecture Proposal

See `docs/variant_architecture_proposal.md` for the full proposal.

### Summary

The existing document structure already supports permanent variant IDs — the `id`
field in each variant subdocument is a string set at creation. The proposal adds:

- **Per-variant `barcode`** (new optional field, not currently stored per variant)
- **Explicit product-level display derivation rules** (lowest in-stock variant price;
  no longer implicit)
- **Route-level field ownership** so description edits cannot overwrite commercial
  fields and vice versa
- **Uniqueness enforcement** at the application level (pre-save check, no index needed)

**No migration is required.** New optional fields are written only when a product is
saved through the new editor. Existing documents continue to work without change.

### Key answers to the stated requirements

| Requirement | Answer |
|---|---|
| Variant IDs stable when labels change | Yes — `id` is never touched after creation |
| Each combination: own price, discount, SKU, barcode, stock, gallery | Yes — all these fields are already per-variant (barcode added as new optional) |
| Product display values derived by documented rules | Yes — documented in Section 2b of the proposal |
| Existing product and variant IDs preserved | Yes — no ID regeneration on save |
| Existing cart references remain valid | Yes — cart stores `variant_id` string, unchanged |
| Order snapshots unchanged | Yes — proposal adds no logic that modifies stored order docs |
| Gallery order preserved | Yes — `images[]` array order is the canonical order; no sorting on save |
| Description edit never overwrites commercial data | Yes — route-level field ownership table in proposal Section 4 |
| New optional fields survive unrelated edits | Yes — `$set` with explicit field list, not full document replace |

---

## 4. Media Management Requirements Update

`docs/media_management_requirements.md` has been updated. The change is to
requirement **M5** (apply gallery order across variants).

### Previous M5

"Copy order to all variants" — described as replacing each variant's images with
the product gallery images in the same order.

### Updated M5

**Shared assets only, non-destructive.** The operation:

- Reorders shared assets (URLs present in both source and target variant) across
  the user-selected set of target variants to match the source order.
- **Never** replaces or moves a variant's main image (`images[0]`).
- **Never** touches exclusive assets (images belonging to only one variant).
- After the operation each variant's gallery order is independent; no permanent link
  is created between variants.
- Removing an image from one variant never deletes the R2 asset if the same URL
  appears in another variant's gallery.

The worked example (source `[A,B,C,D]`, target `[E,B,A,D,F]`, result `[E,B,A,D,F]`)
is documented in the requirements file.

---

## 5. Security Transition — Remaining Production Actions

See `docs/security_transition_notes.md` for full detail.

### Credential that must be invalidated at Cloudflare

The credential is `UPLOAD_SECRET` as configured in the **Cloudflare Worker's own
Variables and Secrets** (not on Fly.io). This is the Bearer token the Worker
validates on every upload request.

### Why removing the Fly.io variable alone is not sufficient

Removing `WORKER_UPLOAD_SECRET` from Fly.io stops the Flask app from sending the
value. It does not change what the Cloudflare Worker accepts. Anyone who captured
the value from browser DevTools during the exposure window can still use it to
upload directly to the Worker, bypassing all server-side validation.

**Both steps are required:**
1. `fly secrets unset WORKER_UPLOAD_SECRET WORKER_UPLOAD_URL` (stops new code using it)
2. Change or delete `UPLOAD_SECRET` inside the Cloudflare Worker (invalidates the token)

### Rollback does not reintroduce the credential

If `WORKER_UPLOAD_SECRET` has been unset on Fly.io before a code rollback, the old
template renders `_WORKER_SECRET = ""` and `_USE_WORKER = false`. Uploads fall back
to the existing `/upload-image` server route. No credential is exposed.

**Condition:** this guarantee holds only if the Fly.io secret is unset before the
rollback, not after.

### Status

No deployment has been made. No credentials have been rotated. No Worker changes
have been made. All changes are in the development branch only.

---

## 6. Files Created / Updated This Phase

| File | Description |
|---|---|
| `scripts/test_backup_restore_full.py` | Full restoration test: 6 synthetic docs, export, restore, 37-assertion field comparison |
| `docs/variant_architecture_proposal.md` | Backward-compatible permanent-ID variant architecture proposal |
| `docs/media_management_requirements.md` | Updated M5 (shared asset reordering, non-destructive) |
| `docs/security_transition_notes.md` | Credential identity, Fly.io vs. Cloudflare distinction, rollback guarantee |
| `docs/phase3_prep_report.md` | This report |

### Not yet complete

| Item | Blocked on |
|---|---|
| `docs/catalogue_health_report.md` | User runs `catalogue_stats.py` with production `MONGO_URI` |
| Production security transition | Explicit approval before any credential rotation or deployment |

---

*No production data was modified. No credentials were rotated. No deployments were made.*
