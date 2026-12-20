from services.product_search import apply_match_display, interpret_query, normalize_text, search_products, serialize_match, split_query_phrases


def _product(identifier, name, **values):
    return {
        "_id": identifier, "name": name, "brand": values.pop("brand", "Brand"),
        "category": values.pop("category", "Dermokozmetike"),
        "subcategory": values.pop("subcategory", "Kujdesi per Fytyren"),
        "price": values.pop("price", 10), "in_stock": values.pop("in_stock", True),
        **values,
    }


def test_albanian_brand_and_measurement_normalization():
    assert normalize_text("  LËKURË,  për Çmim ") == "lekure per cmim"
    assert interpret_query("La Roche-Posay")["normalized"] == "la roche posay"
    assert interpret_query("larocheposay")["normalized"] == "la roche posay"
    assert interpret_query("Cera Ve")["normalized"] == "cerave"
    assert interpret_query("400 ml")["tokens"] == ["400ml"]
    assert interpret_query("SPF 50+")["tokens"] == ["spf50+"]
    assert interpret_query("0,5%")["tokens"] == ["0.5%"]
    assert interpret_query("10 x 10 ml")["tokens"] == ["10x10ml"]


def test_exact_identity_beats_secondary_signals_and_is_stable():
    exact = _product("1", "Effaclar Gel", brand="La Roche-Posay", in_stock=False)
    promoted = _product("2", "Other Effaclar Cream", is_best_seller=True, is_pharmacist_choice=True)
    first = search_products([promoted, exact], "effaclar gel")["matches"]
    second = search_products([promoted, exact], "effaclar gel")["matches"]
    assert [row.product["_id"] for row in first] == ["1"]
    assert [row.product["_id"] for row in second] == ["1"]


def test_alias_and_conservative_typo_tolerance():
    rows = [_product("1", "Effaclar Duo", brand="La Roche-Posay")]
    assert search_products(rows, "efaclar")["total_count"] == 1
    assert search_products(rows, "effaclr")["total_count"] == 1
    assert search_products(rows, "larosh effaclar")["total_count"] == 1


def test_strength_measurement_and_identifier_safety():
    rows = [
        _product("1", "Magnesium 400 mg", sku="MAG-400", barcode="4000000000001"),
        _product("2", "Magnesium 40 mg", sku="MAG-040", barcode="4000000000002"),
        _product("3", "Vitamin D2 1000 IU"),
        _product("4", "Vitamin D3 1000 IU"),
        _product("5", "Sun SPF 30"), _product("6", "Sun SPF 50"),
    ]
    assert [r.product["_id"] for r in search_products(rows, "400mg")["matches"]] == ["1"]
    assert [r.product["_id"] for r in search_products(rows, "D3")["matches"]] == ["4"]
    assert [r.product["_id"] for r in search_products(rows, "SPF50")["matches"]] == ["6"]
    assert search_products(rows, "4000000000001")["matches"][0].product["_id"] == "1"


def test_variant_grouping_payload_and_variant_specific_values():
    parent = _product("p1", "Effaclar Gel", variants=[
        {"id": "v200", "attributes": {"Vellimi": "200 ml"}, "price": 15, "in_stock": False, "images": ["200.jpg"]},
        {"id": "v400", "attributes": {"Vellimi": "400 ml"}, "price": 24, "discount_price": 21, "in_stock": True, "images": ["400.jpg"]},
    ])
    result = search_products([parent], "effaclar 400ml")
    assert result["total_count"] == 1
    payload = serialize_match(result["matches"][0])
    assert {key: payload["matched_variant"][key] for key in (
        "id", "name", "size", "image_url", "price", "discount_price", "in_stock", "sku", "barcode"
    )} == {
        "id": "v400", "name": "400 ml", "size": "400 ml", "image_url": "400.jpg",
        "price": 24, "discount_price": 21, "in_stock": True, "sku": None, "barcode": None,
    }
    assert payload["product_url"].endswith("?variant=v400")


def test_variant_constraints_must_belong_to_the_same_variant():
    parent = _product("p1", "Example", price=18.05, variants=[
        {"id":"lemon-200", "attributes":{"Flavor":"Lemon", "Volume":"200 ml"}, "price":18.05},
        {"id":"mint-400", "attributes":{"Flavor":"Mint", "Volume":"400 ml"}, "price":26.30},
    ])
    assert search_products([parent], "Lemon 400ml")["total_count"] == 0
    result = search_products([parent], "Example 400ml")
    assert result["matches"][0].matched_variant["id"] == "mint-400"


def test_variant_price_filters_use_the_matching_variant_price():
    parent = _product("p1", "Example", price=18.05, variants=[
        {"id":"v200", "attributes":{"Volume":"200 ml"}, "price":18.05},
        {"id":"v400", "attributes":{"Volume":"400 ml"}, "price":26.30},
    ])
    assert search_products([parent], "Example 400ml", max_price=20)["total_count"] == 0
    result = search_products([parent], "Example 400ml", min_price=25)
    assert result["matches"][0].display["effective_price"] == 26.30
    assert serialize_match(result["matches"][0])["price"] == 26.30


def test_generic_variant_display_policy_prefers_lowest_priced_in_stock_variant():
    parent = _product("p1", "Example", variants=[
        {"id":"cheap-oos", "attributes":{"Volume":"100 ml"}, "price":10, "in_stock":False},
        {"id":"mid-stock", "attributes":{"Volume":"200 ml"}, "price":18, "in_stock":True},
        {"id":"high-stock", "attributes":{"Volume":"400 ml"}, "price":25, "in_stock":True},
    ])
    match = search_products([parent], "Example")["matches"][0]
    assert match.matched_variant is None
    assert match.displayed_variant["id"] == "mid-stock"
    assert serialize_match(match)["product_url"].endswith("?variant=mid-stock")


def test_decimal_comma_and_protected_measurements_never_collapse():
    rows = [_product("half", "Serum 0.5%"), _product("five", "Serum 5%"),
            _product("micro", "Dose 400 mcg"), _product("milli", "Dose 400 mg"),
            _product("pack", "Ampoules 10 x 10 ml"), _product("single", "Ampoule 10 ml")]
    assert split_query_phrases("0,5%, cerave") == ["0.5%", "cerave"]
    assert [r.product["_id"] for r in search_products(rows, "0,5%")["matches"]] == ["half"]
    assert [r.product["_id"] for r in search_products(rows, "400mg")["matches"]] == ["milli"]
    assert [r.product["_id"] for r in search_products(rows, "10 x 10 ml")["matches"]] == ["pack"]


def test_short_tokens_match_exact_tokens_not_cross_field_compact_substrings():
    rows = [_product("am", "CeraVe AM Lotion"), _product("amber", "Amber Cream"),
            _product("b5", "Cicaplast B5"), _product("b50", "Code B50")]
    assert [r.product["_id"] for r in search_products(rows, "AM")["matches"]] == ["am"]
    assert [r.product["_id"] for r in search_products(rows, "B5")["matches"]] == ["b5"]


def test_shared_protected_identity_combines_with_same_variant_measurement():
    parent = _product("p1", "Example B5", variants=[
        {"id":"v200", "attributes":{"Volume":"200 ml"}, "price":18.05},
        {"id":"v400", "attributes":{"Volume":"400 ml"}, "price":26.30},
    ])
    generic = search_products([parent], "Example B5")
    assert generic["total_count"] == 1
    exact = search_products([parent], "Example B5 400ml")
    assert exact["total_count"] == 1
    assert exact["matches"][0].matched_variant["id"] == "v400"


def test_variant_defined_protected_identity_still_cannot_cross_variants():
    parent = _product("p1", "Example Vitamin", variants=[
        {"id":"d3-200", "attributes":{"Formulation":"D3", "Volume":"200 ml"}, "price":18},
        {"id":"d2-400", "attributes":{"Formulation":"D2", "Volume":"400 ml"}, "price":26},
    ])
    assert search_products([parent], "D3 400ml")["total_count"] == 0


def test_purchase_policy_allows_only_safely_structured_pack_variants():
    pack = _product("pack", "Cleanser", variants=[
        {"id":"v200", "attributes":{"Volume":"200 ml"}, "price":18},
        {"id":"v400", "attributes":{"Volume":"400 ml"}, "price":26},
    ])
    payload = serialize_match(search_products([pack], "Cleanser")["matches"][0])
    assert payload["direct_add_allowed"] is True
    assert payload["variant_selection_required"] is False
    assert payload["direct_add_variant_id"] == "v200"
    assert payload["additional_variant_count"] == 1
    listing = apply_match_display(pack, search_products([pack], "Cleanser 400ml")["matches"][0])
    assert listing["product_url"].endswith("?variant=v400")
    assert listing["direct_add_allowed"] is True
    assert listing["direct_add_variant_id"] == "v400"

    strength = _product("strength", "Vitamin", variants=[
        {"id":"low", "attributes":{"Strength":"500 mg"}, "price":10},
        {"id":"high", "attributes":{"Strength":"1000 mg"}, "price":15},
    ])
    blocked = serialize_match(search_products([strength], "Vitamin")["matches"][0])
    assert blocked["direct_add_allowed"] is False
    assert blocked["variant_selection_required"] is True
    assert blocked["direct_add_variant_id"] is None


def test_cartesian_legacy_reconciliation_never_enables_direct_add():
    legacy = _product("legacy", "Legacy Gel", option_groups=[
        {"name":"Vëllimi", "values":[{"value":"200 ml"}, {"value":"400 ml"}]}
    ], variants=[{"id":"a", "price":10}, {"id":"b", "price":15}])
    payload = serialize_match(search_products([legacy], "Legacy Gel")["matches"][0])
    assert payload["direct_add_allowed"] is False
    assert payload["variant_selection_required"] is True


def test_common_albanian_connectors_do_not_block_identity_search():
    rows = [_product("1", "Serum Niacinamide"), _product("2", "Eye Cream"),
            _product("3", "Krem", description="lëkurë e ndjeshme"),
            _product("4", "Losion", description="lëkurë e yndyrshme")]
    assert search_products(rows, "serum me niacinamide")["total_count"] == 1
    assert search_products(rows, "krem per sy")["total_count"] == 1
    assert search_products(rows, "lekure e ndjeshme")["total_count"] == 1
    assert search_products(rows, "lekure e yndyrshme")["total_count"] == 1


def test_variant_stock_and_discount_filters_use_same_eligible_variant():
    parent = _product("p1", "Example", variants=[
        {"id":"v200", "attributes":{"Volume":"200 ml"}, "price":18, "discount_price":15, "in_stock":False},
        {"id":"v400", "attributes":{"Volume":"400 ml"}, "price":26, "in_stock":True},
    ])
    assert search_products([parent], "Example 200ml", stock_only=True)["total_count"] == 0
    assert search_products([parent], "Example 400ml", discount_only=True)["total_count"] == 0
    assert search_products([parent], "Example 200ml", discount_only=True)["total_count"] == 1


def test_counts_pagination_price_filter_and_deleted_exclusion():
    rows = [_product(str(i), f"Serum {i}", price=i) for i in range(1, 26)]
    rows.append(_product("deleted", "Serum deleted", is_deleted=True))
    result = search_products(rows, "serum", page=2, page_size=5, min_price=10, max_price=20)
    assert result["total_count"] == 11
    assert result["total_pages"] == 3
    assert len(result["matches"]) == 5


def test_comma_separated_existing_multi_query_behavior_is_preserved():
    rows=[_product("1","CeraVe Cleanser"),_product("2","Vichy Dercos Shampoo")]
    result=search_products(rows,"cerave cleanser, vichy dercos")
    assert {row.product["_id"] for row in result["matches"]} == {"1","2"}


def test_only_approved_discovery_metadata_is_searchable():
    suggested = _product("1", "Neutral", discovery_metadata={"status": "suggested", "values": {"need": ["ndjeshme"]}})
    approved = _product("2", "Neutral", discovery_metadata={"status": "approved", "values": {"need": ["ndjeshme"]}})
    assert [r.product["_id"] for r in search_products([suggested, approved], "ndjeshme")["matches"]] == ["2"]
