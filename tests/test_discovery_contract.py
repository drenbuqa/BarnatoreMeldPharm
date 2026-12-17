"""Route-level discovery contract tests with an in-memory collection stub."""
from types import SimpleNamespace

from bson import ObjectId
from flask import Flask

import routes.main as main_module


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


def test_search_route_returns_authoritative_323_count_with_16_item_page(monkeypatch):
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
    assert payload["total_count"] == 323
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
