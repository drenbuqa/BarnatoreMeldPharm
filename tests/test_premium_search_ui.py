from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "templates/base.html").read_text(encoding="utf-8")
SCRIPT = (ROOT / "static/js/premium-search.js").read_text(encoding="utf-8")
STYLES = (ROOT / "static/css/segments/premium-search.css").read_text(encoding="utf-8")


def test_shared_search_controller_is_loaded_for_both_header_inputs():
    assert "premium-search.css" in TEMPLATE
    assert "premium-search.js" in TEMPLATE
    assert 'id="premiumProductSearch"' in TEMPLATE
    assert 'id="premiumProductSearchMobile"' in TEMPLATE
    assert "Kërko produkte, brende..." in TEMPLATE


def test_search_privacy_and_request_safety_contract():
    assert "sessionStorage" in SCRIPT
    assert "localStorage" not in SCRIPT
    assert "AbortController" in SCRIPT
    assert "state.generation" in SCRIPT
    assert "generation !== state.generation" in SCRIPT
    assert "DEBOUNCE_MS = 190" in SCRIPT
    assert "requestDiscovery" in SCRIPT
    assert "abortRequests" in SCRIPT
    assert "include_count=1" in SCRIPT
    assert "d.total_count" in SCRIPT
    assert "cleanQuery" in SCRIPT
    assert "queryIdentity" in SCRIPT
    assert "lastRequestKind" in SCRIPT


def test_variant_safe_navigation_and_accessibility_contract():
    assert "product.product_url" in SCRIPT
    assert "aria-expanded" in SCRIPT
    assert "aria-live" in SCRIPT
    assert "'combobox'" in SCRIPT
    assert "ArrowDown" in SCRIPT and "ArrowUp" in SCRIPT and "Escape" in SCRIPT
    assert "Shto në shportë" not in SCRIPT


def test_mobile_history_focus_and_navigation_hardening_contract():
    assert "meldSearchOpen" in SCRIPT
    assert "history.pushState" in SCRIPT
    assert "state.suppressOpen" in SCRIPT
    assert "closingFromPopstate" in SCRIPT
    assert "ps-search-active" in SCRIPT
    assert "visualViewport" in SCRIPT
    assert "writeRecentSearches([])" in SCRIPT
    assert "input.addEventListener('click'" in SCRIPT
    assert "shouldBeMobile === state.mobile" in SCRIPT


def test_search_results_experience_assets_are_integrated():
    products = (ROOT / "templates/products.html").read_text(encoding="utf-8")
    results_script = (ROOT / "static/js/search-results.js").read_text(encoding="utf-8")
    main_script = (ROOT / "static/js/main.js").read_text(encoding="utf-8")
    assert "search-results.css" in products
    assert "search-results.js" in products
    assert "Rezultatet për “" in products
    assert "meld:shop-results" in results_script
    assert "meld:shop-results" in main_script
    assert "Pastro filtrat" in products
    assert "window.location.reload()" in results_script


def test_dynamic_listing_and_explore_preserve_server_variant_identity():
    main_script = (ROOT / "static/js/main.js").read_text(encoding="utf-8")
    assert "installVariantSafeDynamicCards" in main_script
    assert "product.product_url" in main_script
    assert "product.direct_add_variant_id" in main_script
    assert "product.direct_add_allowed" in main_script
    assert "this.dataset.variantId" in main_script
    assert "p.product_url" in TEMPLATE
    assert "p.direct_add_variant_id" in TEMPLATE
    assert "hpAddToCart(this,'${p.id}','${directVariantId}')" in TEMPLATE


def test_empty_state_and_image_fallback_contract():
    assert "Nuk u gjetën produkte" in SCRIPT
    assert "Shiko 0 produkte" not in SCRIPT
    assert "fallbackApplied" in SCRIPT
    assert "removeEventListener('error', imageFallback)" in SCRIPT
    assert "normalizeMeasurement" in SCRIPT


def test_responsive_overlay_and_safe_area_contract():
    assert "100dvh" in STYLES
    assert "env(safe-area-inset-top)" in STYLES
    assert "env(safe-area-inset-bottom)" in STYLES
    assert "prefers-reduced-motion" in STYLES
    assert "body.ps-search-active .mobile-bottom-nav" in STYLES
    assert ".ps-panel:not(.has-query) .ps-results-col" not in STYLES
