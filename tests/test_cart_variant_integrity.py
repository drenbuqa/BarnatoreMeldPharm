from flask import Flask
from flask_login import LoginManager

import routes.cart as cart_module


def _client(monkeypatch, product):
    app = Flask(__name__)
    app.secret_key = "test"
    login = LoginManager(app)
    login.user_loader(lambda _user_id: None)
    app.register_blueprint(cart_module.cart_bp)
    monkeypatch.setattr(cart_module.Product, "get_by_id", staticmethod(lambda _id: product))
    monkeypatch.setattr(cart_module, "log_event", lambda *a, **k: None)
    monkeypatch.setattr(cart_module, "calculate_cart_totals", lambda *a, **k: (10, 1, 0, 0, 10))
    monkeypatch.setattr(cart_module, "get_wishlist_count", lambda: 0)
    return app.test_client()


def test_cart_rejects_missing_variant(monkeypatch):
    product = {"_id": "p1", "price": 10, "variants": [{"id": "v1", "price": 10, "in_stock": True}]}
    response = _client(monkeypatch, product).post(
        "/cart/add/p1", headers={"X-Requested-With": "XMLHttpRequest"}
    )
    assert response.status_code == 409


def test_cart_rejects_invalid_or_out_of_stock_variant(monkeypatch):
    product = {"_id": "p1", "price": 10, "variants": [{"id": "v1", "price": 10, "in_stock": False}]}
    client = _client(monkeypatch, product)
    assert client.post("/cart/add/p1", data={"variant_id": "missing"}, headers={"X-Requested-With": "XMLHttpRequest"}).status_code == 409
    assert client.post("/cart/add/p1", data={"variant_id": "v1"}, headers={"X-Requested-With": "XMLHttpRequest"}).status_code == 409


def test_cart_preserves_selected_variant_and_quantity(monkeypatch):
    product = {"_id": "p1", "name": "Example", "price": 10,
               "variants": [{"id": "v400", "price": 26.3, "in_stock": True}]}
    client = _client(monkeypatch, product)
    response = client.post("/cart/add/p1", data={"variant_id": "v400", "quantity": "2"},
                           headers={"X-Requested-With": "XMLHttpRequest"})
    assert response.status_code == 200
    assert response.get_json()["success"] is True
    with client.session_transaction() as session:
        assert session["cart"] == {"p1||v400": 2}
