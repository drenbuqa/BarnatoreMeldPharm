"""Isolated integration coverage for the unified product editor.

These tests deliberately refuse to run unless MONGO_URI points at the local
port reserved for editor fixtures. They must never operate on live catalogue
records.
"""

from copy import deepcopy
from datetime import datetime
from urllib.parse import urlparse

import pytest
from bson import ObjectId


@pytest.fixture(scope="module")
def editor_app():
    from app import app
    from models.db import mongo

    parsed = urlparse(app.config["MONGO_URI"])
    assert parsed.hostname in {"127.0.0.1", "localhost"}
    assert parsed.port == 37017

    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    mongo.db.products.delete_many({"_editor_integration_test": True})
    mongo.db.users.delete_many({"_editor_integration_test": True})
    admin_id = mongo.db.users.insert_one({
        "username": "editor-integration-admin",
        "email": "editor-integration@example.invalid",
        "password": "unused",
        "is_admin": True,
        "_editor_integration_test": True,
    }).inserted_id

    yield app, mongo, admin_id

    mongo.db.products.delete_many({"_editor_integration_test": True})
    mongo.db.users.delete_many({"_editor_integration_test": True})


@pytest.fixture()
def admin_client(editor_app):
    app, _mongo, admin_id = editor_app
    client = app.test_client()
    with client.session_transaction() as session:
        session["_user_id"] = str(admin_id)
        session["_fresh"] = True
    return client


def _full_payload(**overrides):
    payload = {
        "scope": "full",
        "name": "Integration Test Serum",
        "brand": "Test Brand",
        "category": "Dermokozmetikë",
        "subcategory": "Kujdesi për Fytyrën",
        "product_type": "Serum",
        "attribute_group": "",
        "has_variants": True,
        "size": "30 ml",
        "sku": "TEST-SERUM-30",
        "barcode": "0000000000001",
        "price": 19.9,
        "discount_price": 15.9,
        "discount_from": "2026-12-01",
        "discount_until": "2026-12-31",
        "in_stock": True,
        "option_groups": [{"name": "Vëllimi", "values": ["30 ml", "50 ml"]}],
        "variants": [
            {"id": "variant-30", "attributes": {"Vëllimi": "30 ml"},
             "price": 19.9, "discount_price": 15.9, "in_stock": True,
             "sku": "TEST-30", "barcode": "1000000000001",
             "images": ["https://example.invalid/30-front.jpg"]},
            {"id": "variant-50", "attributes": {"Vëllimi": "50 ml"},
             "price": 25.9, "discount_price": None, "in_stock": False,
             "sku": "TEST-50", "barcode": "1000000000002",
             "images": ["https://example.invalid/50-front.jpg"]},
        ],
        "images": [
            "https://example.invalid/shared-front.jpg",
            "https://example.invalid/shared-back.jpg",
        ],
        "image_alts": ["Pamja përpara", "Pamja prapa"],
        "variant_images": {
            "variant-30": ["https://example.invalid/30-front.jpg"],
            "variant-50": ["https://example.invalid/50-front.jpg"],
        },
        "description": "<p>Përshkrimi i produktit.</p>",
        "how_to_use": "<p>Përdoreni një herë në ditë.</p>",
        "key_ingredients": "<p>Niacinamide.</p>",
        "full_ingredients": "<p>Aqua, Niacinamide.</p>",
        "attributes": {"Lloji i lëkurës": ["E ndjeshme"]},
        "sources": [{"url": "https://example.invalid/source", "label": "Burimi"}],
        "is_best_seller": True,
        "is_pharmacist_choice": True,
        "featured": True,
        "is_limited": True,
        "is_new": True,
        "is_on_sale": True,
        "is_bundle": False,
        "variant_group": "integration-serum",
        "return_url": "/admin/products?q=serum&page=2#prod-test",
    }
    payload.update(overrides)
    return payload


def test_normal_entry_points_use_unified_editor_and_legacy_is_controlled(admin_client):
    response = admin_client.get("/admin/product/new?next=/admin/products?q=serum")
    assert response.status_code == 302
    assert "/admin/product/new-v2" in response.location

    unified = admin_client.get("/admin/product/new-v2?next=/admin/products?q=serum")
    assert unified.status_code == 200
    assert b'id="peWrap"' in unified.data
    assert b"Editori i Ri" not in unified.data
    assert b"/admin/products?q=serum" in unified.data

    legacy = admin_client.get("/admin/product/new?legacy=1")
    assert legacy.status_code == 200
    assert b'id="peWrap"' not in legacy.data


def test_create_simple_product_save_and_reopen(admin_client, editor_app):
    _app, mongo, _admin_id = editor_app
    payload = _full_payload(
        name="Integration Simple Product",
        has_variants=False,
        option_groups=[],
        variants=[],
        variant_images={},
        sku="SIMPLE-001",
        barcode="2000000000001",
        _editor_integration_test=True,
    )
    # Marker is set after creation because the save API intentionally accepts
    # only known editor fields.
    response = admin_client.post("/admin/product/save-v2", json=payload)
    assert response.status_code == 200
    body = response.get_json()
    assert body["ok"] is True
    product_id = ObjectId(body["product_id"])
    mongo.db.products.update_one({"_id": product_id}, {"$set": {"_editor_integration_test": True}})

    saved = mongo.db.products.find_one({"_id": product_id})
    assert saved["has_variants"] is False
    assert saved["sku"] == "SIMPLE-001"
    assert saved["barcode"] == "2000000000001"
    assert saved["images"] == payload["images"]
    assert saved["description"] == payload["description"]
    assert admin_client.get(f"/admin/product/edit-v2/{product_id}").status_code == 200


def test_no_change_edit_preserves_full_existing_product(admin_client, editor_app):
    _app, mongo, _admin_id = editor_app
    payload = _full_payload()
    original = deepcopy(payload)
    original.pop("scope")
    original.pop("return_url")
    original.update({
        "labels": ["best_seller", "new", "sale"],
        "legacy_catalogue_code": "KEEP-ME",
        "created_at": datetime(2025, 1, 2, 3, 4, 5),
        "discount_from": datetime(2026, 12, 1),
        "discount_until": datetime(2026, 12, 31),
        "is_deleted": False,
        "_editor_integration_test": True,
    })
    product_id = mongo.db.products.insert_one(original).inserted_id

    editor = admin_client.get(
        f"/admin/product/edit/{product_id}?next=/admin/products?q=serum&page=2"
    )
    assert editor.status_code == 302
    assert f"/admin/product/edit-v2/{product_id}" in editor.location
    assert "next=" in editor.location

    before = mongo.db.products.find_one({"_id": product_id})
    response = admin_client.post(f"/admin/product/save-v2/{product_id}", json=payload)
    assert response.status_code == 200
    assert response.get_json()["ok"] is True
    after = mongo.db.products.find_one({"_id": product_id})

    preserved_fields = (
        "name", "brand", "category", "subcategory", "product_type",
        "size", "sku", "barcode", "price", "discount_price", "in_stock",
        "discount_from", "discount_until",
        "option_groups", "variants", "images", "image_alts", "variant_images",
        "description", "how_to_use", "key_ingredients", "full_ingredients",
        "attributes", "sources", "is_best_seller", "is_pharmacist_choice",
        "featured", "is_limited", "is_new", "is_on_sale", "is_bundle",
        "variant_group", "labels", "legacy_catalogue_code", "created_at",
    )
    for field in preserved_fields:
        assert after.get(field) == before.get(field), field

    reopened = admin_client.get(f"/admin/product/edit-v2/{product_id}")
    assert reopened.status_code == 200
    assert b"Integration Test Serum" in reopened.data

    detail = admin_client.get(f"/product/{product_id}")
    assert detail.status_code == 200
    assert b"Integration Test Serum" in detail.data
    assert "Përshkrimi i produktit.".encode() in detail.data
