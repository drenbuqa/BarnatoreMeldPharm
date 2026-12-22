import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest


playwright = pytest.importorskip("playwright.sync_api")
ROOT = Path(__file__).resolve().parents[1]


PRODUCTS = [
    {
        "id": "p1", "name": "Effaclar Purifying Foaming Gel", "brand": "La Roche-Posay",
        "size": "400ml", "price": 26.3, "discount_price": 21.04,
        "image_url": "/missing.jpg", "product_url": "/product/p1?variant=v400",
    },
    {
        "id": "p2", "name": "Effaclar Duo+M", "brand": "La Roche-Posay",
        "size": "40ML", "price": 25.7, "discount_price": None,
        "image_url": "/missing.jpg", "product_url": "/product/p2",
    },
]


class SearchFixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            script = (ROOT / "static/js/premium-search.js").read_text(encoding="utf-8")
            styles = (ROOT / "static/css/segments/premium-search.css").read_text(encoding="utf-8")
            body = f"""<!doctype html><style>{styles}</style>
            <form><input id='premiumProductSearch'></form>
            <form><input id='premiumProductSearchMobile'></form>
            <nav class='mobile-bottom-nav'>Nav</nav><button id='chatbotFab'>Chat</button>
            <script>{script}</script>""".encode()
            return self._send(200, body, "text/html; charset=utf-8")
        if parsed.path == "/api/search":
            query = parse_qs(parsed.query).get("q", [""])[0]
            if query == "network-error":
                return self._send(503, b"{}", "application/json")
            if not query:
                payload = PRODUCTS
            elif query == "slow":
                time.sleep(0.35)
                payload = {"products": [{**PRODUCTS[0], "name": "Stale slow result"}], "total_count": 1, "matching_brands": [], "matching_categories": []}
            elif query == "fast":
                payload = {"products": [{**PRODUCTS[1], "name": "Current fast result"}], "total_count": 1, "matching_brands": [], "matching_categories": []}
            elif query == "none":
                payload = {"products": [], "total_count": 0, "matching_brands": [], "matching_categories": []}
            else:
                payload = {"products": PRODUCTS, "total_count": 12, "matching_brands": ["La Roche-Posay"], "matching_categories": ["Dermokozmetikë"]}
            return self._send(200, json.dumps(payload).encode(), "application/json")
        if parsed.path == "/static/img/placeholder.png":
            return self._send(200, b"", "image/png")
        return self._send(404, b"")

    def _send(self, status, body, content_type="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            # Expected when request-cancellation tests abort an in-flight response.
            pass

    def log_message(self, *_):
        pass


@pytest.fixture(scope="module")
def search_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), SearchFixtureHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as manager:
        browser = manager.chromium.launch(headless=True)
        yield browser
        browser.close()


def test_desktop_initial_live_keyboard_empty_and_error(browser, search_server):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(search_server)
    search = page.locator("#premiumProductSearch")
    search.focus()
    page.get_by_text("Produkte të zgjedhura").wait_for()
    search.fill("Effaclar")
    page.get_by_text("12 produkte", exact=True).wait_for()
    search.press("ArrowDown")
    assert page.locator(".ps-actionable.is-active").count() == 1
    search.fill("none")
    page.get_by_text("Nuk u gjetën produkte").wait_for()
    assert page.get_by_text("Shiko 0 produkte").count() == 0
    search.fill("network-error")
    page.get_by_role("button", name="Provo përsëri").wait_for()
    page.close()


def test_mobile_initial_history_removal_clear_and_visibility(browser, search_server):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(search_server)
    page.evaluate("sessionStorage.setItem('meldRecentSearches', JSON.stringify(['CeraVe','SPF 50']))")
    page.locator("#premiumProductSearchMobile").focus()
    page.get_by_text("Kërkimet e fundit").wait_for()
    assert page.get_by_text("Produkte të zgjedhura").is_visible()
    assert page.locator(".mobile-bottom-nav").evaluate("el => getComputedStyle(el).visibility") == "hidden"
    page.get_by_label("Hiq CeraVe").click()
    assert page.get_by_text("CeraVe", exact=True).count() == 0
    page.get_by_text("Pastro të gjitha").click()
    assert page.get_by_text("Kërkimet e fundit").count() == 0
    assert page.get_by_text("Produkte të zgjedhura").is_visible()
    page.get_by_label("Mbyll kërkimin").click()
    assert page.locator(".mobile-bottom-nav").evaluate("el => getComputedStyle(el).visibility") == "visible"
    page.close()


def test_mobile_back_focus_restore_variant_and_no_obscured_rows(browser, search_server):
    page = browser.new_page(viewport={"width": 320, "height": 480})
    page.goto(search_server)
    opener = page.locator("#premiumProductSearchMobile")
    opener.focus()
    overlay = page.locator(".ps-mobile-input")
    overlay.fill("Effaclar 400ml")
    page.get_by_text("12 produkte", exact=True).wait_for()
    assert 0 < page.locator(".ps-product").count() <= 3
    assert page.locator(".ps-product").first.get_attribute("href") == "/product/p1?variant=v400"
    assert "400 ml" in page.locator(".ps-product").first.inner_text()
    row_box = page.locator(".ps-product").last.bounding_box()
    action_box = page.locator(".ps-action-area").bounding_box()
    assert row_box["y"] + row_box["height"] <= action_box["y"]
    page.go_back()
    assert page.locator(".ps-panel").count() == 0
    assert page.url == f"{search_server}/"
    page.close()


def test_out_of_order_response_close_reopen_and_single_keyboard_step(browser, search_server):
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(search_server)
    search = page.locator("#premiumProductSearch")
    search.focus()
    search.fill("slow")
    page.wait_for_timeout(220)
    search.fill("fast")
    page.get_by_text("Current fast result").wait_for()
    page.wait_for_timeout(400)
    assert page.get_by_text("Stale slow result").count() == 0
    search.press("ArrowDown")
    assert page.locator(".ps-actionable.is-active").count() == 1
    assert page.locator(".ps-actionable").evaluate_all("els => els.findIndex(el => el.classList.contains('is-active'))") == 0
    search.press("Escape")
    assert page.locator(".ps-panel").count() == 0
    search.click()
    page.locator(".ps-panel").wait_for()
    page.close()


def test_whitespace_storage_failure_and_breakpoint_transition(browser, search_server):
    context = browser.new_context(viewport={"width": 1024, "height": 768})
    context.add_init_script("""
      Object.defineProperty(Storage.prototype, 'getItem', {value() { throw new Error('storage denied'); }});
      Object.defineProperty(Storage.prototype, 'setItem', {value() { throw new Error('storage denied'); }});
    """)
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(search_server)
    search = page.locator("#premiumProductSearch")
    search.focus()
    page.get_by_text("Produkte të zgjedhura").wait_for()
    search.fill("   ")
    page.get_by_text("Produkte të zgjedhura").wait_for()
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("document.querySelector('.ps-panel')?.getAttribute('aria-modal') === 'true'")
    assert page.locator(".ps-panel").get_attribute("aria-modal") == "true"
    page.set_viewport_size({"width": 1024, "height": 768})
    page.wait_for_function("document.querySelector('.ps-panel')?.getAttribute('aria-modal') === 'false'")
    assert page.locator(".ps-panel").get_attribute("aria-modal") == "false"
    assert errors == []
    context.close()


def test_retry_repeats_live_request_not_discovery(browser, search_server):
    page = browser.new_page(viewport={"width": 390, "height": 844})
    page.goto(search_server)
    page.locator("#premiumProductSearchMobile").focus()
    overlay = page.locator(".ps-mobile-input")
    overlay.fill("network-error")
    page.get_by_role("button", name="Provo përsëri").wait_for()
    requested = []
    page.on("request", lambda request: requested.append(request.url))
    page.get_by_role("button", name="Provo përsëri").click()
    page.get_by_role("button", name="Provo përsëri").wait_for()
    assert any("q=network-error" in url for url in requested)
    assert not any(url.endswith("/api/search?limit=12") for url in requested)
    page.close()


@pytest.mark.parametrize(
    "width,height",
    [
        (320, 568), (375, 667), (390, 844), (430, 932),
        (768, 1024), (1024, 768), (1280, 720), (1440, 900), (1920, 1080),
        (844, 390), (667, 375),
    ],
)
def test_search_panel_stays_inside_viewport_without_page_overflow(
    browser, search_server, width, height
):
    page = browser.new_page(viewport={"width": width, "height": height})
    page.goto(search_server)
    selector = "#premiumProductSearchMobile" if width <= 767 else "#premiumProductSearch"
    page.locator(selector).focus()
    page.locator(".ps-panel").wait_for()
    geometry = page.evaluate(
        """() => {
            const panel = document.querySelector('.ps-panel');
            const rect = panel.getBoundingClientRect();
            return {
                left: rect.left,
                top: rect.top,
                right: rect.right,
                bottom: rect.bottom,
                innerWidth,
                innerHeight,
                pageOverflow: document.documentElement.scrollWidth > innerWidth + 1,
            };
        }"""
    )
    assert geometry["left"] >= -1
    assert geometry["top"] >= -1
    assert geometry["right"] <= geometry["innerWidth"] + 1
    assert geometry["bottom"] <= geometry["innerHeight"] + 1
    assert geometry["pageOverflow"] is False
    page.close()
