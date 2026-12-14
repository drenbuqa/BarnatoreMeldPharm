"""
Phase 3A test fixtures for the new product editor (v2).

Usage:
    python scripts/fixtures/editor_v2_fixtures.py --insert

Fixtures A–G cover seven scenarios. They are written to a local isolated
mongod and never to the production database.

Connection: mongodb://127.0.0.1:37017/meldpharm_test
(Start isolated mongod first: mongod --port 37017 --dbpath /tmp/mongo-test-37017)

Constraints (from Phase 3A):
    - Do NOT connect to the production database.
    - Never print credentials or connection strings.
    - Run only on the isolated mongod at port 37017.
"""

import sys, argparse, uuid
from datetime import datetime, timezone
from bson import ObjectId

try:
    from pymongo import MongoClient
except ImportError:
    print("pymongo is required: pip install pymongo")
    sys.exit(1)

ISOLATED_URI = "mongodb://127.0.0.1:37017/"
DB_NAME      = "meldpharm_test"


def _id():
    return ObjectId()


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def build_fixtures():
    """Return list of 7 fixture product dicts (A–G)."""

    # A — simple product, no variants, no images
    fixture_a = {
        "_id": _id(),
        "name": "[TEST-A] Produkt i thjeshtë pa imazhe",
        "brand": "TestBrand",
        "category": "Dermokozmetikë",
        "subcategory": "Krem fytyre",
        "description": "<p>Përshkrim test A.</p>",
        "how_to_use": "",
        "key_ingredients": "",
        "price": 12.50,
        "discount_price": None,
        "discount_from": None,
        "discount_until": None,
        "in_stock": True,
        "sku": "TEST-A-001",
        "barcode": None,
        "size": "50 ml",
        "images": [],
        "image_url": "",
        "variants": [],
        "option_groups": [],
        "is_best_seller": False,
        "is_pharmacist_choice": False,
        "featured": False,
        "variant_group": None,
        "is_deleted": False,
        "created_at": _now(),
        "display_order": 0.1,
    }

    # B — simple product with two images
    fixture_b = {
        "_id": _id(),
        "name": "[TEST-B] Produkt i thjeshtë me imazhe",
        "brand": "TestBrand",
        "category": "Suplemente & Vitamina",
        "subcategory": None,
        "description": "<p>Përshkrim test B.</p>",
        "how_to_use": "<ul><li>Aplikoni çdo mëngjes</li></ul>",
        "key_ingredients": "",
        "price": 24.99,
        "discount_price": 19.99,
        "discount_from": datetime(2025, 1, 1),
        "discount_until": datetime(2025, 12, 31),
        "in_stock": True,
        "sku": "TEST-B-001",
        "barcode": "1234567890123",
        "size": "30 kapsula",
        "images": [
            "https://images.barnatoremeldpharm.com/static/logo-icon.png",
            "https://images.barnatoremeldpharm.com/static/logo-icon.png",
        ],
        "image_url": "https://images.barnatoremeldpharm.com/static/logo-icon.png",
        "variants": [],
        "option_groups": [],
        "is_best_seller": True,
        "is_pharmacist_choice": False,
        "featured": True,
        "variant_group": None,
        "is_deleted": False,
        "created_at": _now(),
        "display_order": 0.2,
    }

    # C — multi-variant product: 2 sizes × 2 styles = 4 variants
    vid_c = [str(uuid.uuid4()) for _ in range(4)]
    fixture_c = {
        "_id": _id(),
        "name": "[TEST-C] Produkt me variante (madhësi × stil)",
        "brand": "TestBrand",
        "category": "Kujdes Personal & Higjienë",
        "subcategory": None,
        "description": "<p>Test C.</p>",
        "how_to_use": "",
        "key_ingredients": "",
        "price": None,
        "discount_price": None,
        "discount_from": None,
        "discount_until": None,
        "in_stock": True,
        "sku": None,
        "barcode": None,
        "size": None,
        "images": ["https://images.barnatoremeldpharm.com/static/logo-icon.png"],
        "image_url": "https://images.barnatoremeldpharm.com/static/logo-icon.png",
        "option_groups": [
            {"id": "og-1", "name": "Madhësia", "type": "volume",
             "values": [{"value": "200 ml"}, {"value": "400 ml"}]},
            {"id": "og-2", "name": "Tipi", "type": "other",
             "values": [{"value": "Normal"}, {"value": "Sensitive"}]},
        ],
        "variants": [
            {"id": vid_c[0], "attributes": {"Madhësia": "200 ml", "Tipi": "Normal"},
             "price": 10.00, "discount_price": None, "sku": "C-200N",
             "barcode": None, "in_stock": True, "color_hex": None,
             "variant_name": None, "images": [], "image_url": ""},
            {"id": vid_c[1], "attributes": {"Madhësia": "200 ml", "Tipi": "Sensitive"},
             "price": 11.00, "discount_price": None, "sku": "C-200S",
             "barcode": None, "in_stock": True, "color_hex": None,
             "variant_name": None, "images": [], "image_url": ""},
            {"id": vid_c[2], "attributes": {"Madhësia": "400 ml", "Tipi": "Normal"},
             "price": 18.00, "discount_price": 15.00, "sku": "C-400N",
             "barcode": None, "in_stock": True, "color_hex": None,
             "variant_name": None, "images": [], "image_url": ""},
            {"id": vid_c[3], "attributes": {"Madhësia": "400 ml", "Tipi": "Sensitive"},
             "price": 19.00, "discount_price": None, "sku": "C-400S",
             "barcode": None, "in_stock": False, "color_hex": None,
             "variant_name": None, "images": [], "image_url": ""},
        ],
        "is_best_seller": False,
        "is_pharmacist_choice": False,
        "featured": False,
        "variant_group": None,
        "is_deleted": False,
        "created_at": _now(),
        "display_order": 0.3,
    }

    # D — variant product with per-variant images (tests gallery tabs)
    vid_d = [str(uuid.uuid4()) for _ in range(2)]
    img = "https://images.barnatoremeldpharm.com/static/logo-icon.png"
    fixture_d = {
        "_id": _id(),
        "name": "[TEST-D] Variante me imazhe per-variant",
        "brand": "TestBrand",
        "category": "Dermokozmetikë",
        "subcategory": None,
        "description": "<p>Test D.</p>",
        "how_to_use": "",
        "key_ingredients": "",
        "price": None,
        "discount_price": None,
        "discount_from": None,
        "discount_until": None,
        "in_stock": True,
        "sku": None,
        "barcode": None,
        "size": None,
        "images": [img],
        "image_url": img,
        "option_groups": [
            {"id": "og-d1", "name": "Madhësia", "type": "volume",
             "values": [{"value": "50 ml"}, {"value": "100 ml"}]},
        ],
        "variants": [
            {"id": vid_d[0], "attributes": {"Madhësia": "50 ml"},
             "price": 15.00, "discount_price": None, "sku": "D-50",
             "barcode": "D000001", "in_stock": True, "color_hex": None,
             "variant_name": "50 ml Tube", "images": [img, img], "image_url": img},
            {"id": vid_d[1], "attributes": {"Madhësia": "100 ml"},
             "price": 25.00, "discount_price": 22.00, "sku": "D-100",
             "barcode": "D000002", "in_stock": True, "color_hex": None,
             "variant_name": "100 ml Tube", "images": [img], "image_url": img},
        ],
        "is_best_seller": True,
        "is_pharmacist_choice": True,
        "featured": False,
        "variant_group": "test-d-group",
        "is_deleted": False,
        "created_at": _now(),
        "display_order": 0.4,
    }

    # E — out-of-stock product, no variants
    fixture_e = {
        "_id": _id(),
        "name": "[TEST-E] Produkt pa stok",
        "brand": "TestBrand",
        "category": "Pajisje Mjekësore",
        "subcategory": None,
        "description": "",
        "how_to_use": "",
        "key_ingredients": "",
        "price": 55.00,
        "discount_price": None,
        "discount_from": None,
        "discount_until": None,
        "in_stock": False,
        "sku": "TEST-E-001",
        "barcode": None,
        "size": "1 cope",
        "images": [],
        "image_url": "",
        "variants": [],
        "option_groups": [],
        "is_best_seller": False,
        "is_pharmacist_choice": False,
        "featured": False,
        "variant_group": None,
        "is_deleted": False,
        "created_at": _now(),
        "display_order": 0.5,
    }

    # F — deleted product (soft-deleted), simple
    fixture_f = {
        "_id": _id(),
        "name": "[TEST-F] Produkt i fshirë",
        "brand": "TestBrand",
        "category": "Dermokozmetikë",
        "subcategory": None,
        "description": "<p>Fshirë.</p>",
        "how_to_use": "",
        "key_ingredients": "",
        "price": 8.00,
        "discount_price": None,
        "discount_from": None,
        "discount_until": None,
        "in_stock": True,
        "sku": "TEST-F-001",
        "barcode": None,
        "size": "100 ml",
        "images": [],
        "image_url": "",
        "variants": [],
        "option_groups": [],
        "is_best_seller": False,
        "is_pharmacist_choice": False,
        "featured": False,
        "variant_group": None,
        "is_deleted": True,
        "created_at": _now(),
        "display_order": 0.6,
    }

    # G — variant product with many variants (stress: 3 × 3 = 9 combos)
    vid_g = [str(uuid.uuid4()) for _ in range(9)]
    colors = ["E kuqe", "E gjelbër", "E kaltër"]
    sizes  = ["S", "M", "L"]
    gv = []
    for ci, color in enumerate(colors):
        for si, size in enumerate(sizes):
            idx = ci * 3 + si
            gv.append({
                "id": vid_g[idx],
                "attributes": {"Ngjyra": color, "Madhësia": size},
                "price": 20.00 + idx,
                "discount_price": None,
                "sku": f"G-{color[2]}{size}",
                "barcode": None,
                "in_stock": idx % 7 != 0,  # most in stock
                "color_hex": None,
                "variant_name": None,
                "images": [],
                "image_url": "",
            })
    fixture_g = {
        "_id": _id(),
        "name": "[TEST-G] Variante shumë (3×3=9)",
        "brand": "TestBrand",
        "category": "Kujdes Personal & Higjienë",
        "subcategory": None,
        "description": "<p>Test G stres.</p>",
        "how_to_use": "",
        "key_ingredients": "",
        "price": None,
        "discount_price": None,
        "discount_from": None,
        "discount_until": None,
        "in_stock": True,
        "sku": None,
        "barcode": None,
        "size": None,
        "images": [],
        "image_url": "",
        "option_groups": [
            {"id": "og-g1", "name": "Ngjyra", "type": "color",
             "values": [{"value": c} for c in colors]},
            {"id": "og-g2", "name": "Madhësia", "type": "other",
             "values": [{"value": s} for s in sizes]},
        ],
        "variants": gv,
        "is_best_seller": False,
        "is_pharmacist_choice": False,
        "featured": False,
        "variant_group": None,
        "is_deleted": False,
        "created_at": _now(),
        "display_order": 0.7,
    }

    return [fixture_a, fixture_b, fixture_c, fixture_d, fixture_e, fixture_f, fixture_g]


def build_demo_effaclar():
    """La Roche-Posay Effaclar Gel — 200 ml and 400 ml variants (Phase 3A.2 demo)."""
    vid_200 = str(uuid.uuid4())
    vid_400 = str(uuid.uuid4())

    # Placeholder image (Meld Pharm logo used in earlier fixtures)
    img = "https://images.unsplash.com/photo-1556228453-efd6c1ff04f6?w=400&q=80"

    return {
        "_id": ObjectId("7b2ea890fd2a7e6f14772b90"),
        "name": "[DEMO] La Roche-Posay Effaclar Gel 200ml / 400ml",
        "brand": "La Roche-Posay",
        "category": "Dermokozmetikë",
        "subcategory": "Pastrues për fytyrë",
        "product_type": "skincare",
        "attributes": {
            "prod_type_detail": "Pastrues",
            "skin_type": ["E kombinuar", "Yndyrore", "Me akneve"],
            "skin_concerns": ["Aknet", "Lytshat", "Poret e zgjeruara"],
            "texture": "Gjel",
            "application_zone": ["Fytyrë"],
            "fragrance": "Pa parfum",
            "active_ingredients": ["Zinc PCA", "Niacinamide"],
        },
        "description": "<p>Gel pastrues micellar për lëkurë të kombinuar dhe yndyrore. Largon papastërtitë, sebum-in e tepërt dhe makeup-in pa e irrituar lëkurën.</p>",
        "how_to_use": "<p>Aplikoni mbi lëkurë të njomur, masazhoni me lëvizje rrethore dhe shpëlajeni mirë me ujë të vakët. Përdorni dy herë në ditë.</p>",
        "key_ingredients": "<p><strong>Zinc PCA</strong> — rregullon prodhimin e sebumit. <strong>LHA</strong> — keratolitik i butë që largon qelizat e vdekura.</p>",
        "images": [img],
        "image_url": img,
        "price": 14.44,
        "discount_price": None,
        "in_stock": True,
        "option_groups": [
            {"label": "Madhësia", "options": ["200 ml", "400 ml"]}
        ],
        "variants": [
            {
                "id": vid_200,
                "name": "200 ml",
                "options": {"Madhësia": "200 ml"},
                "sku": "L1083",
                "barcode": "3337872413682",
                "price": 18.05,
                "discount_price": 14.44,
                "in_stock": True,
                "images": [img],
            },
            {
                "id": vid_400,
                "name": "400 ml",
                "options": {"Madhësia": "400 ml"},
                "sku": "L1991",
                "barcode": "3337872413699",
                "price": 26.30,
                "discount_price": 21.04,
                "in_stock": True,
                "images": [img],
            },
        ],
        "is_best_seller": True,
        "is_pharmacist_choice": True,
        "featured": False,
        "variant_group": "effaclar-gel",
        "is_deleted": False,
        "created_at": _now(),
        "display_order": 0.01,
    }


def insert_fixtures(collection):
    fixtures = build_fixtures()
    names = [f["name"] for f in fixtures]
    # Remove any existing test fixtures
    collection.delete_many({"name": {"$in": names}})
    result = collection.insert_many(fixtures)
    print(f"Inserted {len(result.inserted_ids)} fixtures.")
    for f in fixtures:
        print(f"  {f['name']} → {f['_id']}")

    # Insert demo product
    demo = build_demo_effaclar()
    collection.delete_many({"_id": demo["_id"]})
    collection.insert_one(demo)
    print(f"  {demo['name']} → {demo['_id']}")

    return result.inserted_ids


def print_fixture_ids(collection):
    for doc in collection.find({"name": {"$regex": r"^\[TEST-"}}, {"name": 1}):
        print(f"  {doc['_id']}  {doc['name']}")


def main():
    parser = argparse.ArgumentParser(description="Phase 3A test fixtures")
    parser.add_argument("--insert", action="store_true", help="Insert fixtures into isolated mongod")
    parser.add_argument("--list",   action="store_true", help="List existing test fixtures")
    parser.add_argument("--drop",   action="store_true", help="Drop all test fixtures")
    args = parser.parse_args()

    if not (args.insert or args.list or args.drop):
        parser.print_help()
        sys.exit(0)

    try:
        client = MongoClient(ISOLATED_URI, serverSelectionTimeoutMS=2000)
        client.server_info()
    except Exception as e:
        print(f"Cannot connect to isolated mongod at {ISOLATED_URI}")
        print(f"Start it first: mongod --port 37017 --dbpath /tmp/mongo-test-37017")
        sys.exit(1)

    db  = client[DB_NAME]
    col = db["products"]

    if args.insert:
        insert_fixtures(col)
    elif args.list:
        print_fixture_ids(col)
    elif args.drop:
        result = col.delete_many({"name": {"$regex": r"^\[TEST-"}})
        print(f"Dropped {result.deleted_count} test fixtures.")


if __name__ == "__main__":
    main()
