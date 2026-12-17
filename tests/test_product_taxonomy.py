"""Phase 5C taxonomy and discovery regression coverage (no database access)."""
import pytest

from services.discovery import search_result_contract
from services.product_taxonomy import (
    CATEGORIES,
    CHARACTERISTICS,
    PRODUCT_TYPES,
    approve_discovery_metadata,
    available_characteristics,
    available_customer_needs,
    classify_commercial_presentation,
    compatible_product_types,
    is_product_type_compatible,
    normalize_brand_id,
    normalize_characteristic_value,
    normalize_discovery_metadata,
    public_discovery_metadata,
    resolve_category,
    resolve_characteristic_id,
    resolve_product_type_id,
    resolve_subcategory,
    suggested_primary_type,
    taxonomy_contract,
    validate_characteristic_value,
)
from services.search_dictionary import load_search_dictionary, search_dictionary_summary


def test_every_category_and_subcategory_resolves_by_id_and_legacy_label():
    category_ids = set()
    subcategory_ids = set()
    for category in CATEGORIES:
        assert category["id"] not in category_ids
        category_ids.add(category["id"])
        assert resolve_category(category["id"])["label"] == category["label"]
        for label in category["legacy_labels"]:
            assert resolve_category(label)["id"] == category["id"]
        for subcategory in category["subcategories"]:
            scoped_id = (category["id"], subcategory["id"])
            assert scoped_id not in subcategory_ids
            subcategory_ids.add(scoped_id)
            assert resolve_subcategory(category["id"], subcategory["id"])["label"] == subcategory["label"]
            for label in subcategory["legacy_labels"]:
                assert resolve_subcategory(category["label"], label)["id"] == subcategory["id"]


def test_anti_age_legacy_url_resolves_to_canonical_label():
    resolved = resolve_subcategory("Dermokozmetikë", "Anti-Age")
    assert resolved["id"] == "anti_age"
    assert resolved["label"] == "Anti-aging & Rrudhat"


def test_compatible_and_incompatible_product_types():
    ids = {row["id"] for row in compatible_product_types("Dermokozmetikë", "Kujdesi për Fytyrën")}
    assert {"cleanser", "moisturizer", "serum"} <= ids
    assert "thermometer" not in ids
    assert is_product_type_compatible("Dermokozmetikë", "Kujdesi për Fytyrën", "serum")
    assert not is_product_type_compatible("Dermokozmetikë", "Kujdesi për Fytyrën", "thermometer")
    assert not is_product_type_compatible("unknown", "unknown", "serum")


def test_phase5b1_product_type_identifiers_are_backward_compatible():
    assert resolve_product_type_id("gloves") == "medical_gloves"
    assert resolve_product_type_id("mask") == "protective_mask"
    assert resolve_product_type_id("device_accessory") == "medical_accessory"
    assert is_product_type_compatible("Pajisje Mjekësore", "Maskat & dorezat", "gloves")


def test_characteristic_definitions_are_complete_dynamic_and_extensible():
    assert len(CHARACTERISTICS) > 17
    required = {"label", "type", "groups", "filter", "search", "details", "priority", "verification"}
    for identifier, definition in CHARACTERISTICS.items():
        assert identifier
        assert required <= definition.keys()
    skincare = available_characteristics(product_type_id="serum")
    medical = available_characteristics(product_type_id="thermometer")
    assert {row["id"] for row in skincare} != {row["id"] for row in medical}
    assert all(row["unknown_allowed"] and row["not_applicable_allowed"] for row in skincare)
    assert all(row["applicable_categories"] and row["applicable_product_types"] for row in skincare)
    assert {"fragrance", "usage_time"} <= {row["id"] for row in skincare}
    assert "customer_need" in {row["id"] for row in available_characteristics(product_type_id="shampoo")}
    assert "hair_concern" not in {row["id"] for row in available_characteristics(product_type_id="shampoo")}
    assert "customer_need" in {row["id"] for row in available_characteristics(product_type_id="toothpaste")}
    assert "oral_need" not in {row["id"] for row in available_characteristics(product_type_id="toothpaste")}
    assert "device_measurement" in {row["id"] for row in available_characteristics(product_type_id="thermometer")}
    assert resolve_characteristic_id("orthopedic_material") == "material"
    assert "orthopedic_size" not in CHARACTERISTICS


def test_category_and_type_scoping_excludes_irrelevant_characteristics():
    medical_ids={row["id"] for row in available_characteristics("Pajisje Mjekësore")}
    supplement_ids={row["id"] for row in available_characteristics("Suplemente & Vitamina")}
    thermometer_ids={row["id"] for row in available_characteristics(
        "Pajisje Mjekësore","thermometer","Termometra")}
    assert "device_measurement" in medical_ids and "device_measurement" in thermometer_ids
    assert "skin_type" not in medical_ids
    assert "device_measurement" not in supplement_ids
    assert available_characteristics("Dermokozmetikë","thermometer","Kujdesi për Fytyrën") == []


def test_characteristic_options_are_validated_without_rejecting_unknown_states():
    args=("Dermokozmetikë","Kujdesi për Fytyrën","serum","skin_type")
    assert validate_characteristic_value(*args,["E ndjeshme"])[0]
    assert validate_characteristic_value(*args,"unknown")[0]
    assert validate_characteristic_value(*args,"not_applicable")[0]
    assert validate_characteristic_value(*args,["Vlerë e shpikur"]) == (False,"invalid_option")


def test_strict_type_aware_characteristic_validation():
    base=("Dermokozmetikë","Kujdesi për Fytyrën","serum")
    assert validate_characteristic_value(*base,"spf_value",["30","50"]) == (False,"invalid_option")
    assert validate_characteristic_value(*base,"fragrance","invalid") == (False,"invalid_state")
    assert validate_characteristic_value(*base,"strength_amount","invalid") == (False,"invalid_measurement")
    assert validate_characteristic_value(*base,"strength_amount",{"amount":500,"unit":"mg"}) == (True,None)
    assert validate_characteristic_value(*base,"strength_amount",{"amount":float("inf"),"unit":"mg"}) == (False,"invalid_number")
    assert validate_characteristic_value(*base,"strength_amount",{"amount":500,"unit":"ml"}) == (False,"invalid_unit")
    assert validate_characteristic_value(*base,"skin_type",["E ndjeshme","E ndjeshme"]) == (False,"duplicate_option")
    assert validate_characteristic_value(*base,"active_ingredient",{"value":"Niacinamide"}) == (False,"invalid_text")
    assert normalize_characteristic_value(*base,"strength_amount",{"amount":500.0,"unit":"mg"}) == {"amount":500,"unit":"mg"}


@pytest.mark.parametrize("name", [
    "Eucerin Hyaluron-Filler + Elasticity",
    "Eucerin Hyaluron-Filler + 3x Effect",
    "Niacinamide 10% + Zinc 1%",
    "Vitamin C + Hyaluronic Acid Serum",
    "Effaclar Duo + SPF 30",
    "Men's Daily Probiotic + Prebiotic FOS",
])
def test_plus_sign_never_establishes_a_bundle(name):
    assert classify_commercial_presentation(name) == "individual"


@pytest.mark.parametrize(("name", "expected"), [
    ("CeraVe Foaming Cleanser Refill 1L", "refill"),
    ("CeraVe Foaming Cleanser + Refill C.1619", "bundle"),
    ("Hydration Bundle", "bundle"),
    ("Family Multipack 3 x 200 ml", "multipack"),
    ("Routine Set", "bundle"),
    ("Travel Set", "bundle"),
    ("Skin Care Set", "bundle"),
    ("Holiday Gift Set", "gift_set"),
])
def test_refill_bundle_multipack_and_set_classification(name, expected):
    assert classify_commercial_presentation(name) == expected


def test_spf_does_not_override_primary_identity():
    assert suggested_primary_type("Daily Moisturizing Lotion SPF 30", "Dermokozmetikë") == "moisturizer"
    assert suggested_primary_type("Effaclar Duo + SPF 30", "Dermokozmetikë") != "sun_protection"
    assert suggested_primary_type("Face Sunscreen SPF 50", "Dermokozmetikë") == "sun_protection"


def test_explicit_identity_precedes_descriptive_hydration_language():
    assert suggested_primary_type("Cicaplast B5 Serum Hidratues dhe Riparues", "Dermokozmetikë") == "serum"
    assert suggested_primary_type("Serum Hidratues Hyaluron-Filler + 3x Effect Ultra Light Moisture Booster", "Dermokozmetikë") == "serum"
    assert suggested_primary_type("Moisturizing Facial Cleanser", "Dermokozmetikë") == "cleanser"
    assert suggested_primary_type("Cleanser Serum", "Dermokozmetikë") is None
    assert suggested_primary_type("Anthelios UVMune SPF 50+", "Dermokozmetikë") is None


def test_suggested_values_are_never_public_until_approved():
    values = {"product_type_id": "serum", "skin_type": ["E ndjeshme"]}
    assert public_discovery_metadata({"discovery_metadata": {"status": "suggested", "values": values}}) == {}
    assert public_discovery_metadata({"discovery_metadata": {"status": "approved", "values": values}}) == values
    assert normalize_discovery_metadata({"status": "suggested", "values": values})["status"] == "suggested"
    with pytest.raises(PermissionError):
        normalize_discovery_metadata({"status": "approved", "values": values})
    with pytest.raises(ValueError):
        normalize_discovery_metadata({"status": "published", "values": values})


def test_authorized_approval_validates_canonical_values():
    approved=approve_discovery_metadata(
        {"values":{"skin_type":["E ndjeshme"]}},
        category="Dermokozmetikë",subcategory="Kujdesi për Fytyrën",
        product_type_id="serum",reviewer_id="admin-1")
    assert approved["status"] == "approved" and approved["approved_by"] == "admin-1"
    with pytest.raises(ValueError):
        approve_discovery_metadata(
            {"values":{"device_measurement":"Temperaturë"}},
            category="Dermokozmetikë",subcategory="Kujdesi për Fytyrën",
            product_type_id="serum",reviewer_id="admin-1")
    aliased=approve_discovery_metadata(
        {"values":{"orthopedic_material":"Neopren"}},
        category="Pajisje Ortopedike",
        subcategory="Mbajtëse trupi (gju, shpinë, qafë, dorë)",
        product_type_id="orthopedic_support",reviewer_id="admin-1")
    assert aliased["values"] == {"material":"Neopren"}


def test_customer_needs_are_scoped_and_proposal_only():
    hair={row["id"] for row in available_customer_needs("Dermokozmetikë","shampoo")}
    supplements={row["id"] for row in available_customer_needs("Suplemente & Vitamina","supplement")}
    medical={row["id"] for row in available_customer_needs("Pajisje Mjekësore","thermometer")}
    assert "hair_hydration" in hair and "supplement_immunity_support" not in hair
    assert "supplement_immunity_support" in supplements and "hydration" not in supplements
    assert "home_measurement" in medical and "skin_barrier_care" not in medical
    assert all(row["publication_status"] == "proposal" for row in available_customer_needs())


@pytest.mark.parametrize(("category","subcategory","product_type","expected"), [
    ("Dermokozmetikë","Kujdesi për Fytyrën","serum","hydration"),
    ("Dermokozmetikë","Kremra Dielli (SPF)","sun_protection","daily_sun_protection"),
    ("Dermokozmetikë","Kujdes për flokët","shampoo","hair_hydration"),
    ("Suplemente & Vitamina","Suplemente","supplement","supplement_immunity_support"),
    ("Nënë & Fëmijë","Produkte për lëkurë sensitive","baby_care","gentle_baby_care"),
    ("Pajisje Mjekësore","Termometra","thermometer","home_measurement"),
    ("Pajisje Ortopedike","Mbajtëse trupi (gju, shpinë, qafë, dorë)","orthopedic_support","mobility_support"),
    ("Kujdes Personal & Higjienë","Kujdes Oral","toothpaste","caries_protection"),
    ("Produkte Natyrale & Bimore","Vajra esencialë","essential_oil","aromatherapy"),
])
def test_customer_need_control_is_reachable_for_every_supported_family(
        category,subcategory,product_type,expected):
    characteristic_ids={row["id"] for row in available_characteristics(category,product_type,subcategory)}
    need_ids={row["id"] for row in available_customer_needs(category,product_type)}
    assert "customer_need" in characteristic_ids
    assert expected in need_ids


def test_toothpaste_has_only_five_relevant_canonical_needs():
    needs={row["id"] for row in available_customer_needs("Kujdes Personal & Higjienë","toothpaste")}
    assert needs == {"oral_sensitivity","gum_care","fresh_breath","caries_protection","teeth_whitening"}
    assert validate_characteristic_value(
        "Kujdes Personal & Higjienë","Kujdes Oral","toothpaste",
        "customer_need",["caries_protection","fresh_breath"]
    ) == (True,None)
    assert validate_characteristic_value(
        "Kujdes Personal & Higjienë","Kujdes Oral","toothpaste",
        "customer_need",["daily_body_hygiene"]
    ) == (False,"invalid_option")


def test_authoritative_count_is_not_the_capped_page_length():
    page = [{"id": str(index)} for index in range(16)]
    result = search_result_contract(page, total_count=323, page_size=16)
    assert len(result["products"]) == 16
    assert result["total_count"] == 323


def test_taxonomy_contract_has_stable_ids_and_normalized_brands():
    contract = taxonomy_contract()
    assert contract["version"] == "5c.3"
    assert set(contract["product_types"]) == set(PRODUCT_TYPES)
    assert contract["product_families"]
    assert contract["customer_needs"]
    assert normalize_brand_id(" La Roche-Posay ") == "la_roche_posay"


def test_complete_search_dictionary_is_versioned_separated_and_inactive():
    dictionary=load_search_dictionary()
    summary=search_dictionary_summary()
    assert dictionary["version"] == "5d-proposal-1"
    assert len(dictionary["entries"]) == 250
    assert summary["active"] is False
    assert summary["counts"] == {
        "brand":142,"product_line_term":100,"product_type":3,
        "unit":3,"need":2,"common_misspelling":0,
    }
    assert all(entry["enabled"] is False for entry in dictionary["entries"])
