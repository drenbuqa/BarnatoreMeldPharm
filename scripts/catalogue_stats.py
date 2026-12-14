"""
Read-only catalogue statistics script for Meld Pharm.

Usage:
    python scripts/catalogue_stats.py --confirm-production
    python scripts/catalogue_stats.py --confirm-production --json-only

Requires:
    MONGO_URI environment variable pointing to the MongoDB instance.
"""

import os
import sys
import json
import argparse
from collections import Counter, defaultdict


def _require_flag(args):
    if not args.confirm_production:
        print("ERROR: You must pass --confirm-production to run this script.")
        print("This guard prevents accidental runs against the production database.")
        sys.exit(1)


def _str_id(doc):
    from bson import ObjectId
    oid = doc.get("_id")
    return str(oid) if oid else ""


def run_stats(args):
    _require_flag(args)

    mongo_uri = os.environ.get("MONGO_URI")
    if not mongo_uri:
        print("ERROR: MONGO_URI environment variable is not set.")
        sys.exit(1)

    from pymongo import MongoClient
    client = MongoClient(mongo_uri)
    db = client.get_default_database()

    # Import CATEGORIES for validation
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    try:
        from models.categories import CATEGORIES
        valid_categories = set(CATEGORIES.keys())
        valid_subcategories = {sub for subs in CATEGORIES.values() for sub in subs}
    except ImportError:
        CATEGORIES = {}
        valid_categories = set()
        valid_subcategories = set()

    all_docs = list(db.products.find({}))
    active_docs = [d for d in all_docs if not d.get("is_deleted")]
    deleted_docs = [d for d in all_docs if d.get("is_deleted")]

    # ── Variant structure ─────────────────────────────────────────────────────
    no_variants = sum(1 for d in active_docs if not d.get("option_groups") and not d.get("variants"))
    one_group   = sum(1 for d in active_docs if len(d.get("option_groups") or []) == 1)
    multi_group = sum(1 for d in active_docs if len(d.get("option_groups") or []) > 1)

    # ── Missing content fields ────────────────────────────────────────────────
    no_description   = sum(1 for d in active_docs if not (d.get("description") or "").strip())
    no_how_to_use    = sum(1 for d in active_docs if not (d.get("how_to_use") or "").strip())
    no_key_ingr      = sum(1 for d in active_docs if not (d.get("key_ingredients") or "").strip())

    # ── Image coverage ────────────────────────────────────────────────────────
    no_image         = sum(1 for d in active_docs if not d.get("image_url") and not d.get("images"))
    one_image        = sum(1 for d in active_docs if len(d.get("images") or []) <= 1 and d.get("image_url"))

    # ── SKU analysis ─────────────────────────────────────────────────────────
    missing_product_sku = []
    all_skus = []  # (sku, product_id, level)

    for d in active_docs:
        pid = _str_id(d)
        sku = (d.get("sku") or "").strip()
        if not sku:
            missing_product_sku.append(pid)
        else:
            all_skus.append((sku, pid, "product"))

        for v in (d.get("variants") or []):
            vsku = (v.get("sku") or "").strip()
            if vsku:
                all_skus.append((vsku, pid, "variant"))

    sku_counts = Counter(s for s, _, _ in all_skus)
    duplicate_skus = {sku: cnt for sku, cnt in sku_counts.items() if cnt > 1}

    # ── Price checks ─────────────────────────────────────────────────────────
    zero_or_null_price = [d for d in active_docs if not d.get("price")]
    variant_price_outliers = []

    for d in active_docs:
        prod_price = float(d.get("price") or 0)
        if prod_price <= 0:
            continue
        for v in (d.get("variants") or []):
            vp = v.get("price")
            if vp is None:
                continue
            vp = float(vp)
            if vp > 0 and abs(vp - prod_price) / prod_price > 0.20:
                variant_price_outliers.append({
                    "product_id": _str_id(d),
                    "product_name": d.get("name", ""),
                    "product_price": prod_price,
                    "variant_price": vp,
                    "variant_id": v.get("id", ""),
                    "attributes": v.get("attributes", {}),
                })

    # ── Category validation ───────────────────────────────────────────────────
    stale_categories = []
    for d in active_docs:
        cat = d.get("category", "")
        sub = d.get("subcategory", "")
        if valid_categories and cat and cat not in valid_categories:
            stale_categories.append({"id": _str_id(d), "name": d.get("name", ""), "category": cat})
        elif valid_subcategories and sub and sub not in valid_subcategories:
            stale_categories.append({"id": _str_id(d), "name": d.get("name", ""), "subcategory": sub})

    # ── Brand distribution ───────────────────────────────────────────────────
    brand_counts = Counter(
        (d.get("brand") or "(unset)").strip() for d in active_docs
    )

    # ── Category distribution ─────────────────────────────────────────────────
    category_counts = Counter(d.get("category", "(unset)") for d in active_docs)
    subcategory_counts = Counter(
        (d.get("category", "(unset)"), d.get("subcategory", "(unset)"))
        for d in active_docs
    )

    stats = {
        "totals": {
            "total": len(all_docs),
            "active": len(active_docs),
            "deleted": len(deleted_docs),
        },
        "variant_structure": {
            "no_variants": no_variants,
            "one_option_group": one_group,
            "multiple_option_groups": multi_group,
        },
        "content_completeness": {
            "no_description": no_description,
            "no_how_to_use": no_how_to_use,
            "no_key_ingredients": no_key_ingr,
        },
        "image_coverage": {
            "no_image": no_image,
            "only_one_image": one_image,
        },
        "sku_health": {
            "missing_product_sku_count": len(missing_product_sku),
            "duplicate_sku_count": len(duplicate_skus),
            "duplicate_skus": duplicate_skus,
            "sample_missing_product_skus": missing_product_sku[:10],
        },
        "price_health": {
            "zero_or_null_price_count": len(zero_or_null_price),
            "variant_price_outliers_gt20pct_count": len(variant_price_outliers),
            "variant_price_outlier_sample": variant_price_outliers[:5],
        },
        "category_health": {
            "stale_category_count": len(stale_categories),
            "stale_category_sample": stale_categories[:10],
        },
        "brand_distribution": {
            brand: cnt for brand, cnt in brand_counts.most_common()
        },
        "category_distribution": {
            cat: cnt for cat, cnt in category_counts.most_common()
        },
        "subcategory_distribution": {
            f"{cat} / {sub}": cnt
            for (cat, sub), cnt in subcategory_counts.most_common()
        },
    }

    client.close()

    if args.json_only:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return

    # ── Human-readable output ─────────────────────────────────────────────────
    print("=" * 60)
    print("MELD PHARM — CATALOGUE STATISTICS")
    print("=" * 60)

    t = stats["totals"]
    print(f"\nTotals:  {t['total']} products  ({t['active']} active, {t['deleted']} deleted)")

    vs = stats["variant_structure"]
    print(f"\nVariant structure (active):")
    print(f"  No variants:          {vs['no_variants']}")
    print(f"  1 option group:       {vs['one_option_group']}")
    print(f"  Multiple option groups: {vs['multiple_option_groups']}")

    cc = stats["content_completeness"]
    print(f"\nContent completeness (active):")
    print(f"  No description:       {cc['no_description']}")
    print(f"  No how_to_use:        {cc['no_how_to_use']}")
    print(f"  No key_ingredients:   {cc['no_key_ingredients']}")

    ic = stats["image_coverage"]
    print(f"\nImage coverage (active):")
    print(f"  No image at all:      {ic['no_image']}")
    print(f"  Only one image:       {ic['only_one_image']}")

    sk = stats["sku_health"]
    print(f"\nSKU health (active):")
    print(f"  Missing product SKU:  {sk['missing_product_sku_count']}")
    print(f"  Duplicate SKUs:       {sk['duplicate_sku_count']}")
    if sk["duplicate_skus"]:
        for sku, cnt in list(sk["duplicate_skus"].items())[:5]:
            print(f"    '{sku}' appears {cnt}×")

    ph = stats["price_health"]
    print(f"\nPrice health (active):")
    print(f"  Price = 0 or None:    {ph['zero_or_null_price_count']}")
    print(f"  Variant price >20% off product price: {ph['variant_price_outliers_gt20pct_count']}")

    ch = stats["category_health"]
    print(f"\nCategory health (active):")
    print(f"  Stale category strings: {ch['stale_category_count']}")

    print(f"\nBrand distribution (active, top 20 by count):")
    for i, (brand, cnt) in enumerate(stats["brand_distribution"].items()):
        if i >= 20:
            print(f"       ... (see --json-only for full list)")
            break
        print(f"  {cnt:4d}  {brand}")

    print(f"\nCategory distribution (active, descending):")
    for cat, cnt in stats["category_distribution"].items():
        print(f"  {cnt:4d}  {cat}")

    print(f"\nSubcategory distribution (active, descending, top 20):")
    for i, (key, cnt) in enumerate(stats["subcategory_distribution"].items()):
        if i >= 20:
            print(f"       ... (see --json-only for full list)")
            break
        print(f"  {cnt:4d}  {key}")

    print("\nDone.")


def main():
    parser = argparse.ArgumentParser(description="Read-only catalogue statistics for Meld Pharm.")
    parser.add_argument(
        "--confirm-production",
        action="store_true",
        help="Required flag — confirms you intend to run against the production database.",
    )
    parser.add_argument(
        "--json-only",
        action="store_true",
        help="Output JSON only (for scripted use).",
    )
    args = parser.parse_args()
    run_stats(args)


if __name__ == "__main__":
    main()
