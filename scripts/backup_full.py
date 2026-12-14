"""
Full product backup script for Meld Pharm.

Usage:
    python scripts/backup_full.py --confirm-production
    python scripts/backup_full.py --confirm-production --verify ./backups/2024-01-15T12-00-00/

Requires:
    MONGO_URI environment variable pointing to the MongoDB instance.

R2 image backup (not implemented here — requires rclone or aws CLI):
    # Install rclone and configure with Cloudflare R2 credentials:
    #   rclone config  (add an S3-compatible remote pointing to your R2 bucket)
    # Then sync:
    #   rclone sync r2:your-bucket-name ./backups/<timestamp>/r2-images/ --progress
    #
    # Or using the AWS CLI with R2 endpoint:
    #   aws s3 sync s3://your-bucket-name ./backups/<timestamp>/r2-images/ \
    #       --endpoint-url https://<account-id>.r2.cloudflarestorage.com
    #
    # Never store R2 credentials in this file. Use environment variables:
    #   AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY (or rclone config file).
"""

import os
import sys
import json
import argparse
from datetime import datetime, timezone
from pathlib import Path


def _require_flag(args):
    if not args.confirm_production:
        print("ERROR: You must pass --confirm-production to run this script.")
        print("This guard prevents accidental runs against the production database.")
        sys.exit(1)


def _serialize(obj):
    """Recursively convert MongoDB-specific types to JSON-serialisable form."""
    from bson import ObjectId
    if isinstance(obj, ObjectId):
        return {"$oid": str(obj)}
    if isinstance(obj, datetime):
        return {"$date": obj.replace(tzinfo=timezone.utc).isoformat()}
    if isinstance(obj, dict):
        return {k: _serialize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_serialize(item) for item in obj]
    return obj


def _is_external_url(url: str) -> bool:
    if not url:
        return False
    return not (
        "r2.dev" in url
        or "imagedelivery.net" in url
        or "res.cloudinary.com" in url
    )


def _build_image_inventory(products: list[dict]) -> list[dict]:
    inventory = []
    for p in products:
        entry = {
            "id": p.get("_id", {}).get("$oid", "") if isinstance(p.get("_id"), dict) else str(p.get("_id", "")),
            "name": p.get("name", ""),
            "image_url": p.get("image_url", ""),
            "images": p.get("images", []),
            "flags": [],
        }
        if not entry["image_url"] and not entry["images"]:
            entry["flags"].append("no_image")
        if entry["image_url"] and _is_external_url(entry["image_url"]):
            entry["flags"].append("external_main_image")
        external_extras = [u for u in entry["images"] if _is_external_url(u)]
        if external_extras:
            entry["flags"].append(f"external_extra_images:{len(external_extras)}")
        inventory.append(entry)
    return inventory


def run_backup(args):
    _require_flag(args)

    mongo_uri = os.environ.get("MONGO_URI")
    if not mongo_uri:
        print("ERROR: MONGO_URI environment variable is not set.")
        sys.exit(1)

    from pymongo import MongoClient
    client = MongoClient(mongo_uri)
    db = client.get_default_database()

    timestamp = datetime.utcnow().strftime("%Y-%m-%dT%H-%M-%S")
    backup_dir = Path("./backups") / timestamp
    backup_dir.mkdir(parents=True, exist_ok=True)

    print(f"Backup directory: {backup_dir}")

    all_docs = list(db.products.find({}))
    serialised = [_serialize(doc) for doc in all_docs]

    active = [d for d in serialised if not d.get("is_deleted")]
    deleted = [d for d in serialised if d.get("is_deleted")]

    # Write full exports
    products_file = backup_dir / "products_full.json"
    with open(products_file, "w", encoding="utf-8") as f:
        json.dump(active, f, ensure_ascii=False, indent=2)

    deleted_file = backup_dir / "deleted_products.json"
    with open(deleted_file, "w", encoding="utf-8") as f:
        json.dump(deleted, f, ensure_ascii=False, indent=2)

    # Image inventory
    inventory = _build_image_inventory(serialised)
    inventory_file = backup_dir / "image_inventory.json"
    with open(inventory_file, "w", encoding="utf-8") as f:
        json.dump(inventory, f, ensure_ascii=False, indent=2)

    # Summary
    no_image = sum(1 for e in inventory if "no_image" in e["flags"])
    external = sum(1 for e in inventory if any("external" in fl for fl in e["flags"]))

    print(f"\nBackup complete:")
    print(f"  Total products:   {len(serialised)}")
    print(f"  Active:           {len(active)}")
    print(f"  Deleted:          {len(deleted)}")
    print(f"  No image:         {no_image}")
    print(f"  External images:  {external}")
    print(f"\nFiles written:")
    print(f"  {products_file}")
    print(f"  {deleted_file}")
    print(f"  {inventory_file}")

    client.close()


def run_verify(args):
    backup_path = Path(args.verify)
    if not backup_path.exists():
        print(f"ERROR: Backup directory not found: {backup_path}")
        sys.exit(1)

    errors = []

    for fname in ("products_full.json", "deleted_products.json", "image_inventory.json"):
        fpath = backup_path / fname
        if not fpath.exists():
            errors.append(f"Missing file: {fpath}")
            continue
        try:
            with open(fpath, encoding="utf-8") as f:
                data = json.load(f)
            print(f"  {fname}: {len(data)} records — OK")
        except Exception as e:
            errors.append(f"Parse error in {fname}: {e}")

    if errors:
        print("\nVerification FAILED:")
        for e in errors:
            print(f"  ERROR: {e}")
        sys.exit(1)
    else:
        print("\nVerification passed.")


def main():
    parser = argparse.ArgumentParser(description="Full product backup for Meld Pharm.")
    parser.add_argument(
        "--confirm-production",
        action="store_true",
        help="Required flag — confirms you intend to run against the production database.",
    )
    parser.add_argument(
        "--verify",
        metavar="BACKUP_DIR",
        help="Verify an existing backup directory instead of creating a new one.",
    )
    args = parser.parse_args()

    if args.verify:
        run_verify(args)
    else:
        run_backup(args)


if __name__ == "__main__":
    main()
