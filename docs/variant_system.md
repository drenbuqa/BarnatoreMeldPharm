# Variant System Documentation

**Scope:** `routes/admin.py` → `_parse_option_groups`, `_build_product_data`; `models/product.py`

---

## 1. Option Group JSON Payload Structure

The form serialises option groups as a JSON array stored in the hidden field `option_groups_json`.

```json
[
  {
    "name": "Vëllimi",
    "type": "volume",
    "values": [
      {
        "value": "50ml",
        "price": 12.50,
        "discount_price": null,
        "images": ["https://..."],
        "image_url": null,
        "in_stock": true,
        "color_hex": null,
        "variant_name": null,
        "sku": "EUC-50"
      }
    ]
  },
  {
    "name": "Ngjyra",
    "type": "color",
    "values": [
      {
        "value": "Beige",
        "price": null,
        "discount_price": null,
        "images": [],
        "image_url": null,
        "in_stock": true,
        "color_hex": "#F5E6C8",
        "variant_name": null,
        "sku": null
      }
    ]
  }
]
```

**Supported `type` values:** `volume`, `size`, `color`. The type controls how the value is rendered in the storefront (colour swatch vs text pill).

---

## 2. How `_parse_option_groups` Builds the `variants` Array

The function takes the raw JSON string from the form and an optional `existing_variants` list (the variants already in the database for this product).

### Algorithm

1. **Parse JSON** — deserialises `option_groups_json`; returns empty lists on parse error.
2. **Filter groups** — skips groups with no values; groups with values form the Cartesian product dimensions.
3. **Build `existing_id_map`** — maps `tuple(sorted(attributes.items()))` → `variant_id`. This is the key mechanism for ID stability across saves.
4. **Cartesian product** — `itertools.product(*value_lists)` generates every combination of one value from each group.
5. **For each combo:**
   - `attributes`: `{group_name: value_string}` for each group.
   - `price` / `discount_price`: taken from the **first** group value in the combo that has one (not necessarily group 0 — the first non-null wins across groups). If no price is set at all, `price` is `None`.
   - `images` / `image_url`: taken from the **first** group value in the combo that has images (prefers `images[]` array over `image_url`). **Other group values' images are silently ignored.**
   - `color_hex`: taken from the first value whose group has `type == "color"`.
   - `variant_name` / `sku`: taken from the first value in the combo that has one.
   - `in_stock`: `True` only if **all** values in the combo have `in_stock` truthy.
   - `id`: looked up from `existing_id_map` by attribute combo key; if not found, a new UUID4 is generated. **This preserves variant IDs when attribute values are unchanged.**
   - `dimension_types`: a dict of `{group_name: type}` stored on every variant for storefront rendering.

6. **`base_price` / `base_discount`**: the price/discount of the **first** variant with a non-null price. These become the product-level `price` and `discount_price` fields when they are `None` in `_build_product_data`.

---

## 3. What Happens to Cart Items When a Variant Attribute Value Is Renamed

Cart items reference a variant by its `variant_id` string. That ID is stable as long as the attribute **key** (group name) and **value** string are unchanged.

If an attribute value is renamed (e.g., `"50ml"` → `"50 ml"`), the combo key changes, so `existing_id_map` will not find the old entry, and **a new UUID4 is generated**. The old `variant_id` becomes orphaned:

- Existing cart items that reference the old `variant_id` will not match any variant in `Product.get_variant_by_id`. The cart will fall back to product-level price, and the variant's stock state cannot be checked.
- Orders already placed are unaffected (they store a snapshot of the variant at order time).
- **There is no migration or redirect for old cart links.**

---

## 4. What Happens When the First Option Group Is Removed or Reordered

### Group removed
If a group is removed entirely, all variants that included a value from that group lose the corresponding attribute key. When the product is saved, the combo key changes for every variant, so **all variant IDs are regenerated**. All existing cart links break.

### Group reordered
Group order does not affect the `attributes` dict (which uses group name as key) or the combo key (which is `sorted(attributes.items())`). Reordering groups is **safe** — IDs are preserved.

---

## 5. Which Fields Are Preserved vs. Regenerated on Each Save

| Field | Preserved | Condition |
|---|---|---|
| `id` (variant UUID) | Yes | Only if attribute key+value combo is unchanged |
| `attributes` | Regenerated | From form submission |
| `price` | Regenerated | From form submission |
| `discount_price` | Regenerated | From form submission |
| `image_url` / `images` | Regenerated | From form submission |
| `in_stock` | Regenerated | From form submission |
| `color_hex` | Regenerated | From form submission |
| `variant_name` | Regenerated | From form submission |
| `sku` | Regenerated | From form submission |
| `dimension_types` | Regenerated | From form submission |

**No variant field other than `id` survives a save.** Any field not in the form (e.g., a future `weight` field) would need to be re-added to `_parse_option_groups` or handled with a separate update path.

---

## 6. Confirmed Silent Data Loss Risks

### 6.1 Image inheritance — only the first group value's images survive
When a combo is built, `_parse_option_groups` picks images from the **first** group value that has images and **stops**. If group 0 has images but group 1 also has images, group 1's images are discarded. For products with multiple image-bearing groups, this silently drops images on every save.

### 6.2 Variant ID orphaning on attribute rename
Described in §3 above. No warning is shown when a rename causes ID churn.

### 6.3 `base_price` inheritance: last-group wins only by iteration order
`base_price` is the price of the **first** variant (by Cartesian-product iteration order) that has a non-null price. For multi-group products this is `(group0_value0, group1_value0, ...)`. If only some variants have explicit prices, the product-level price shown in listings reflects just one variant — which may not be the cheapest.

### 6.4 `in_stock = all(...)` can silently mark a variant out of stock
If any value in a combo has `in_stock: false`, the entire variant is marked out of stock, even if the other values are in stock. This matches user intent for multi-dimensional stock (e.g., "50ml Beige" vs "50ml Ivory") but is non-obvious and silently applies.

### 6.5 SKU field: first-wins across combo values
`sku` is taken from the first value in the combo that has one, regardless of group position. For products with multiple groups where only some values have SKUs, the resulting variant SKU assignment is implicit and may not match what the admin intended.

---

## 7. Protective Validation Recommendations (Without Schema Changes)

These can be added to `_parse_option_groups` or as a pre-save check in the route handler:

1. **Warn on attribute rename causing ID churn:** compare the set of combo keys from `existing_variants` with the newly generated set. If more than 50% of IDs changed, flash a warning: "Ndryshimet e atributeve invalidojnë lidhjet ekzistuese të karrocës."

2. **Enforce unique SKUs within a product:** after building `variants`, assert that all non-null SKUs are distinct. Return a `400` with a clear error if duplicates are found.

3. **Enforce unique attribute combos:** assert that no two variants share the same `attributes` dict. `itertools.product` guarantees this, but a future refactor could break it.

4. **Validate group name uniqueness:** two groups with the same name would merge in `dimension_types` and produce incorrect rendering. Assert `len(group_names) == len(set(group_names))`.

5. **Minimum price check:** warn (not block) if `base_price` is `None` or `0` and the product has variants, since it makes the product appear free in listings.

6. **Reject price=0 variants when the form has a non-zero product price:** this catches accidental blank price fields that default to 0 instead of inheriting from the product.
