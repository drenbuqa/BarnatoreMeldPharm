"""Route-level discovery contract tests with an in-memory collection stub."""
from types import SimpleNamespace

from bson import ObjectId
from flask import Flask

import routes.main as main_module
import models.product as product_module


class _Cursor:
    def __init__(self, rows):
        self.rows = rows

    def limit(self, size):
        self.rows = self.rows[:size]
        return self

    def __iter__(self):
        return iter(self.rows)


class _Products:
    def __init__(self, rows, total):
        self.rows = rows
        self.total = total

    def count_documents(self, query):
        return self.total

    def find(self, query, projection=None):
        return _Cursor(list(self.rows))


def _rows(count=16):
    return [{
        "_id": ObjectId(), "name": f"Serum {index}", "brand": "Brand",
        "category": "Dermokozmetikë", "subcategory": "Kujdesi për Fytyrën",
        "description": "Serum", "price": 10.0, "discount_price": None,
        "image_url": None, "size": "30 ml", "in_stock": True,
        "discovery_metadata": {"status": "suggested", "values": {"skin_type": ["E ndjeshme"]}},
    } for index in range(count)]


def test_search_route_returns_exact_ranked_count_with_16_item_page(monkeypatch):
    products = _Products(_rows(), total=323)
    monkeypatch.setattr(main_module, "mongo", SimpleNamespace(db=SimpleNamespace(products=products)))
    monkeypatch.setattr(main_module, "_apply_active_promo", lambda rows: rows)
    monkeypatch.setattr(main_module.Product, "_offer_is_active", staticmethod(lambda product: False))
    app = Flask(__name__)
    with app.test_request_context("/api/search?q=serum&limit=16&include_count=1"):
        response = main_module.search_api()
    payload = response.get_json()
    assert len(payload["products"]) == 16
    assert payload["page_size"] == 16
    assert payload["total_count"] == 16
    assert payload["search_version"] == "5d.1.2"
    assert payload["total_pages"] == 1
    assert all("discovery_metadata" not in product for product in payload["products"])


def test_legacy_search_consumers_still_receive_an_array(monkeypatch):
    products = _Products(_rows(3), total=3)
    monkeypatch.setattr(main_module, "mongo", SimpleNamespace(db=SimpleNamespace(products=products)))
    monkeypatch.setattr(main_module, "_apply_active_promo", lambda rows: rows)
    monkeypatch.setattr(main_module.Product, "_offer_is_active", staticmethod(lambda product: False))
    app = Flask(__name__)
    with app.test_request_context("/api/search?q=serum&limit=16"):
        response = main_module.search_api()
    assert isinstance(response.get_json(), list)


def test_search_api_and_product_listing_share_variant_and_filter_results(monkeypatch):
    rows = [{
        "_id": ObjectId(), "name": "Example", "brand": "Brand", "category": "Test",
        "subcategory": "Test", "price": 18.05, "in_stock": True,
        "variants": [
            {"id":"v200", "attributes":{"Volume":"200 ml"}, "price":18.05, "in_stock":True},
            {"id":"v400", "attributes":{"Volume":"400 ml"}, "price":26.30, "in_stock":True},
        ],
    }]
    collection = _Products(rows, total=1)
    db = SimpleNamespace(products=collection)
    monkeypatch.setattr(main_module, "mongo", SimpleNamespace(db=db))
    monkeypatch.setattr(product_module, "mongo", SimpleNamespace(db=db))
    monkeypatch.setattr(product_module.Product, "revert_expired_offers", staticmethod(lambda: None))
    app = Flask(__name__)
    with app.test_request_context("/api/search?q=Example%20400ml&limit=16&include_count=1"):
        api_payload = main_module.search_api().get_json()
    listing, _, total = product_module.Product.get_paginated(
        page=1, per_page=16, search_query="Example 400ml", min_price=25,
    )
    assert api_payload["total_count"] == total == 1
    assert api_payload["products"][0]["matched_variant"]["id"] == "v400"
    assert listing[0]["matched_variant"]["id"] == "v400"
    assert listing[0]["price"] == api_payload["products"][0]["price"] == 26.30


def test_search_api_exposes_correction_and_literal_original_override(monkeypatch):
    rows = [{
        "_id": ObjectId(), "name": "Effaclar Duo+M", "brand": "La Roche-Posay",
        "category": "Dermokozmetikë", "subcategory": "Kundër Akneve",
        "price": 25.7, "in_stock": True,
    }]
    products = _Products(rows, total=1)
    monkeypatch.setattr(main_module, "mongo", SimpleNamespace(db=SimpleNamespace(products=products)))
    monkeypatch.setattr(main_module, "_apply_active_promo", lambda values: values)
    monkeypatch.setattr(main_module.Product, "_offer_is_active", staticmethod(lambda product: False))
    app = Flask(__name__)
    with app.test_request_context("/api/search?q=efaclar&limit=6&include_count=1"):
        corrected = main_module.search_api().get_json()
    with app.test_request_context("/api/search?q=efaclar&limit=6&include_count=1&original=1"):
        literal = main_module.search_api().get_json()
    assert corrected["total_count"] == 1
    assert corrected["corrected_query"] == "Effaclar"
    assert corrected["correction_applied"] is True
    assert literal["total_count"] == 0
    assert literal["literal_search"] is True
    assert literal["corrected_query"] is None


def test_search_api_only_broadens_safe_volume_suffixes(monkeypatch):
    rows = [{
        "_id": ObjectId(), "name": "Effaclar Gel", "brand": "La Roche-Posay",
        "category": "Dermokozmetikë", "subcategory": "Pastrues për fytyrë",
        "price": 18.05, "size": "400 ml", "in_stock": True,
    }]
    products = _Products(rows, total=1)
    monkeypatch.setattr(main_module, "mongo", SimpleNamespace(db=SimpleNamespace(products=products)))
    monkeypatch.setattr(main_module, "_apply_active_promo", lambda values: values)
    monkeypatch.setattr(main_module.Product, "_offer_is_active", staticmethod(lambda product: False))
    app = Flask(__name__)
    with app.test_request_context("/api/search?q=Effaclar%20750ml&include_count=1"):
        volume = main_module.search_api().get_json()
    with app.test_request_context("/api/search?q=Effaclar%20500mg&include_count=1"):
        strength = main_module.search_api().get_json()
    assert volume["total_count"] == 0
    assert volume["broader_query"] == "Effaclar"
    assert strength["total_count"] == 0
    assert strength["broader_query"] is None
