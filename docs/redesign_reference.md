# Redesign Reference — Meld Pharm Admin

---

## 1. Complete CATEGORIES Dict (verbatim from `models/categories.py`)

```python
CATEGORIES = {
    "Dermokozmetikë": [
        "Kujdesi për Fytyrën",
        "Pastrues për fytyrë",
        "Hidratues",
        "Serume & Trajtime",
        "Anti-aging & Rrudhat",
        "Lëkurë Sensitive",
        "Kundër Akneve",
        "Pigmentim & Njolla",
        "Kremra Dielli (SPF)",
        "Kujdesi i Syve",
        "Kujdesi i Trupit",
        "Riparues & Balma",
        "Mirëmbajtje për duar dhe këmbë",
        "Kujdes për Buzët",
        "Kujdes për flokët",
        "Kujdes për Meshkuj",
        "Make-up farmaceutik"
    ],
    "Suplemente & Vitamina": [
        "Suplemente",
        "Vitamina (A, B, C, D, E)",
        "Minerale (magnez, hekur, zink)",
        "Imunitet",
        "Energji & lodhje",
        "Për fëmijë",
        "Për gra shtatzëna",
        "Omega 3 & produkte natyrale"
    ],
    "Kujdes Personal & Higjienë": [
        "Sapunë & Xhele dushi",
        "Lotion & Kremra trupi",
        "Shampo & Kujdes flokësh",
        "Deodorantë & Antiperspirantë",
        "Higjienë Intime",
        "Kujdes Oral",
        "Dezinfektues & Mbrojtje"
    ],
    "Pajisje Mjekësore": [
        "Matës tensioni",
        "Matës sheqeri",
        "Termometra",
        "Maskat & dorezat",
        "Nebulizatorë",
        "Banda, fasha, shiringa"
    ],
    "Nënë & Fëmijë": [
        "Qumësht formule",
        "Ushqime për bebe",
        "Vitamina për fëmijë",
        "Shishe, biberona",
        "Pelena",
        "Produkte për lëkurë sensitive"
    ],
    "Pajisje Ortopedike": [
        "Mbajtëse trupi (gju, shpinë, qafë, dorë)",
        "Produkte për këmbë (sholla, korrektora, çorape)",
        "Kompresion mjekësor",
        "Rehabilitim & ushtrime",
        "Ndihmë lëvizjeje (shkop, walker, karrocë)",
        "Post-operativ & lëndime"
    ],
    "Produkte Natyrale & Bimore": [
        "Çajra shërues",
        "Kapsula bimore",
        "Vajra esencialë",
        "Produkte bio"
    ]
}
```

---

## 2. Product Form Field Inventory

Fields are listed in the order an admin encounters them (left column top-to-bottom, then right column top-to-bottom), as rendered in `templates/admin/product_form.html`.

### Left Column — Basic Info Card

| Albanian Label | Input Type | Required | Conditional | DB Field | Level |
|---|---|---|---|---|---|
| Emri i Produktit | text | Required | Always | `name` | Product |
| SKU / Kodi i Produktit | text | Optional | Always | `sku` | Product |
| Marka (Brand) | text | Optional | Always | `brand` | Product |
| Kategoria Kryesore | select (from CATEGORIES) | Required | Always | `category` | Product |
| Nënkategoria | select (dynamic, depends on category) | Required | Always | `subcategory` | Product |
| Sasia / Madhësia | text | Optional | Shown always; note says skip if has variants | `size` | Product |

### Left Column — Pricing Card

| Albanian Label | Input Type | Required | Conditional | DB Field | Level |
|---|---|---|---|---|---|
| Çmimi Normal (€) | number (step=0.01) | Required | Always | `price` | Product |
| Çmimi me Zbritje | number (step=0.01) | Optional | Always | `discount_price` | Product |
| Data e Fillimit të Ofertës | date | Optional | Shown only if `discount_price` is set | `discount_from` | Product |
| Data e Përfundimit të Ofertës | date | Optional | Shown only if `discount_price` is set | `discount_until` | Product |

### Left Column — Variants Card

| Albanian Label | Input Type | Required | Conditional | DB Field | Level |
|---|---|---|---|---|---|
| Option groups (dynamic) | JSON (hidden: `option_groups_json`) | Optional | Always visible | `option_groups`, `variants` | Product / Variant |
| — per value: Vlera | text | Optional | Per option group value | `attributes` | Variant |
| — per value: Çmimi | number | Optional | Per option group value | `variants[].price` | Variant |
| — per value: Çmimi me Zbritje | number | Optional | Per option group value | `variants[].discount_price` | Variant |
| — per value: Ngjyra (hex) | color picker | Optional | Only for color-type groups | `variants[].color_hex` | Variant |
| — per value: Imazhe | URL inputs + R2 upload | Optional | Per option group value | `variants[].images`, `variants[].image_url` | Variant |
| — per value: Në Stok | checkbox | Optional | Per option group value | `variants[].in_stock` | Variant |
| — per value: SKU | text | Optional | Per option group value | `variants[].sku` | Variant |
| — per value: Emri i Variantit | text | Optional | Per option group value | `variants[].variant_name` | Variant |

### Left Column — Display Settings Card

| Albanian Label | Input Type | Required | Conditional | DB Field | Level |
|---|---|---|---|---|---|
| Në Stok | toggle checkbox | Optional | Always | `in_stock` | Product |
| Etiketat (label badges) | toggle buttons → hidden `labels_json` | Optional | Always | `labels`, `is_best_seller`, `is_pharmacist_choice`, `featured` | Product |
| — Më i Shituri | badge toggle | Optional | | `is_best_seller` / `labels['best_seller']` | Product |
| — Zgjedhja e Farmacistit | badge toggle | Optional | | `is_pharmacist_choice` / `labels['pharmacist_choice']` | Product |
| — Veçuar | badge toggle | Optional | | `featured` / `labels['featured']` | Product |
| — I Ri | badge toggle | Optional | | `labels['new_arrival']` | Product |
| — I Kufizuar | badge toggle | Optional | | `labels['limited']` | Product |
| — Ofertë | badge toggle | Optional | | `labels['sale']` | Product |
| — Set / Paketë | badge toggle | Optional | | `labels['set']` | Product |

### Right Column — Media Card

| Albanian Label | Input Type | Required | Conditional | DB Field | Level |
|---|---|---|---|---|---|
| Imazhi Kryesor (URL) | url + R2 upload button | Optional* | * Required when no variants | `image_url` | Product |
| Imazhe Shtesë | textarea (one URL per line) + R2 upload | Optional | Always | `images[]` | Product |

### Right Column — Description Card

| Albanian Label | Input Type | Required | Conditional | DB Field | Level |
|---|---|---|---|---|---|
| Përshkrimi i Detajuar | Quill rich-text editor → hidden `description` | Optional | Always | `description` | Product |

### Right Column — Additional Details Card

| Albanian Label | Input Type | Required | Conditional | DB Field | Level |
|---|---|---|---|---|---|
| Si të përdoret (How to Use) | Quill rich-text editor → hidden `how_to_use` | Optional | Always | `how_to_use` | Product |
| Përbërësit Kryesorë (Key Ingredients) | Quill rich-text editor → hidden `key_ingredients` | Optional | Always | `key_ingredients` | Product |

### Hidden / System Fields (not visible to admin)

| Field | Source |
|---|---|
| `csrf_token` | Flask-WTF CSRF token |
| `next` | URL redirect after save |
| `option_groups_json` | Serialised by JS before submit |
| `labels_json` | Serialised by label-badge JS |
| `description` (hidden) | Synced from Quill editor |
| `how_to_use` (hidden) | Synced from Quill editor |
| `key_ingredients` (hidden) | Synced from Quill editor |

**Note:** `variant_group` (a plain text link key used to group separate product documents as size variants) is **not in this form**. It is set via the offers/admin API separately. `offer_name`, `offer_type`, and `multi_buy_type` are also not in the product form — they are managed through the dedicated Offers interface.

---

## 3. Frontend Architecture

### CSS Framework
- **Custom CSS only** — no Bootstrap, Tailwind, or other utility framework is used in the admin product form.
- Variables are defined as CSS custom properties (`--lc`, `--lbg` for label badge theming).
- Color palette: slate/gray tones (`#1e293b`, `#334155`, `#64748b`, `#94a3b8`, `#e2e8f0`, `#f8fafc`), accent green (`#059669`, `#4F5D4E`).
- Layout: two-column CSS grid (`.form-grid`) responsive via media query. Cards use `.form-card` with `.card-header` / `.card-body`.

### Typography
- Font: system font stack inherited from the admin base template.
- Form labels: 0.8–0.85rem, weight 600, color `#374151`.
- Helper text: 0.78–0.82rem, `#64748b`.
- Input text: 0.9rem, `#1e293b`.

### Template Inheritance
```
templates/admin/base.html
  └─ templates/admin/product_form.html  ({% block admin_content %})
```
`base.html` provides: navigation, sidebar, `showToast()` JS function, Font Awesome 6 icons, flash message rendering, global CSS reset.

### JavaScript Approach
- **Vanilla JS only** — no framework (no Vue, React, Alpine.js).
- Scripts are inline `<script>` blocks at the bottom of the template.
- Key state: `optionGroups` array (source of truth for variant builder), `activeLabels` Set (for label badges), `_uploadInProgress` counter (upload guard), `_formSubmitting` flag (double-submit prevention).
- Dynamic variant builder: `renderGroups()` → clears and re-renders `#option-groups-container` from `optionGroups` array on every change. Uses template literal HTML strings.

### Quill Rich-Text Editor
- **Version:** 1.3.7 (loaded from cdnjs).
- **Fields:** `description`, `how_to_use`, `key_ingredients` — each has a `<div id="editor-*">` and a `<input type="hidden" id="*-hidden">`.
- **Sync:** `syncHidden()` function copies each Quill instance's HTML to the corresponding hidden input before form submission.
- Toolbar: bold, italic, underline, ordered list, bullet list, header levels.

### Image Upload Components

There are three upload paths, all calling the same `_R2_UPLOAD_URL`:

| Component | Trigger | Function | Target field |
|---|---|---|---|
| Main image upload | File input `#r2-file-image_url` | `r2DoUpload()` | `#image_url` (text) |
| Additional images upload | File input `#r2-file-additional_images` | `r2DoUploadAppend()` | `#additional_images` (textarea) |
| Variant image upload | Hidden shared file input `_variantFileInput` | `r2DoUploadVariant()` | `optionGroups[gi].values[vi].images[ii]` (in-memory) |

Upload destination is determined at render time:
- If `WORKER_UPLOAD_URL` env var is set: POSTs to the Cloudflare Worker with `Authorization: Bearer <WORKER_UPLOAD_SECRET>`.
- Otherwise: POSTs to `/admin/upload_image` (server-side route) with CSRF token.

**Security note:** `WORKER_UPLOAD_SECRET` is currently rendered into the page as a JS constant (see security findings in `docs/phase2_report.md`).

### Reusable Parts for a Redesign
- **Card layout pattern** (`.form-card`, `.card-header`, `.card-body`) — self-contained, can be lifted as a component.
- **Label badge system** (`label-badge-btn`, `toggleLabel()`, `syncLabels()`) — fully independent, only depends on `activeLabels` Set and a hidden input.
- **R2 upload helpers** (`r2DoUpload`, `r2DoUploadAppend`, `r2DoUploadVariant`, `_buildFetchOpts`) — can be extracted as a module; already use an `_uploadInProgress` counter for guarding.
- **Dynamic subcategory loader** (JS that populates the subcategory `<select>` based on selected category) — independent, only needs the categories JSON.
- **Image preview components** (`#main-image-preview`, `#gallery-previews`) — driven by `input` events on URL fields, fully independent.
