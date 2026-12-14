"""
Full backup-and-restore test for backup_full.py.

Creates synthetic source records in meldpharm_source, exports them,
restores into meldpharm_restore, then compares every field.

Checks:
  - MongoDB ObjectIds and datetime types survive the round-trip
  - Variant IDs, prices, SKUs, in_stock, image order
  - Active and soft-deleted records
  - Nested structures (option_groups, attributes, images arrays)
  - Optional fields (discount_price, color_hex, barcode, variant_name)
  - No fields lost or changed during export/restore

Usage:
    python scripts/test_backup_restore_full.py

Always targets 127.0.0.1:37017 (never production).
"""

import os, sys, json, shutil, tempfile
from copy import deepcopy
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

ISOLATED_URI = "mongodb://127.0.0.1:37017/"
SOURCE_DB    = "meldpharm_source"
RESTORE_DB   = "meldpharm_restore"

PASS = []; FAIL = []

def _check(label, cond, detail=""):
    if cond:
        PASS.append(label); print(f"  PASS  {label}")
    else:
        FAIL.append(label); print(f"  FAIL  {label}" + (f"\n        {detail}" if detail else ""))

# ── Synthetic products ────────────────────────────────────────────────────────

def _products():
    from bson import ObjectId
    now = datetime.now(timezone.utc)

    return [
        # 1 — simple product, no variants
        {
            "_id": ObjectId(), "name": "Simple Product",
            "sku": "SMP-001", "barcode": "1234567890001",
            "price": 9.99, "discount_price": None,
            "category": "dermokozmetik", "subcategory": "krem",
            "brand": "TestBrand A",
            "image_url": "https://example.r2.dev/products/p1.jpg",
            "images": ["https://example.r2.dev/products/p1.jpg",
                       "https://example.r2.dev/products/p1b.jpg"],
            "description": "A simple product.", "how_to_use": "Apply daily.",
            "key_ingredients": "Water, Glycerin",
            "option_groups": [], "variants": [],
            "in_stock": True, "is_deleted": False,
            "created_at": now, "updated_at": now,
        },
        # 2 — variant product: 2 sizes, each with own price/discount/SKU/barcode/images
        {
            "_id": ObjectId(), "name": "Variant Product",
            "sku": "VAR-001", "price": 14.99, "discount_price": 11.99,
            "category": "dermokozmetik", "subcategory": "serum",
            "brand": "TestBrand B",
            "image_url": "https://example.r2.dev/products/v1a.jpg",
            "images": ["https://example.r2.dev/products/v1a.jpg"],
            "description": "A variant product.",
            "in_stock": True, "is_deleted": False,
            "created_at": now, "updated_at": now,
            "option_groups": [
                {"id": "size", "name": "Madhësia",
                 "type": "volume", "options": ["200ml", "400ml"]}
            ],
            "variants": [
                {
                    "id": "v-200", "attributes": {"size": "200ml"},
                    "price": 14.99, "discount_price": 11.99,
                    "sku": "VAR-001-200", "barcode": "1234567890200",
                    "in_stock": True, "color_hex": None,
                    "variant_name": "Variant Product 200ml",
                    "image_url": "https://example.r2.dev/products/v1a.jpg",
                    "images": ["https://example.r2.dev/products/v1a.jpg",
                               "https://example.r2.dev/products/v1a2.jpg"],
                },
                {
                    "id": "v-400", "attributes": {"size": "400ml"},
                    "price": 24.99, "discount_price": 19.99,
                    "sku": "VAR-001-400", "barcode": "1234567890400",
                    "in_stock": True, "color_hex": None,
                    "variant_name": "Variant Product 400ml",
                    "image_url": "https://example.r2.dev/products/v1b.jpg",
                    "images": ["https://example.r2.dev/products/v1b.jpg",
                               "https://example.r2.dev/products/v1b2.jpg"],
                },
            ],
        },
        # 3 — color variant product, one size out-of-stock
        {
            "_id": ObjectId(), "name": "Color Product",
            "sku": "COL-001", "price": 19.99, "discount_price": None,
            "category": "makeup", "subcategory": "buzë",
            "brand": "TestBrand C",
            "image_url": "https://example.r2.dev/products/c1.jpg",
            "images": ["https://example.r2.dev/products/c1.jpg"],
            "description": "A color product.", "in_stock": True, "is_deleted": False,
            "created_at": now, "updated_at": now,
            "option_groups": [
                {"id": "color", "name": "Ngjyra",
                 "type": "color", "options": ["Red", "Blue"]}
            ],
            "variants": [
                {
                    "id": "v-red", "attributes": {"color": "Red"},
                    "price": 19.99, "discount_price": None,
                    "sku": "COL-001-R", "barcode": None,
                    "in_stock": True, "color_hex": "#e53e3e",
                    "variant_name": None,
                    "image_url": "https://example.r2.dev/products/c1r.jpg",
                    "images": ["https://example.r2.dev/products/c1r.jpg"],
                },
                {
                    "id": "v-blue", "attributes": {"color": "Blue"},
                    "price": 19.99, "discount_price": None,
                    "sku": "COL-001-B", "barcode": None,
                    "in_stock": False,          # out of stock
                    "color_hex": "#3182ce",
                    "variant_name": None,
                    "image_url": "https://example.r2.dev/products/c1b.jpg",
                    "images": ["https://example.r2.dev/products/c1b.jpg"],
                },
            ],
        },
        # 4 — soft-deleted product
        {
            "_id": ObjectId(), "name": "Deleted Product",
            "sku": "DEL-001", "price": 5.00, "discount_price": None,
            "category": "vitamina", "subcategory": None,
            "brand": "TestBrand A",
            "image_url": "", "images": [],
            "description": "", "in_stock": False, "is_deleted": True,
            "deleted_at": now, "created_at": now, "updated_at": now,
            "option_groups": [], "variants": [],
        },
        # 5 — discounted product with date window
        {
            "_id": ObjectId(), "name": "Discounted Product",
            "sku": "DSC-001", "price": 25.00, "discount_price": 19.99,
            "discount_from": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "discount_until": datetime(2026, 12, 31, tzinfo=timezone.utc),
            "offer_status": "active", "offer_type": "discount",
            "category": "vitamina", "subcategory": "vitamina-c",
            "brand": "TestBrand B",
            "image_url": "https://example.r2.dev/products/d1.jpg",
            "images": ["https://example.r2.dev/products/d1.jpg"],
            "description": "On offer.", "in_stock": True, "is_deleted": False,
            "created_at": now, "updated_at": now,
            "option_groups": [], "variants": [],
        },
        # 6 — no images, all optional content fields missing
        {
            "_id": ObjectId(), "name": "Minimal Product",
            "sku": None, "price": 3.50, "discount_price": None,
            "category": "bebe", "brand": None,
            "image_url": "", "images": [],
            "in_stock": True, "is_deleted": False,
            "created_at": now, "updated_at": now,
        },
    ]


# ── Export using backup_full logic ────────────────────────────────────────────

def _export(db, backup_dir):
    from scripts.backup_full import _serialize, _build_image_inventory
    import pathlib, json as _json
    bp = pathlib.Path(backup_dir)
    all_docs = list(db.products.find({}))
    ser = [_serialize(d) for d in all_docs]
    active  = [d for d in ser if not d.get("is_deleted")]
    deleted = [d for d in ser if     d.get("is_deleted")]
    with open(bp / "products_full.json",    "w", encoding="utf-8") as f: _json.dump(active,  f, ensure_ascii=False, indent=2)
    with open(bp / "deleted_products.json", "w", encoding="utf-8") as f: _json.dump(deleted, f, ensure_ascii=False, indent=2)
    inv = _build_image_inventory(ser)
    with open(bp / "image_inventory.json",  "w", encoding="utf-8") as f: _json.dump(inv,     f, ensure_ascii=False, indent=2)
    return active, deleted


# ── Restore: deserialise JSON back to Python dicts with proper types ──────────

def _deserialise(obj):
    from bson import ObjectId
    if isinstance(obj, dict):
        if "$oid" in obj:
            return ObjectId(obj["$oid"])
        if "$date" in obj:
            raw = obj["$date"]
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc)
        return {k: _deserialise(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_deserialise(i) for i in obj]
    return obj

def _restore(backup_dir, restore_db):
    import pathlib, json as _json
    bp = pathlib.Path(backup_dir)
    docs = []
    for fname in ("products_full.json", "deleted_products.json"):
        raw = _json.loads((bp / fname).read_text(encoding="utf-8"))
        docs.extend([_deserialise(d) for d in raw])
    if docs:
        restore_db.products.insert_many(docs)
    return docs


# ── Field-level comparison ────────────────────────────────────────────────────

def _trunc_ms(s):
    """Truncate ISO datetime string to millisecond precision.

    MongoDB stores datetimes as BSON Date (ms precision). The serialiser
    writes Python isoformat() which includes microseconds, but the value
    round-trips as milliseconds. Truncate before comparison so the test
    checks business-level fidelity, not Python float noise.
    """
    if isinstance(s, str) and len(s) > 23 and "T" in s:
        try:
            dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
            ms = dt.microsecond // 1000
            return dt.replace(microsecond=ms * 1000).isoformat()
        except ValueError:
            pass
    return s


def _compare(original, restored, path=""):
    """Yield (path, original_val, restored_val) for every mismatch."""
    if type(original) != type(restored):
        yield path, original, restored
        return
    if isinstance(original, dict):
        all_keys = set(original) | set(restored)
        for k in sorted(all_keys):
            sub = f"{path}.{k}" if path else k
            if k not in original:
                yield sub, "<missing>", restored[k]
            elif k not in restored:
                yield sub, original[k], "<missing>"
            else:
                yield from _compare(original[k], restored[k], sub)
    elif isinstance(original, list):
        if len(original) != len(restored):
            yield f"{path}[len]", len(original), len(restored)
        for i, (a, b) in enumerate(zip(original, restored)):
            yield from _compare(a, b, f"{path}[{i}]")
    else:
        # Normalise datetime strings to millisecond precision before comparing
        a, b = _trunc_ms(original), _trunc_ms(restored)
        if a != b:
            yield path, original, restored


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    from pymongo import MongoClient
    from scripts.backup_full import _serialize

    client = MongoClient(ISOLATED_URI)
    src_db = client[SOURCE_DB]
    rst_db = client[RESTORE_DB]

    # Clean slate
    src_db.products.drop()
    rst_db.products.drop()

    products = _products()
    src_db.products.insert_many(products)
    print(f"Inserted {len(products)} source products into {SOURCE_DB}.\n")

    backup_dir = tempfile.mkdtemp(prefix="meldpharm_restore_test_")
    print(f"Backup dir: {backup_dir}")

    active_ser, deleted_ser = _export(src_db, backup_dir)
    all_ser = active_ser + deleted_ser
    print(f"Exported: {len(active_ser)} active, {len(deleted_ser)} deleted.\n")

    restored_docs = _restore(backup_dir, rst_db)
    print(f"Restored {len(restored_docs)} documents into {RESTORE_DB}.\n")

    # Build lookup: original docs keyed by ObjectId string
    orig_by_id = { str(p["_id"]): p for p in products }

    print("Assertions:\n")

    # ── Count checks ─────────────────────────────────────────────────────────
    _check("C1: total exported == total original", len(all_ser) == len(products),
           f"exported={len(all_ser)} original={len(products)}")
    _check("C2: active count == 5", len(active_ser) == 5, f"got {len(active_ser)}")
    _check("C3: deleted count == 1", len(deleted_ser) == 1, f"got {len(deleted_ser)}")
    _check("C4: restored count == total", len(restored_docs) == len(products),
           f"restored={len(restored_docs)}")

    # ── Type fidelity ─────────────────────────────────────────────────────────
    from bson import ObjectId
    ids_are_objectids = all(isinstance(d.get("_id"), ObjectId) for d in restored_docs)
    _check("C5: restored _id fields are ObjectId", ids_are_objectids)

    dt_docs = [d for d in restored_docs if d.get("created_at")]
    dt_ok = all(isinstance(d["created_at"], datetime) for d in dt_docs)
    _check("C6: restored datetimes are datetime objects", dt_ok,
           f"failed on: {[d.get('name') for d in dt_docs if not isinstance(d.get('created_at'), datetime)]}")

    # ── Field-level diff per document ─────────────────────────────────────────
    all_diffs = []
    for r in restored_docs:
        rid = str(r["_id"])
        orig = orig_by_id.get(rid)
        if not orig:
            all_diffs.append((rid, "_id", "<not in original>", r.get("name")))
            continue
        # Serialise both through the same path so types are comparable
        orig_ser = _serialize(deepcopy(orig))
        rest_ser = _serialize(deepcopy(r))
        diffs = list(_compare(orig_ser, rest_ser))
        for path, oval, rval in diffs:
            all_diffs.append((rid, path, oval, rval))

    _check("C7: zero field differences across all documents",
           len(all_diffs) == 0,
           "\n        ".join(f"doc {d[0][:8]}… field={d[1]} orig={d[2]!r} restored={d[3]!r}"
                             for d in all_diffs[:10]))

    # ── Per-document spot checks ──────────────────────────────────────────────
    # Variant product: variant IDs, prices, SKUs, barcodes, in_stock, image order
    var_p = next((d for d in restored_docs if d.get("sku") == "VAR-001"), None)
    if var_p:
        variants = var_p.get("variants", [])
        _check("C8: variant product has 2 variants",    len(variants) == 2, f"got {len(variants)}")
        _check("C9: variant IDs stable",
               {v["id"] for v in variants} == {"v-200", "v-400"})
        v200 = next((v for v in variants if v["id"] == "v-200"), None)
        v400 = next((v for v in variants if v["id"] == "v-400"), None)
        _check("C10: v-200 price == 14.99",   v200 and v200.get("price") == 14.99,
               f"got {v200.get('price') if v200 else 'None'}")
        _check("C11: v-200 discount_price == 11.99", v200 and v200.get("discount_price") == 11.99,
               f"got {v200.get('discount_price') if v200 else 'None'}")
        _check("C12: v-400 price == 24.99",   v400 and v400.get("price") == 24.99,
               f"got {v400.get('price') if v400 else 'None'}")
        _check("C13: v-400 discount_price == 19.99", v400 and v400.get("discount_price") == 19.99,
               f"got {v400.get('discount_price') if v400 else 'None'}")
        _check("C14: v-200 SKU",     v200 and v200.get("sku") == "VAR-001-200")
        _check("C15: v-400 SKU",     v400 and v400.get("sku") == "VAR-001-400")
        _check("C16: v-200 barcode", v200 and v200.get("barcode") == "1234567890200")
        _check("C17: v-400 in_stock == True",  v400 and v400.get("in_stock") is True)
        _check("C18: v-200 images order preserved",
               v200 and v200.get("images") == [
                   "https://example.r2.dev/products/v1a.jpg",
                   "https://example.r2.dev/products/v1a2.jpg"])
        _check("C19: v-400 images order preserved",
               v400 and v400.get("images") == [
                   "https://example.r2.dev/products/v1b.jpg",
                   "https://example.r2.dev/products/v1b2.jpg"])
        _check("C20: v-200 variant_name",
               v200 and v200.get("variant_name") == "Variant Product 200ml")
    else:
        for c in range(8, 21):
            _check(f"C{c}: (skipped — VAR-001 not found)", False, "VAR-001 missing")

    # Color product: out-of-stock variant, color_hex, None barcode
    col_p = next((d for d in restored_docs if d.get("sku") == "COL-001"), None)
    if col_p:
        v_blue = next((v for v in col_p.get("variants", []) if v["id"] == "v-blue"), None)
        v_red  = next((v for v in col_p.get("variants", []) if v["id"] == "v-red"),  None)
        _check("C21: v-blue in_stock == False", v_blue and v_blue.get("in_stock") is False)
        _check("C22: v-red color_hex", v_red and v_red.get("color_hex") == "#e53e3e")
        _check("C23: v-blue color_hex", v_blue and v_blue.get("color_hex") == "#3182ce")
        _check("C24: v-red barcode is None", v_red and v_red.get("barcode") is None)

    # Soft-deleted product
    del_p = next((d for d in restored_docs if d.get("sku") == "DEL-001"), None)
    _check("C25: deleted product restored", del_p is not None)
    _check("C26: deleted product is_deleted == True", del_p and del_p.get("is_deleted") is True)
    _check("C27: deleted_at is datetime",
           del_p and isinstance(del_p.get("deleted_at"), datetime))

    # Discounted product: date window, offer_status
    dsc_p = next((d for d in restored_docs if d.get("sku") == "DSC-001"), None)
    if dsc_p:
        _check("C28: discount_from is datetime",
               isinstance(dsc_p.get("discount_from"), datetime))
        _check("C29: discount_until is datetime",
               isinstance(dsc_p.get("discount_until"), datetime))
        _check("C30: offer_status preserved",
               dsc_p.get("offer_status") == "active")
        _check("C31: discount_from year == 2026",
               dsc_p.get("discount_from") and dsc_p["discount_from"].year == 2026)

    # Minimal product: None SKU, None brand, empty images
    min_p = next((d for d in restored_docs if d.get("name") == "Minimal Product"), None)
    if min_p:
        _check("C32: None SKU round-trips as None",
               min_p.get("sku") is None, f"got {min_p.get('sku')!r}")
        _check("C33: None brand round-trips as None",
               min_p.get("brand") is None)
        _check("C34: empty images list preserved",
               min_p.get("images") == [], f"got {min_p.get('images')!r}")

    # Simple product: product-level images order
    smp_p = next((d for d in restored_docs if d.get("sku") == "SMP-001"), None)
    if smp_p:
        _check("C35: product images order preserved",
               smp_p.get("images") == [
                   "https://example.r2.dev/products/p1.jpg",
                   "https://example.r2.dev/products/p1b.jpg"])
        _check("C36: barcode preserved",
               smp_p.get("barcode") == "1234567890001")

    # ── Verify source DB is untouched ─────────────────────────────────────────
    src_count = src_db.products.count_documents({})
    _check("C37: source DB unchanged (still has original records)",
           src_count == len(products), f"got {src_count}")

    # ── Summary ───────────────────────────────────────────────────────────────
    print(f"\n{'='*60}")
    total = len(PASS) + len(FAIL)
    print(f"Results: {len(PASS)}/{total} PASS, {len(FAIL)} FAIL")
    if FAIL:
        print("FAILED assertions:")
        for f in FAIL: print(f"  - {f}")
    else:
        print("All assertions passed — backup and restore are lossless.")

    # ── Cleanup ───────────────────────────────────────────────────────────────
    client.drop_database(SOURCE_DB)
    client.drop_database(RESTORE_DB)
    client.close()
    shutil.rmtree(backup_dir)
    print(f"\nDropped {SOURCE_DB} and {RESTORE_DB}. Deleted {backup_dir}.")

    sys.exit(0 if not FAIL else 1)


if __name__ == "__main__":
    main()
