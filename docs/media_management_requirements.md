# Media Management Requirements — Future Redesign

> Status: requirements document only. Nothing here is implemented.
> Do not begin implementation until the product editor redesign is approved.

---

## 1. Requirement list

| # | Requirement | Priority |
|---|---|---|
| M1 | Drag-and-drop image reordering | HIGH |
| M2 | Independent image ordering per variant | HIGH |
| M3 | Shared image assets across variants | MEDIUM |
| M4 | Manual main image selection | HIGH |
| M5 | Apply gallery order to multiple variants at once | MEDIUM |
| M6 | Image replacement without losing gallery position | HIGH |
| M7 | Multiple simultaneous image uploads | HIGH |
| M8 | Image URL import (paste a URL, server fetches it) | EXISTING — keep |
| M9 | Duplicate image detection | MEDIUM |
| M10 | Image thumbnails instead of raw URL lists | HIGH |
| M11 | Image dimensions and quality indicators | LOW |
| M12 | Undo unsaved gallery changes | MEDIUM |
| M13 | Keyboard-accessible reordering (Arrow keys, Enter) | MEDIUM |
| M14 | Preservation of existing gallery order during data migration | HIGH |

---

## 2. Current data structure

### 2.1 Product-level images

```json
{
  "image_url": "https://...r2.dev/products/abc.jpg",   // main image
  "images": [                                           // ordered gallery
    "https://...r2.dev/products/abc.jpg",
    "https://...r2.dev/products/def.jpg"
  ]
}
```

`image_url` is always `images[0]`. The order in `images[]` is the display order.

### 2.2 Variant-level images

```json
{
  "variants": [
    {
      "id": "v1",
      "image_url": "https://...r2.dev/products/v1.jpg",  // first variant image
      "images": [                                          // ordered variant gallery
        "https://...r2.dev/products/v1.jpg",
        "https://...r2.dev/products/v1b.jpg"
      ],
      ...
    }
  ]
}
```

Variants use the same `images[]` array pattern as the product.

---

## 3. Requirement-by-requirement analysis

### M1 — Drag-and-drop reordering

**Supported by current structure?** Yes — `images[]` is an ordered array; reordering means rewriting the array.

**What's needed in the redesign:** A drag-and-drop UI that reorders items in the `images[]` array client-side, then submits the new order on save. The array order is the canonical display order. No schema change required.

**Recommended library:** `SortableJS` (zero dependencies, touch-friendly, keyboard-accessible via its `swap` plugin).

---

### M2 — Independent image ordering per variant

**Supported by current structure?** Yes — each variant already has its own `images[]` array.

**What's needed:** The admin form must render a separate draggable gallery panel per variant, each reordering its own `images[]` independently of the product-level gallery.

**No schema change required.**

---

### M3 — Shared image assets across variants

**Supported by current structure?** Partially. The same R2 URL can appear in multiple variants' `images[]` arrays. Sharing is by URL reference — no deduplication at the storage layer.

**What's needed:** A "pick from product gallery" or "pick from another variant" UX that inserts the same URL into the target variant's `images[]`. No new schema field; purely a UI concern.

**Optional schema addition:** An `asset_pool: [url, ...]` field at the product level, listing all uploaded images in one place, so the picker doesn't need to scan every variant.

---

### M4 — Manual main image selection

**Supported by current structure?** Partially. `image_url` is always `images[0]`. Manually choosing a different "main" image requires reordering so the chosen image is first.

**What's needed:** A "Set as main" button that moves the clicked image to position 0 in `images[]` and updates `image_url`. Alternatively, a separate `main_image_url` field could be added to decouple the main image from gallery order.

**Recommended approach:** Keep `image_url = images[0]` convention; the "set as main" button just moves the image to index 0.

---

### M5 — Apply gallery order across selected variants (shared assets only)

**Supported by current structure?** Not currently. Each variant has its own `images[]`.

**Clarified behaviour (updated):**

This operation reorders shared assets — images whose URL appears in more than one
variant's `images[]` — across a user-selected set of variants, while preserving each
variant's own images and its own gallery order for all other items.

Rules that must hold:

1. **Each variant retains its own main image.** The main image (`images[0]`, which
   equals `image_url`) of a variant is never replaced or moved to a different position
   by this operation on another variant.

2. **Exclusive assets are never touched.** An image that belongs to only one variant
   is never reordered, hidden, or moved by selecting a different variant's order.

3. **Gallery order remains independent per variant after the operation.** Two variants
   that shared a "Copy order" operation are not permanently linked. A subsequent
   reorder of one variant's gallery has no effect on the other.

4. **Removing an image from one variant never deletes the R2 asset.** The R2 object
   is only deleted when confirmed it no longer appears in any variant's `images[]`.
   Until that check is done, the URL is removed from the variant's array but the R2
   object is kept.

**How the operation works:**

The admin selects a source variant (or the product gallery) and a set of target
variants. For each target variant, the shared assets (URLs present in both source
and target) are reordered to match their position in the source. Non-shared assets
remain in the target variant's gallery in their original relative order.

Example:
```
Source order:   [A, B, C, D]           (A is source's main image)
Target before:  [E, B, A, D, F]        (E is target's main image; F is exclusive)
Shared assets:  B, A (not C: target doesn't have C), D

Apply shared order from source (B before A before D):
Target after:   [E, B, A, D, F]        (E stays first; B, A, D reordered; F stays)
```

The target's main image (`E`) and exclusive assets (`F`) are undisturbed.

**No schema change required** — this is a write operation that updates
`variants[*].images` on save using the same array.

---

### M6 — Image replacement without losing gallery position

**Supported by current structure?** Not currently. Replacing an image requires uploading a new URL and manually finding the old position.

**What's needed in the redesign:** A "Replace" button on each image slot that:
1. Uploads the new image to R2.
2. Swaps the new URL into the same index in `images[]` without shifting other images.
3. If the replaced image was `images[0]`, also updates `image_url`.

**No schema change required.**

---

### M7 — Multiple simultaneous uploads

**Supported by current structure?** The upload route supports one file per request. Multiple simultaneous uploads would require parallel fetch calls.

**What's needed:** The file input should accept `multiple` attribute. The JS sends one `POST /admin/upload_image_secure` per file, up to N concurrent requests (recommend max 3 at once). Each resolved URL is appended to the gallery. The `_uploadInProgress` counter already blocks form submission until all complete — it supports this natively.

**No route change required** (each call is one file). **No schema change required.**

---

### M8 — Image URL import

**Already exists** — handled by the `_try_import` server path in `routes/admin.py` via `cloudinary_import.py`. Keep as-is.

---

### M9 — Duplicate image detection

**Supported by current structure?** No. The same URL can appear in `images[]` more than once.

**What's needed:** On the client side, before appending a new URL, check if it already exists in the current gallery array and warn/block. On the server side (optional), deduplicate `images[]` before saving.

**No schema change required** — this is validation logic, not a data model change.

---

### M10 — Image thumbnails instead of raw URL lists

**Supported by current structure?** N/A — this is a UI rendering concern.

**What's needed:** The form renders `<img>` thumbnails for each URL in `images[]` instead of `<input type="text">`. This requires the new gallery panel UI.

**Migration concern:** Existing product records already store R2 URLs; rendering thumbnails just changes how the form displays them. No data migration.

---

### M11 — Image dimensions and quality indicators

**Supported by current structure?** No. Dimensions and quality are not stored.

**What's needed:** After upload, the server (or client) reads the image dimensions from the uploaded file and either:
- Returns them in the `/admin/upload_image_secure` response: `{"url": "...", "width": 1000, "height": 1000}`.
- Or the client reads them via `Image.onload` after displaying the thumbnail.

**Optional schema addition:** Store `{url, width, height}` objects in `images[]` instead of bare strings. This is a **breaking schema change** that requires a migration and updates to all code that reads `images[]`.

**Recommended approach for now:** Return dimensions in the upload response; display them in the UI without storing them. Persist to schema only if needed for quality gating.

---

### M12 — Undo unsaved gallery changes

**Supported by current structure?** No. The current form has no undo history.

**What's needed:** A client-side gallery state stack. Each reorder/delete/replace pushes a snapshot of `images[]` onto a stack. An "Undo" button pops the last snapshot and re-renders the gallery. The stack is cleared on save.

**No schema change required** — purely a client-side concern.

---

### M13 — Keyboard-accessible reordering

**Supported by current structure?** No. The current thumbnail inputs have no keyboard navigation.

**What's needed:** When SortableJS (M1) is used, its `handle` and `fallbackOnBody` options can be combined with keyboard event listeners (Arrow Up/Down to move a focused item, Enter to confirm) for accessibility.

---

### M14 — Preservation of existing gallery order during migration

**Supported by current structure?** Yes, as long as `images[]` is not rewritten during the redesign rollout.

**Risk:** Any schema migration that rewrites `variants[].images` or the product's `images[]` must preserve index order exactly. Sorting, deduplication, or format changes must be done in an explicit, reversible migration script with a backup first.

**Recommendation:** Run `backup_full.py` before the first migration that touches image arrays.

---

## 4. Schema additions summary

| Addition | Required for | Schema change? |
|---|---|---|
| `asset_pool: [url]` at product level | M3 (shared assets picker) | Optional |
| `main_image_url` decoupled from `images[0]` | M4 (manual main) | Optional — keep `images[0]` convention instead |
| `{url, width, height}` objects in `images[]` | M11 (quality indicators) | Breaking — migrate carefully |

No required schema changes are needed to implement M1–M10, M12–M14. All can be built on the existing `images[]` array structure.

---

## 5. Migration safety notes

- Always back up with `backup_full.py` before any migration that writes to `images[]` or `variants[].images`.
- Never change the MongoDB `images` field format in a migration without a corresponding frontend update deployed atomically.
- The current `image_url = images[0]` invariant must be preserved throughout — do not break it without updating all code that reads `image_url` directly.
- Run `catalogue_stats.py` after any migration to verify image coverage numbers are unchanged.

---

*No implementation here. Requirements only.*
