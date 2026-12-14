"""
Synthetic backup/restore test for backup_full.py.

Creates 5 synthetic products in meldpharm_test, runs the backup logic,
asserts correctness, then cleans up.

Usage:
    python scripts/test_backup_restore.py

No flags required — always runs against meldpharm_test, never production.
"""

import os
import sys
import json
import shutil
import tempfile
from datetime import datetime, timezone
from urllib.parse import urlparse, urlunparse

# Allow importing from project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


# ── helpers ──────────────────────────────────────────────────────────────────

_PASS = []
_FAIL = []


def _assert(label: str, condition: bool, detail: str = ""):
    if condition:
        _PASS.append(label)
        print(f"  PASS  {label}")
    else:
        _FAIL.append(label)
        print(f"  FAIL  {label}" + (f" — {detail}" if detail else ""))


def _swap_db(uri: str, new_db: str) -> str:
    """Replace the database name in a MongoDB URI."""
    parsed = urlparse(uri)
    # path is /dbname or /dbname?... ; replace just the db segment
    parts = parsed.path.lstrip("/").split("?", 1)
    new_path = "/" + new_db + ("?" + parts[1] if len(parts) > 1 else "")
    return urlunparse(parsed._replace(path=new_path))


# ── synthetic products ────────────────────────────────────────────────────────

def _make_products():
    from bson import ObjectId
    now = datetime.now(timezone.utc)
    return [
        {   # 1 — simple product
            "_id": ObjectId(),
            "name": "Test Simple Product",
            "sku": "TST-001",
            "price": 9.99,
            "category": "dermokozmetik",
            "subcategory": "krem",
            "image_url": "https://example.r2.dev/products/test1.jpg",
            "images": ["https://example.r2.dev/products/test1.jpg"],
            "description": "A simple test product.",
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        },
        {   # 2 — variant product (200ml / 400ml)
            "_id": ObjectId(),
            "name": "Test Variant Product",
            "sku": "TST-002",
            "price": 14.99,
            "category": "dermokozmetik",
            "subcategory": "serum",
            "image_url": "https://example.r2.dev/products/test2.jpg",
            "images": ["https://example.r2.dev/products/test2.jpg"],
            "description": "A variant test product.",
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
            "option_groups": [{"id": "size", "name": "Madhësia", "options": ["200ml", "400ml"]}],
            "variants": [
                {"id": "v1", "sku": "TST-002-200", "attributes": {"size": "200ml"}, "price": 14.99},
                {"id": "v2", "sku": "TST-002-400", "attributes": {"size": "400ml"}, "price": 19.99},
            ],
        },
        {   # 3 — soft-deleted product
            "_id": ObjectId(),
            "name": "Test Deleted Product",
            "sku": "TST-003",
            "price": 5.00,
            "category": "vitamina",
            "is_deleted": True,
            "deleted_at": now,
            "image_url": "",
            "images": [],
            "created_at": now,
            "updated_at": now,
        },
        {   # 4 — discounted product with dates
            "_id": ObjectId(),
            "name": "Test Discounted Product",
            "sku": "TST-004",
            "price": 20.00,
            "discount_price": 15.00,
            "discount_start": datetime(2026, 1, 1, tzinfo=timezone.utc),
            "discount_end": datetime(2026, 12, 31, tzinfo=timezone.utc),
            "category": "vitamina",
            "image_url": "https://example.r2.dev/products/test4.jpg",
            "images": ["https://example.r2.dev/products/test4.jpg"],
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        },
        {   # 5 — product with no images
            "_id": ObjectId(),
            "name": "Test No Image Product",
            "sku": "TST-005",
            "price": 3.50,
            "category": "bebe",
            "image_url": "",
            "images": [],
            "is_deleted": False,
            "created_at": now,
            "updated_at": now,
        },
    ]


# ── backup logic (copy of backup_full.py without the --confirm-production guard) ─

def _run_backup_on(db, backup_dir):
    """Run the backup_full.py logic against an arbitrary db/dir."""
    # Import the serialiser from the actual backup script
    from scripts.backup_full import _serialize, _build_image_inventory

    all_docs = list(db.products.find({}))
    serialised = [_serialize(doc) for doc in all_docs]

    active  = [d for d in serialised if not d.get("is_deleted")]
    deleted = [d for d in serialised if d.get("is_deleted")]

    import pathlib, json as _json
    bp = pathlib.Path(backup_dir)

    with open(bp / "products_full.json", "w", encoding="utf-8") as f:
        _json.dump(active, f, ensure_ascii=False, indent=2)
    with open(bp / "deleted_products.json", "w", encoding="utf-8") as f:
        _json.dump(deleted, f, ensure_ascii=False, indent=2)

    inventory = _build_image_inventory(serialised)
    with open(bp / "image_inventory.json", "w", encoding="utf-8") as f:
        _json.dump(inventory, f, ensure_ascii=False, indent=2)

    return active, deleted, inventory


# ── main ──────────────────────────────────────────────────────────────────────

def main():
    mongo_uri = os.environ.get("MONGO_URI")
    if not mongo_uri:
        print("ERROR: MONGO_URI not set")
        sys.exit(1)

    test_uri = _swap_db(mongo_uri, "meldpharm_test")
    print(f"Test DB URI (credentials hidden): ...meldpharm_test")

    from pymongo import MongoClient
    client = MongoClient(test_uri)
    db = client["meldpharm_test"]

    # Ensure clean slate
    db.products.drop()

    products = _make_products()
    db.products.insert_many(products)
    print(f"\nInserted {len(products)} synthetic products into meldpharm_test.\n")

    backup_dir = tempfile.mkdtemp(prefix="meldpharm_test_backup_")
    print(f"Running backup into: {backup_dir}\n")

    active, deleted, inventory = _run_backup_on(db, backup_dir)

    # ── assertions ────────────────────────────────────────────────────────────
    print("Assertions:")

    # A1 — total count
    total_exported = len(active) + len(deleted)
    _assert("A1: all 5 products exported", total_exported == 5,
            f"got {total_exported}")

    # A2 — active / deleted split
    _assert("A2: 4 active products", len(active) == 4, f"got {len(active)}")
    _assert("A3: 1 deleted product in deleted_products.json", len(deleted) == 1,
            f"got {len(deleted)}")

    # A4 — deleted product is TST-003
    _assert("A4: deleted product SKU is TST-003",
            deleted[0].get("sku") == "TST-003",
            f"got {deleted[0].get('sku')}")

    # A5 — ObjectIds round-trip as {"$oid": "..."} strings
    all_exported = active + deleted
    ids_ok = all(
        isinstance(d.get("_id"), dict) and "$oid" in d["_id"]
        for d in all_exported
    )
    _assert("A5: ObjectIds serialised as {\"$oid\": \"...\"}", ids_ok)

    # A6 — datetimes preserved as {"$date": "..."}
    disc = next((d for d in active if d.get("sku") == "TST-004"), None)
    dates_ok = (
        disc is not None
        and isinstance(disc.get("discount_start"), dict)
        and "$date" in disc["discount_start"]
        and isinstance(disc.get("discount_end"), dict)
        and "$date" in disc["discount_end"]
    )
    _assert("A6: datetimes serialised as {\"$date\": \"...\"}", dates_ok,
            f"discount_start={disc.get('discount_start') if disc else 'NOT FOUND'}")

    # A7 — image inventory covers all 5
    _assert("A7: image inventory has 5 entries", len(inventory) == 5,
            f"got {len(inventory)}")

    # A8 — no-image product flagged
    no_img_entries = [e for e in inventory if "no_image" in e.get("flags", [])]
    _assert("A8: no-image product flagged in inventory",
            len(no_img_entries) >= 1,
            f"got {len(no_img_entries)}")

    # A9 — read back JSON files from disk and re-parse
    import pathlib, json as _json
    bp = pathlib.Path(backup_dir)
    for fname in ("products_full.json", "deleted_products.json", "image_inventory.json"):
        try:
            data = _json.loads((bp / fname).read_text(encoding="utf-8"))
            _assert(f"A9-{fname}: file parses to list", isinstance(data, list))
        except Exception as exc:
            _assert(f"A9-{fname}: file parses to list", False, str(exc))

    # A10 — variant product has 2 variants exported
    var_prod = next((d for d in active if d.get("sku") == "TST-002"), None)
    _assert("A10: variant product has 2 variants",
            var_prod is not None and len(var_prod.get("variants", [])) == 2,
            f"variants={var_prod.get('variants') if var_prod else 'NOT FOUND'}")

    # ── summary ───────────────────────────────────────────────────────────────
    print(f"\n{'='*50}")
    print(f"Results: {len(_PASS)} PASS, {len(_FAIL)} FAIL")
    if _FAIL:
        print("FAILED assertions:")
        for f in _FAIL:
            print(f"  - {f}")
    else:
        print("All assertions passed.")

    # ── cleanup ───────────────────────────────────────────────────────────────
    db.client.drop_database("meldpharm_test")
    client.close()
    shutil.rmtree(backup_dir)
    print(f"\nCleanup done: dropped meldpharm_test, deleted {backup_dir}")

    sys.exit(0 if not _FAIL else 1)


if __name__ == "__main__":
    main()
