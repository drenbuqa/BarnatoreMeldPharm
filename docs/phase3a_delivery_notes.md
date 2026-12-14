# Phase 3A — Product Editor V2: Delivery Notes

**Branch:** `feature/new-product-editor`
**Date:** 2026-12-13
**Status:** Implementation complete (dev route). Not deployed to production.

---

## What was built

### New files
| File | Purpose |
|------|---------|
| `templates/admin/product_editor_v2.html` | 7-section editor template |
| `static/css/segments/product-editor.css` | Editor-specific styles |
| `static/js/product-editor.js` | Full client-side editor (PEditor module) |
| `scripts/fixtures/editor_v2_fixtures.py` | 7 test fixtures A–G |
| `docs/phase3a_delivery_notes.md` | This file |

### Modified files
| File | What changed |
|------|-------------|
| `routes/admin.py` | Added 4 new dev routes + secure upload (Phase 2B) |

---

## Accessing the new editor

```
# Create new product (dev route)
/admin/product/new-v2

# Edit existing product (dev route)
/admin/product/edit-v2/<product_id>
```

The original editor is still at `/admin/product/new` and `/admin/product/edit/<id>`.

---

## Editor sections

1. **Informacionet bazë** — name, brand combobox, category/subcategory selectors, variant toggle, SKU/barcode/size (simple products)
2. **Përmbajtja** — Quill 1.3.7 rich text for description, how_to_use, key_ingredients
3. **Media dhe galeria** — drag/drop upload, URL import, thumbnail grid with SortableJS, per-variant gallery tabs, shared asset reorder (M5 rules)
4. **Variantet** — option groups + cartesian variant panels; each variant has price, SKU, barcode, in_stock, its own gallery
5. **Çmimet dhe stoku** — simple product price, discount price with date range, in_stock toggle
6. **Karakteristikat** — Bestseller, Pharmacist Choice, Featured toggles
7. **Publikimi (sidebar)** — status, ID, variant group, save button, links to live page and legacy editor

---

## Save API

`POST /admin/product/save-v2` (new product)
`POST /admin/product/save-v2/<product_id>` (edit)

Payload JSON with `scope: 'full'` (default). Field-scoped saves also supported:
- `scope: 'media'` — only images, image_url
- `scope: 'content'` — only text fields
- `scope: 'commercial'` — only pricing, stock, SKU
- `scope: 'variants'` — only option_groups, variants

**Variant ID preservation:** Clients send variant objects with explicit `id` fields (UUID strings). The server preserves them directly — it no longer runs `_parse_option_groups`, so whitespace differences in attribute values cannot corrupt existing variant IDs.

---

## Test fixtures

```bash
# Start isolated mongod (never use production URI)
mongod --port 37017 --dbpath /tmp/mongo-test-37017

# Insert all 7 fixtures
python3 scripts/fixtures/editor_v2_fixtures.py --insert

# List fixture IDs
python3 scripts/fixtures/editor_v2_fixtures.py --list

# Drop fixtures
python3 scripts/fixtures/editor_v2_fixtures.py --drop
```

| Fixture | Scenario |
|---------|----------|
| A | Simple product, no images |
| B | Simple product, 2 images, discount with date range |
| C | Multi-variant 2×2=4 combos (one out-of-stock) |
| D | Per-variant images, pharmacist choice, variant group |
| E | Out-of-stock simple product |
| F | Soft-deleted product |
| G | Stress: 3×3=9 variants |

---

## Browser keyboard shortcut

`Ctrl+S` / `Cmd+S` triggers save from anywhere in the editor.

---

## Known limitations (dev phase)

- Screenshots not yet taken (dev server not started in this session — requires the user to `flask run` locally).
- Mobile viewport: sidebar collapses to top on screens < 1024 px; only the publish card is shown. Full mobile review pending.
- No colour-swatch picker for `color_hex` on variants (plain text input only).
- Variant name (`variant_name`) is not yet exposed as a field in the variant body panel.
- No "Confirm unsaved changes?" modal on tab close beyond the native browser `beforeunload` handler.
- Shared asset reorder copy (M5) copies gallery ordering only — it does not upload or move R2 objects.

---

## Constraints respected

- Editor is at a separate dev route. Production editor untouched.
- No production database writes.
- No R2 object deletions.
- No production migrations.
- No AI-generated content features.
- Existing admin CSS variables and sidebar layout preserved.
