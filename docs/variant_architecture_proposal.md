# Variant Architecture Proposal — Permanent Variant IDs

## Summary

The current variant system already stores variants as subdocuments with string `id`
fields (e.g. `"v-200"`, `"v-red"`). This proposal describes a backward-compatible
path that makes those IDs permanent, adds per-variant commercial fields, and derives
product-level display values by explicit rules — without migrating or touching
production data until a deliberate migration step.

---

## 1. What exists today

```json
{
  "_id": ObjectId("…"),
  "name": "Moisturiser",
  "price": 14.99,
  "discount_price": 11.99,
  "sku": "MOIST-001",
  "in_stock": true,
  "option_groups": [
    { "id": "size", "name": "Madhësia", "type": "volume", "options": ["200ml", "400ml"] }
  ],
  "variants": [
    {
      "id": "v-200",
      "attributes": { "size": "200ml" },
      "price": 14.99,
      "discount_price": 11.99,
      "sku": "MOIST-001-200",
      "in_stock": true,
      "image_url": "…",
      "images": ["…", "…"]
    }
  ]
}
```

**What is already stable:**
- Variant `id` is a string set at creation; nothing regenerates it on save.
- Each variant already carries `price`, `discount_price`, `sku`, `in_stock`, `images`.

**What is missing or implicit:**
- `barcode` per variant (only at product level today).
- Explicit rule for which variant price to surface as the product-level display price.
- `stable_id` guarantee: the `id` field has no enforced uniqueness constraint.
- Per-variant `stock_quantity` (future, not today).
- Cart and order records reference variant `id` by string.

---

## 2. Proposed additions (new optional fields only)

All additions are optional. Documents without them continue to work exactly as today.
No existing field is renamed or removed.

### 2a. Per-variant new fields

```json
{
  "id": "v-200",
  "attributes": { "size": "200ml" },
  "price": 14.99,
  "discount_price": 11.99,
  "sku": "MOIST-001-200",
  "barcode": "1234567890200",        ← new optional
  "in_stock": true,
  "stock_quantity": null,            ← new optional (null = use in_stock boolean)
  "color_hex": null,
  "variant_name": "Moisturiser 200ml",
  "image_url": "…",
  "images": ["…", "…"]
}
```

### 2b. Product-level display derivation rules

These rules are evaluated at read time by the template/JS. They are not stored.

| Display field | Derivation rule |
|---|---|
| Displayed price | Lowest `price` among variants where `in_stock == true`; falls back to product `price` if no variants or all out-of-stock |
| Displayed discount price | `discount_price` of the variant that owns the displayed price; null if none |
| Displayed SKU | SKU of the first in-stock variant; falls back to product `sku` |
| In-stock label | true if any variant has `in_stock == true`; false otherwise |

The product-level `price`, `discount_price`, `sku` fields remain in the document
as the authoritative fallback for products without variants and as the base for
the "from …" display pattern. They are never overwritten by variant data.

### 2c. Uniqueness enforcement (application level)

Before inserting or updating a variant, the route checks:
```python
ids = [v["id"] for v in product.get("variants", [])]
assert len(ids) == len(set(ids)), "Variant IDs must be unique within a product"
```

No MongoDB unique index is needed on a subdocument array field.

---

## 3. Stability guarantees

### Variant ID stability when labels change

The variant `id` is generated once at creation (`uuid4()` hex or a slug like
`"v-200"`) and is never touched by label edits. The admin form sends the existing
`id` back as a hidden field. The route rejects any update that changes a variant's
`id`.

```python
# In the update route — existing variant update path
existing_ids = {v["id"] for v in product["variants"]}
for v in incoming_variants:
    if v.get("id") and v["id"] not in existing_ids:
        abort(400, "Cannot change an existing variant ID")
```

### Cart reference validity

Cart items store `variant_id` (the string `id`). Because IDs are never changed or
regenerated, existing cart items remain valid after a label rename, price change, or
image update.

### Historical order snapshot validity

Order documents store a snapshot of the variant at purchase time. This proposal adds
no logic that retroactively modifies stored snapshots.

### Gallery order stability

`images` is an ordered array in the MongoDB document. The edit route re-saves the
array in the order the client sends it. It does not sort or re-index on save.

---

## 4. Separation of concerns: descriptions vs. commercial data

A common failure mode is an edit route that serialises the full product form,
including embedded variant prices, every time any field is saved.

The fix is to split the update into discrete operations:

| Operation | Fields touched | Fields NOT touched |
|---|---|---|
| Save description | `name`, `description`, `how_to_use`, `key_ingredients`, `category`, `subcategory`, `brand` | All variant fields, `price`, `discount_price`, `sku`, `barcode`, `in_stock` |
| Save commercial | `price`, `discount_price`, `sku`, `barcode`, `in_stock` | Description, variant images |
| Save variant commercial | `variants[i].price`, `.discount_price`, `.sku`, `.barcode`, `.in_stock` | Variant `id`, attributes, images |
| Save variant images | `variants[i].images`, `.image_url` | All commercial fields |
| Reorder gallery | `variants[i].images` order | Everything else |

This can be implemented with separate POST routes or with a `fields` parameter that
names which top-level keys the route is allowed to update.

---

## 5. Incremental introduction — no migration required

The additions in Section 2 are all optional fields. The existing MongoDB documents
do not need to be changed before the new editor ships.

**Day 1 — new editor ships:**
- New optional fields (`barcode`, `stock_quantity`) are written only when the admin
  saves a product through the new editor.
- Products not yet edited remain exactly as they are. The template/JS display logic
  handles both shapes.
- Cart and order logic is unchanged.

**Later — optional back-fill:**
- A one-time script can add `barcode: null` and `stock_quantity: null` to existing
  variants so the schema is uniform. This is cosmetic and can be deferred indefinitely.

**No production data is modified by this proposal.**

---

## 6. Fields that must survive unrelated edits — enforcement matrix

| Field | Owned by route | Protected against |
|---|---|---|
| `variants[].id` | Creation route only | Any subsequent edit |
| `variants[].price` | Commercial route | Description save |
| `variants[].discount_price` | Commercial route | Description save |
| `variants[].sku` | Commercial route | Description save, image save |
| `variants[].barcode` | Commercial route | Description save, image save |
| `variants[].images` | Image route | Commercial save, description save |
| `variants[].in_stock` | Stock route | Description save |
| `product.price` | Commercial route | Description save |
| `order snapshots` | Immutable after creation | Everything |

The route that owns a field is the only route allowed to write it. All other routes
use `$set` with an explicit field list, never replace the full document.

---

## 7. What this proposal does NOT change

- No UI redesign (that is a separate phase).
- No new categories.
- No AI-assisted fields.
- No production data modifications.
- No breaking changes to the MongoDB document schema.
- No changes to cart or order route logic (reading `variant_id` already works).
