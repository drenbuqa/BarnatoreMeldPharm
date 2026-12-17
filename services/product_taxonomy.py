"""Canonical, versioned product taxonomy and discovery contracts.

This module owns taxonomy definitions. Browser code receives a serialized view;
it must not maintain a second copy. Legacy catalogue values remain supported and
no product is migrated by importing this module.
"""
from __future__ import annotations

import re
import unicodedata
import math
from copy import deepcopy

TAXONOMY_VERSION = "5c.3"

PRODUCT_TYPES = {
    "cleanser": ("Pastrues", "skincare"), "toner": ("Tonik", "skincare"),
    "exfoliant": ("Eksfoliues", "skincare"), "moisturizer": ("Hidratues", "skincare"),
    "serum": ("Serum", "skincare"), "eye_care": ("Kujdes për sy", "skincare"),
    "lip_care": ("Kujdes për buzë", "skincare"), "acne_care": ("Kujdes kundër akneve", "skincare"),
    "pigmentation_care": ("Kujdes për pigmentim", "skincare"),
    "sun_protection": ("Mbrojtës nga dielli", "suncare"), "after_sun": ("Kujdes pas diellit", "suncare"),
    "shampoo": ("Shampo", "haircare"), "conditioner": ("Balsam për flokë", "haircare"),
    "hair_treatment": ("Trajtim për flokë", "haircare"), "body_wash": ("Larës për trup", "skincare"),
    "body_moisturizer": ("Hidratues për trup", "skincare"),
    "hand_foot_care": ("Kujdes për duar dhe këmbë", "skincare"), "makeup": ("Make-up", "skincare"),
    "vitamin": ("Vitaminë", "supplements"), "mineral": ("Mineral", "supplements"),
    "omega": ("Omega", "supplements"), "probiotic": ("Probiotik", "supplements"),
    "supplement": ("Suplement ushqimor", "supplements"),
    "toothpaste": ("Pastë dhëmbësh", "general"), "mouthwash": ("Shpëlarës goje", "general"),
    "toothbrush": ("Furçë dhëmbësh", "general"), "intimate_wash": ("Larës intim", "general"),
    "deodorant": ("Deodorant", "general"), "thermometer": ("Termometër", "medical"),
    "blood_pressure_monitor": ("Matës tensioni", "medical"), "glucose_meter": ("Matës sheqeri", "medical"),
    "nebulizer": ("Nebulizator", "medical"), "protective_mask": ("Maskë mbrojtëse", "medical"),
    "medical_gloves": ("Doreza mjekësore", "medical"), "medical_accessory": ("Aksesor pajisjeje", "medical"),
    "orthopedic_support": ("Mbajtëse ortopedike", "orthopedic"), "insole": ("Shtrojë ortopedike", "orthopedic"),
    "foot_corrector": ("Korrektor për këmbë", "orthopedic"),
    "compression_sock": ("Çorape kompresive", "orthopedic"),
    "orthopedic_footwear": ("Këpucë ortopedike", "orthopedic"),
    "orthopedic_accessory": ("Aksesor ortopedik", "orthopedic"),
    "baby_care": ("Kujdes për bebe", "baby"), "baby_food": ("Ushqim për bebe", "baby"),
    "herbal_product": ("Produkt bimor", "general"), "essential_oil": ("Vaj esencial", "general"),
}

# Phase 5B.1 used three shorter identifiers for equivalent concepts. They are
# accepted on reads and editor loads, while new writes use the canonical IDs.
PRODUCT_TYPE_ALIASES = {
    "gloves": "medical_gloves",
    "mask": "protective_mask",
    "device_accessory": "medical_accessory",
}

PRODUCT_FAMILIES = {
    group: {"id": group, "label": label}
    for group, label in {
        "skincare":"Kujdes lëkure", "suncare":"Kujdes diellor",
        "haircare":"Kujdes flokësh", "supplements":"Suplemente",
        "baby":"Nënë & fëmijë", "medical":"Pajisje mjekësore",
        "orthopedic":"Ortopedi", "general":"Kujdes i përgjithshëm",
    }.items()
}

def _sub(identifier, label, types, aliases=()):
    return {"id": identifier, "label": label, "legacy_labels": list(dict.fromkeys((label, *aliases))), "product_types": list(types)}

CATEGORIES = (
    {"id":"dermocosmetics","label":"Dermokozmetikë","legacy_labels":["Dermokozmetikë"],"subcategories":(
        _sub("facial_care","Kujdesi për Fytyrën",("cleanser","toner","exfoliant","moisturizer","serum","eye_care","lip_care","acne_care","pigmentation_care")),
        _sub("facial_cleansers","Pastrues për fytyrë",("cleanser","toner","exfoliant")),
        _sub("moisturizers","Hidratues",("moisturizer",)), _sub("serums","Serume & Trajtime",("serum","acne_care","pigmentation_care")),
        _sub("anti_age","Anti-aging & Rrudhat",("moisturizer","serum","eye_care"),("Anti-Age",)),
        _sub("sensitive_skin","Lëkurë Sensitive",("cleanser","moisturizer","serum")),
        _sub("acne","Kundër Akneve",("cleanser","acne_care","serum")), _sub("pigmentation","Pigmentim & Njolla",("pigmentation_care","serum","moisturizer")),
        _sub("sun_protection","Kremra Dielli (SPF)",("sun_protection","after_sun")), _sub("eye_care","Kujdesi i Syve",("eye_care",)),
        _sub("body_care","Kujdesi i Trupit",("body_wash","body_moisturizer")), _sub("repair_balms","Riparues & Balma",("moisturizer","body_moisturizer")),
        _sub("hands_feet","Mirëmbajtje për duar dhe këmbë",("hand_foot_care",)), _sub("lip_care","Kujdes për Buzët",("lip_care",)),
        _sub("hair_care","Kujdes për flokët",("shampoo","conditioner","hair_treatment")), _sub("mens_care","Kujdes për Meshkuj",("cleanser","moisturizer")),
        _sub("pharmacy_makeup","Make-up farmaceutik",("makeup",)),
    )},
    {"id":"supplements_vitamins","label":"Suplemente & Vitamina","legacy_labels":["Suplemente & Vitamina"],"subcategories":(
        _sub("supplements","Suplemente",("supplement","probiotic")), _sub("vitamins","Vitamina (A, B, C, D, E)",("vitamin","supplement")),
        _sub("minerals","Minerale (magnez, hekur, zink)",("mineral","supplement")), _sub("immunity","Imunitet",("supplement","vitamin","mineral","probiotic")),
        _sub("energy","Energji & lodhje",("supplement","vitamin","mineral")), _sub("children","Për fëmijë",("supplement","vitamin","mineral","probiotic")),
        _sub("pregnancy","Për gra shtatzëna",("supplement","vitamin","mineral","omega")), _sub("omega_natural","Omega 3 & produkte natyrale",("omega","supplement")),
    )},
    {"id":"personal_hygiene","label":"Kujdes Personal & Higjienë","legacy_labels":["Kujdes Personal & Higjienë"],"subcategories":(
        _sub("shower","Sapunë & Xhele dushi",("body_wash",)), _sub("body","Lotion & Kremra trupi",("body_moisturizer","hand_foot_care")),
        _sub("hair","Shampo & Kujdes flokësh",("shampoo","conditioner","hair_treatment")), _sub("deodorants","Deodorantë & Antiperspirantë",("deodorant",)),
        _sub("intimate","Higjienë Intime",("intimate_wash",)), _sub("oral","Kujdes Oral",("toothpaste","mouthwash","toothbrush")),
        _sub("disinfectants","Dezinfektues & Mbrojtje",("medical_accessory",)),
    )},
    {"id":"medical_devices","label":"Pajisje Mjekësore","legacy_labels":["Pajisje Mjekësore"],"subcategories":(
        _sub("blood_pressure","Matës tensioni",("blood_pressure_monitor","medical_accessory")), _sub("blood_glucose","Matës sheqeri",("glucose_meter","medical_accessory")),
        _sub("thermometers","Termometra",("thermometer",)), _sub("masks_gloves","Maskat & dorezat",("protective_mask","medical_gloves")),
        _sub("nebulizers","Nebulizatorë",("nebulizer","medical_accessory")), _sub("first_aid","Banda, fasha, shiringa",("medical_accessory",)),
    )},
    {"id":"mother_baby","label":"Nënë & Fëmijë","legacy_labels":["Nënë & Fëmijë"],"subcategories":(
        _sub("formula","Qumësht formule",("baby_food",)), _sub("baby_food","Ushqime për bebe",("baby_food",)), _sub("kids_vitamins","Vitamina për fëmijë",("vitamin","supplement")),
        _sub("bottles","Shishe, biberona",("baby_care",)), _sub("diapers","Pelena",("baby_care",)), _sub("sensitive_skin","Produkte për lëkurë sensitive",("baby_care",)),
    )},
    {"id":"orthopedic","label":"Pajisje Ortopedike","legacy_labels":["Pajisje Ortopedike"],"subcategories":(
        _sub("supports","Mbajtëse trupi (gju, shpinë, qafë, dorë)",("orthopedic_support",)), _sub("foot_care","Produkte për këmbë (sholla, korrektora, çorape)",("insole","foot_corrector","compression_sock","orthopedic_accessory")),
        _sub("compression","Kompresion mjekësor",("compression_sock","orthopedic_support")), _sub("rehabilitation","Rehabilitim & ushtrime",("orthopedic_accessory",)),
        _sub("mobility","Ndihmë lëvizjeje (shkop, walker, karrocë)",("orthopedic_accessory",)), _sub("postoperative","Post-operativ & lëndime",("orthopedic_support","orthopedic_accessory")),
    )},
    {"id":"natural_products","label":"Produkte Natyrale & Bimore","legacy_labels":["Produkte Natyrale & Bimore"],"subcategories":(
        _sub("teas","Çajra shërues",("herbal_product",)), _sub("herbal_capsules","Kapsula bimore",("herbal_product","supplement")),
        _sub("essential_oils","Vajra esencialë",("essential_oil",)), _sub("organic","Produkte bio",("herbal_product","supplement")),
    )},
)

CHARACTERISTICS = {
    "skin_type":{"label":"Lloji i lëkurës","type":"multiselect","options":["Normale","E yndyrshme","E thatë","E kombinuar","E ndjeshme"],"groups":["skincare","suncare","baby"],"filter":True,"search":True,"details":True,"priority":10,"verification":True},
    "application_area":{"label":"Zona e përdorimit","type":"multiselect","options":["Fytyrë","Trup","Sy","Buzë","Duar","Këmbë","Flokë","Skalp"],"groups":["skincare","suncare","haircare","baby","medical","orthopedic"],"filter":True,"search":True,"details":True,"priority":20,"verification":True},
    "customer_need":{"label":"Nevoja","type":"multiselect","options":[],"groups":["skincare","suncare","haircare","supplements","baby","medical","orthopedic","general"],"filter":True,"search":True,"details":True,"priority":30,"verification":True},
    "spf_value":{"label":"SPF","type":"select","options":["15","20","25","30","50","50+"],"groups":["skincare","suncare"],"units":[],"filter":True,"search":True,"details":True,"priority":15,"verification":True},
    "water_resistance":{"label":"Rezistenca ndaj ujit","type":"tristate","groups":["suncare"],"filter":True,"search":False,"details":True,"priority":25,"verification":True},
    "texture_format":{"label":"Tekstura / forma","type":"select","options":["Xhel","Krem","Shkumë","Vaj","Fluid","Losion","Balsam","Spraj","Stick"],"groups":["skincare","suncare","haircare","baby"],"filter":True,"search":True,"details":True,"priority":40,"verification":False},
    "fragrance":{"label":"Parfumi","type":"tristate","groups":["skincare","suncare","haircare","baby","general"],"filter":True,"search":True,"details":True,"priority":50,"verification":True},
    "usage_time":{"label":"Koha e përdorimit","type":"multiselect","options":["Mëngjes","Mbrëmje","Sipas nevojës"],"groups":["skincare","haircare","general"],"filter":False,"search":False,"details":True,"priority":80,"verification":True},
    "hair_type":{"label":"Lloji i flokëve","type":"multiselect","options":["Normalë","Të yndyrshëm","Të thatë","Të dëmtuar","Të lyer","Të hollë"],"groups":["haircare"],"filter":True,"search":True,"details":True,"priority":10,"verification":True},
    "hair_concern":{"label":"Nevoja e flokëve","type":"multiselect","options":["Hidratim","Riparim","Zbokth","Rënie","Vëllim","Skalp i ndjeshëm"],"groups":["haircare"],"filter":True,"search":True,"details":True,"priority":20,"verification":True},
    "oral_need":{"label":"Nevoja e kujdesit oral","type":"multiselect","options":["Mbrojtje nga kariesi","Dhëmbë të ndjeshëm","Kujdes për mishrat","Zbardhim","Frymë e freskët"],"groups":["general"],"product_types":["toothpaste","mouthwash","toothbrush"],"filter":True,"search":True,"details":True,"priority":20,"verification":True},
    "active_ingredient":{"label":"Përbërësi aktiv","type":"text","groups":["skincare","suncare","haircare","supplements"],"filter":True,"search":True,"details":True,"priority":60,"verification":True},
    "supplement_form":{"label":"Forma e suplementit","type":"select","options":["Tabletë","Kapsulë","Softgel","Pluhur","Lëng","Shurup","Pika","Qese","Gummies"],"groups":["supplements"],"filter":True,"search":True,"details":True,"priority":10,"verification":False},
    "strength_amount":{"label":"Sasia / përqendrimi","type":"number_with_unit","units":["mg","mcg","g","IU","%","CFU"],"min":0,"max":1000000000,"groups":["supplements","skincare"],"filter":False,"search":True,"details":True,"priority":20,"verification":True},
    "pack_quantity":{"label":"Sasia në paketim","type":"number_with_unit","units":["copë","tableta","kapsula","qese"],"min":1,"max":1000000,"integer":True,"groups":["supplements","medical","general"],"filter":True,"search":True,"details":True,"priority":30,"verification":False},
    "age_group":{"label":"Grupmosha","type":"multiselect","options":["Foshnjë","Fëmijë","Adoleshent","I rritur"],"groups":["supplements","baby","general"],"filter":True,"search":True,"details":True,"priority":40,"verification":True},
    "device_compatibility":{"label":"Përputhshmëria","type":"text","groups":["medical"],"filter":True,"search":True,"details":True,"priority":30,"verification":True},
    "device_measurement":{"label":"Lloji i matjes","type":"select","options":["Temperaturë","Tension arterial","Glukozë"],"groups":["medical"],"product_types":["thermometer","blood_pressure_monitor","glucose_meter"],"filter":True,"search":True,"details":True,"priority":20,"verification":True},
    "material":{"label":"Materiali","type":"text","groups":["medical","orthopedic"],"filter":True,"search":True,"details":True,"priority":40,"verification":True,"legacy_ids":["orthopedic_material"]},
}

# orthopedic_size is intentionally mapped to the established variant dimension
# instead of creating a second characteristic that could contradict variants.
CHARACTERISTIC_ALIASES = {
    "orthopedic_material": "material",
}
REMOVED_CHARACTERISTICS = {
    "orthopedic_size": {
        "replacement": "variant_dimensions.size",
        "reason": "Madhësia/numri menaxhohet nga modeli ekzistues i varianteve.",
    }
}

PRODUCT_FORMATS = {k:{"label":v} for k,v in {"gel":"Xhel","cream":"Krem","foam":"Shkumë","oil":"Vaj","fluid":"Fluid","lotion":"Losion","capsule":"Kapsulë","tablet":"Tabletë","powder":"Pluhur","liquid":"Lëng"}.items()}
PHYSICAL_PACKAGING = {k:{"label":v} for k,v in {"bottle":"Shishe","tube":"Tub","jar":"Kavanoz","pouch":"Qese","blister":"Blister","box":"Kuti"}.items()}
COMMERCIAL_PRESENTATIONS = {k:{"label":v} for k,v in {"individual":"Produkt individual","refill":"Rimbushje","bundle":"Paketë produktesh","multipack":"Multipaketë","gift_set":"Set dhuratë"}.items()}
VARIANT_DIMENSIONS = {k:{"label":v} for k,v in {"volume":"Vëllimi","weight":"Pesha","quantity":"Sasia","flavor":"Shija","shade":"Nuanca","size":"Madhësia"}.items()}
MEASUREMENT_UNITS = {u:{"label":u} for u in ("ml","L","mg","mcg","g","kg","IU","%","CFU","copë")}
SEARCH_ALIASES = {"anti-age":"anti_age","anti age":"anti_age","anti-aging":"anti_age","lekure":"lëkurë","per":"për","cera ve":"CeraVe","larosh":"La Roche-Posay"}
def _need(label, categories, families=(), product_types=(), *, health=False):
    return {"label":label,"categories":list(categories),"families":list(families),
            "product_types":list(product_types),"verification_required":True,
            "health_related":health,"publication_status":"proposal"}

# Definitions are shopping intents, not inferred product claims. Every value is
# proposal-only until an authorized reviewer approves evidence for a product.
CUSTOMER_NEEDS = {
    "hydration":_need("Hidratim",("dermocosmetics",),("skincare",)),
    "cleansing":_need("Pastrim",("dermocosmetics","personal_hygiene"),("skincare","general")),
    "sensitivity_care":_need("Kujdes për ndjeshmëri",("dermocosmetics",),("skincare",),health=True),
    "skin_barrier_care":_need("Kujdes për barrierën e lëkurës",("dermocosmetics",),("skincare",),health=True),
    "daily_sun_protection":_need("Mbrojtje e përditshme nga dielli",("dermocosmetics",),("suncare",),("sun_protection",),health=True),
    "high_sun_protection":_need("Mbrojtje e lartë nga dielli",("dermocosmetics",),("suncare",),("sun_protection",),health=True),
    "hair_hydration":_need("Hidratim i flokëve",("dermocosmetics","personal_hygiene"),("haircare",)),
    "hair_repair":_need("Kujdes për flokë të dëmtuar",("dermocosmetics","personal_hygiene"),("haircare",),health=True),
    "scalp_care":_need("Kujdes për skalpin",("dermocosmetics","personal_hygiene"),("haircare",),health=True),
    "daily_body_hygiene":_need("Higjienë e përditshme",("personal_hygiene",),("general","skincare")),
    "intimate_hygiene":_need("Higjienë intime",("personal_hygiene",),("general",),("intimate_wash",)),
    "oral_sensitivity":_need("Kujdes për dhëmbë të ndjeshëm",("personal_hygiene",),("general",),("toothpaste","mouthwash"),health=True),
    "gum_care":_need("Kujdes për mishrat",("personal_hygiene",),("general",),("toothpaste","mouthwash","toothbrush"),health=True),
    "fresh_breath":_need("Frymë e freskët",("personal_hygiene",),("general",),("mouthwash","toothpaste")),
    "caries_protection":_need("Mbrojtje nga kariesi",("personal_hygiene",),("general",),("toothpaste",),health=True),
    "teeth_whitening":_need("Zbardhim i dhëmbëve",("personal_hygiene",),("general",),("toothpaste",),health=True),
    "supplement_immunity_support":_need("Mbështetje për imunitetin",("supplements_vitamins",),("supplements",),health=True),
    "supplement_energy_support":_need("Mbështetje për energjinë",("supplements_vitamins",),("supplements",),health=True),
    "supplement_digestive_support":_need("Mbështetje për tretjen",("supplements_vitamins",),("supplements",),health=True),
    "gentle_baby_care":_need("Kujdes i butë për bebe",("mother_baby",),("baby",),health=True),
    "baby_hygiene":_need("Higjienë për bebe",("mother_baby",),("baby",)),
    "home_measurement":_need("Matje në shtëpi",("medical_devices",),("medical",),("thermometer","blood_pressure_monitor","glucose_meter"),health=True),
    "inhalation_accessories":_need("Pajisje dhe aksesorë për inhalim",("medical_devices",),("medical",),("nebulizer","medical_accessory"),health=True),
    "protective_equipment":_need("Pajisje mbrojtëse",("medical_devices",),("medical",),("protective_mask","medical_gloves")),
    "mobility_support":_need("Mbështetje për lëvizje",("orthopedic",),("orthopedic",),health=True),
    "foot_comfort":_need("Rehati për këmbët",("orthopedic",),("orthopedic",),health=True),
    "compression_support":_need("Mbështetje kompresive",("orthopedic",),("orthopedic",),("compression_sock",),health=True),
    "aromatherapy":_need("Aromaterapi",("natural_products",),("general",),("essential_oil",),health=True),
    "herbal_format_preference":_need("Produkte bimore",("natural_products",),("general",),("herbal_product",),health=True),
    "organic_preference":_need("Preferencë për produkte bio",("natural_products",),("general",)),
}
CUSTOMER_NEEDS = {identifier:{"id":identifier,**definition}
                  for identifier,definition in CUSTOMER_NEEDS.items()}

# Read-only compatibility metadata for existing Phase 4A attribute keys. New
# editor fields use CHARACTERISTICS; these aliases ensure old catalogue values
# remain visible without rewriting product documents.
LEGACY_CHARACTERISTICS = {
    'skin_needs': ('Nevojat e lëkurës', 30), 'usage_zone': ('Zona e përdorimit', 15),
    'texture': ('Tekstura', 40), 'active_ingredients': ('Përbërësit aktivë', 50),
    'spf': ('Faktori mbrojtës', 10), 'uva_protection': ('Mbrojtja UVA', 25),
    'water_resistant': ('Rezistent ndaj ujit', 26), 'tinted': ('Me ngjyrim', 27),
    'hair_needs': ('Nevojat e flokëve', 30), 'scalp_type': ('Lloji i skalpit', 35),
    'form': ('Forma', 30), 'amount_per_unit': ('Sasia për njësi', 40),
    'unit': ('Njësia', 41), 'age_range': ('Mosha e përshtatshme', 20),
    'finish': ('Përfundimi', 20), 'coverage': ('Mbulimi', 30),
    'dermatologist_tested': ('Testuar nga dermatologë', 70),
    'alcohol_free': ('Pa alkool', 71), 'sulfate_free': ('Pa sulfate', 72),
    'paraben_free': ('Pa parabene', 73), 'parfume': ('Parfumi', 74),
}
BADGE_PRIORITIES = {
    'skincare': ['skin_type', 'customer_need', 'skin_needs', 'fragrance', 'parfume', 'active_ingredient', 'active_ingredients'],
    'suncare': ['spf_value', 'spf', 'water_resistance', 'water_resistant', 'skin_type'],
    'haircare': ['hair_type', 'hair_concern', 'hair_needs', 'fragrance'],
    'supplements': ['active_ingredient', 'active_ingredients', 'strength_amount', 'amount_per_unit', 'supplement_form', 'form'],
    'baby': ['age_group', 'age_range', 'application_area', 'usage_zone'],
}

def public_characteristic_config():
    config={identifier:(row['label'],row.get('priority',999))
            for identifier,row in CHARACTERISTICS.items() if row.get('details')}
    config.update(LEGACY_CHARACTERISTICS)
    return config

def _characteristic_scope(definition):
    groups=set(definition.get("groups",[]))
    explicit=set(definition.get("product_types",[]))
    type_ids=[identifier for identifier,meta in PRODUCT_TYPES.items()
              if identifier in explicit or (not explicit and meta[1] in groups)]
    category_ids=[]
    for category in CATEGORIES:
        if any(type_id in type_ids for sub in category["subcategories"] for type_id in sub["product_types"]):
            category_ids.append(category["id"])
    return category_ids,type_ids

def legacy_categories():
    return {c["label"]:[s["label"] for s in c["subcategories"]] for c in CATEGORIES}

def _norm(value):
    text=unicodedata.normalize("NFKD",str(value or "")).encode("ascii","ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+","_",text).strip("_")

def resolve_category(value):
    key=_norm(value)
    for category in CATEGORIES:
        if key in {_norm(category["id"]), *(_norm(x) for x in category["legacy_labels"])}:
            return deepcopy(category)
    return None

def resolve_product_type_id(value):
    key=_norm(value)
    alias=PRODUCT_TYPE_ALIASES.get(key,key)
    if alias in PRODUCT_TYPES:
        return alias
    for identifier,(label,_group) in PRODUCT_TYPES.items():
        if _norm(label)==key:
            return identifier
    return None

def resolve_characteristic_id(value):
    key=_norm(value)
    key=CHARACTERISTIC_ALIASES.get(key,key)
    return key if key in CHARACTERISTICS else None

def resolve_subcategory(category_value, subcategory_value):
    category=resolve_category(category_value)
    if not category: return None
    key=_norm(subcategory_value)
    for subcategory in category["subcategories"]:
        if key in {_norm(subcategory["id"]), *(_norm(x) for x in subcategory["legacy_labels"])}:
            return deepcopy(subcategory)
    return None

def compatible_product_types(category_value, subcategory_value=None):
    category=resolve_category(category_value)
    if not category: return []
    if subcategory_value:
        sub=resolve_subcategory(category_value,subcategory_value)
        ids=sub["product_types"] if sub else []
    else:
        ids=list(dict.fromkeys(t for sub in category["subcategories"] for t in sub["product_types"]))
    return [{"id":i,"label":PRODUCT_TYPES[i][0],"group":PRODUCT_TYPES[i][1]} for i in ids]

def is_product_type_compatible(category_value, subcategory_value, product_type_id):
    """Return False for known classifications with an incompatible type."""
    product_type_id=resolve_product_type_id(product_type_id)
    if not product_type_id:
        return False
    return product_type_id in {
        row["id"] for row in compatible_product_types(category_value, subcategory_value)
    }

def available_characteristics(category_value=None, product_type_id=None, subcategory_value=None):
    category=resolve_category(category_value) if category_value else None
    resolved_type=resolve_product_type_id(product_type_id) if product_type_id else None
    if product_type_id and not resolved_type:
        return []
    if category and resolved_type and not is_product_type_compatible(
            category["id"],subcategory_value,resolved_type):
        return []
    group=PRODUCT_TYPES.get(resolved_type,(None,None))[1]
    rows=[]
    for identifier,definition in CHARACTERISTICS.items():
        category_ids,type_ids=_characteristic_scope(definition)
        if category and category["id"] not in category_ids: continue
        if resolved_type and resolved_type not in type_ids: continue
        # Customer needs are available only when this exact classification has
        # at least one scoped canonical option. Specialized legacy controls are
        # suppressed where the canonical customer-need control replaces them.
        if identifier == "customer_need" and resolved_type and not available_customer_needs(
                category_value, resolved_type):
            continue
        if resolved_type in {"toothpaste", "mouthwash", "toothbrush"} and identifier == "oral_need":
            continue
        if resolved_type in {"shampoo", "conditioner", "hair_treatment"} and identifier == "hair_concern":
            continue
        row={"id":identifier,**deepcopy(definition)}
        row["applicable_categories"],row["applicable_product_types"]=category_ids,type_ids
        row.setdefault("options",[]); row.setdefault("units",[])
        row["unknown_allowed"]=True; row["not_applicable_allowed"]=True
        rows.append(row)
    return sorted(rows,key=lambda x:(x.get("priority",999),x["id"]))

def normalize_brand_id(value): return _norm(value)

def available_customer_needs(category_value=None, product_type_id=None):
    category=resolve_category(category_value) if category_value else None
    resolved_type=resolve_product_type_id(product_type_id) if product_type_id else None
    group=PRODUCT_TYPES.get(resolved_type,(None,None))[1]
    rows=[]
    specialized_need_types={"toothpaste","mouthwash","toothbrush"}
    for identifier,definition in CUSTOMER_NEEDS.items():
        if category and category["id"] not in definition["categories"]: continue
        if resolved_type:
            if resolved_type in specialized_need_types and not definition["product_types"]:
                continue
            if definition["product_types"]:
                if resolved_type not in definition["product_types"]: continue
            elif definition["families"] and group not in definition["families"]:
                continue
        rows.append(deepcopy(definition))
    return rows

SPECIAL_CHARACTERISTIC_VALUES = {"unknown", "not_applicable"}
TRISTATE_VALUES = {"yes", "no"}

def _finite_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number=float(value)
    return number if math.isfinite(number) else None

def normalize_characteristic_value(category_value, subcategory_value, product_type_id,
                                   characteristic_id, value):
    """Return canonical storage for a newly entered structured value."""
    characteristic_id=resolve_characteristic_id(characteristic_id)
    allowed={row["id"]:row for row in available_characteristics(
        category_value,product_type_id,subcategory_value)}
    definition=allowed.get(characteristic_id)
    if not definition:
        raise ValueError("incompatible_characteristic" if characteristic_id else "unknown_characteristic")
    if isinstance(value,str) and value in SPECIAL_CHARACTERISTIC_VALUES:
        return value
    kind=definition["type"]
    if kind == "select":
        if isinstance(value, (dict,list,bool)) or value not in definition.get("options",[]):
            raise ValueError("invalid_option")
        return value
    if kind == "multiselect":
        if not isinstance(value,list): raise ValueError("multiple_values_required")
        if not value: raise ValueError("empty_value")
        if any(isinstance(item,(dict,list,bool)) or not isinstance(item,str) for item in value):
            raise ValueError("invalid_option")
        if len(value) != len(set(value)): raise ValueError("duplicate_option")
        options=(
            [item["id"] for item in available_customer_needs(category_value,product_type_id)]
            if characteristic_id == "customer_need" else definition.get("options",[])
        )
        if any(item not in options for item in value): raise ValueError("invalid_option")
        return value
    if kind in {"tristate","boolean"}:
        if value not in TRISTATE_VALUES: raise ValueError("invalid_state")
        return value
    if kind == "number":
        number=_finite_number(value)
        if number is None: raise ValueError("invalid_number")
        if number < definition.get("min",0) or number > definition.get("max",1000000000):
            raise ValueError("number_out_of_range")
        if definition.get("integer") and not number.is_integer(): raise ValueError("integer_required")
        return int(number) if number.is_integer() else number
    if kind == "number_with_unit":
        if not isinstance(value,dict) or set(value) != {"amount","unit"}:
            raise ValueError("invalid_measurement")
        number=_finite_number(value.get("amount"))
        if number is None: raise ValueError("invalid_number")
        if number < definition.get("min",0) or number > definition.get("max",1000000000):
            raise ValueError("number_out_of_range")
        if definition.get("integer") and not number.is_integer(): raise ValueError("integer_required")
        unit=value.get("unit")
        if not isinstance(unit,str) or unit not in definition.get("units",[]):
            raise ValueError("invalid_unit")
        return {"amount":int(number) if number.is_integer() else number,"unit":unit}
    if kind == "text":
        if not isinstance(value,str): raise ValueError("invalid_text")
        value=value.strip()
        if not value: raise ValueError("empty_value")
        if len(value) > definition.get("max_length",500): raise ValueError("text_too_long")
        return value
    raise ValueError("unsupported_characteristic_type")

def validate_characteristic_value(category_value, subcategory_value, product_type_id,
                                  characteristic_id, value):
    """Validate new approved metadata; legacy product attributes bypass this."""
    try:
        normalize_characteristic_value(category_value,subcategory_value,product_type_id,
                                       characteristic_id,value)
        return True,None
    except ValueError as exc:
        return False,str(exc)

def taxonomy_contract():
    categories=[]
    for c in CATEGORIES:
        row={k:deepcopy(v) for k,v in c.items() if k!="subcategories"}
        row["subcategories"]=[deepcopy(x) for x in c["subcategories"]]
        categories.append(row)
    characteristics={}
    for identifier,definition in CHARACTERISTICS.items():
        category_ids,type_ids=_characteristic_scope(definition)
        if identifier == "customer_need":
            type_ids=[type_id for type_id in type_ids if available_customer_needs(None,type_id)]
        elif identifier == "oral_need":
            type_ids=[type_id for type_id in type_ids if type_id not in {"toothpaste","mouthwash","toothbrush"}]
        elif identifier == "hair_concern":
            type_ids=[type_id for type_id in type_ids if type_id not in {"shampoo","conditioner","hair_treatment"}]
        category_ids=[category["id"] for category in CATEGORIES
                      if any(type_id in type_ids for sub in category["subcategories"]
                             for type_id in sub["product_types"])]
        characteristics[identifier]={"id":identifier,**deepcopy(definition),
            "applicable_categories":category_ids,"applicable_product_types":type_ids,
            "unknown_allowed":True,"not_applicable_allowed":True}
    return {"version":TAXONOMY_VERSION,"categories":categories,
            "product_families":deepcopy(PRODUCT_FAMILIES),
            "product_types":{i:{"id":i,"label":v[0],"group":v[1]} for i,v in PRODUCT_TYPES.items()},
            "product_type_aliases":deepcopy(PRODUCT_TYPE_ALIASES),
            "characteristics":characteristics,"customer_needs":deepcopy(CUSTOMER_NEEDS),
            "characteristic_aliases":deepcopy(CHARACTERISTIC_ALIASES),
            "removed_characteristics":deepcopy(REMOVED_CHARACTERISTICS),
            "formats":deepcopy(PRODUCT_FORMATS),"physical_packaging":deepcopy(PHYSICAL_PACKAGING),
            "commercial_presentations":deepcopy(COMMERCIAL_PRESENTATIONS),"variant_dimensions":deepcopy(VARIANT_DIMENSIONS),
            "measurement_units":deepcopy(MEASUREMENT_UNITS),"search_aliases":deepcopy(SEARCH_ALIASES)}

def classify_commercial_presentation(name):
    """Conservative suggestion helper. A plus sign alone is never evidence."""
    raw=str(name or "").lower()
    text=" "+_norm(name).replace("_"," ")+" "
    if re.search(r"\b(gift set|set dhurate)\b",text): return "gift_set"
    if re.search(r"\b(multipack|pack of|pakete me)\b",text): return "multipack"
    if re.search(r"\b(bundle|set|pakete produktesh)\b",text): return "bundle"
    if re.search(r"\+\s*(refill|rimbushje)\b",raw) or re.search(r"\b(plus refill|me refill|dhe refill)\b",text): return "bundle"
    if re.search(r"\b(refill|rimbushje)\b",text): return "refill"
    return "individual"

def suggested_primary_type(name, category=None):
    """Conservative name-only identity suggestion with explicit noun priority."""
    if classify_commercial_presentation(name) != "individual":
        return None
    text=" "+_norm(name).replace("_"," ")+" "
    patterns={
        "serum":r"\bserum\b",
        "cleanser":r"\b(cleanser|cleansing|pastrues|lares|micellar water|uje micelar)\b",
        "toner":r"\b(toner|tonik)\b",
        "exfoliant":r"\b(exfoliant|eksfoliues|scrub|peeling)\b",
        "shampoo":r"\b(shampoo|shampo)\b",
        "conditioner":r"\b(conditioner|balsam per floke)\b",
        "toothpaste":r"\b(toothpaste|paste dhembesh)\b",
        "mouthwash":r"\b(mouthwash|shpelares goje)\b",
        "toothbrush":r"\b(toothbrush|furce dhembesh)\b",
        "thermometer":r"\b(thermometer|termometer)\b",
        "nebulizer":r"\b(nebulizer|nebulizator)\b",
        "moisturizer":r"\b(moisturizer|moisturiser|moisturizing lotion|moisturising lotion|krem hidratues|lotion hidratues|hidratues)\b",
        # SPF is deliberately absent. It is a characteristic, not identity proof.
        "sun_protection":r"\b(sunscreen|sun cream|krem dielli|mbrojtes nga dielli)\b",
    }
    matches={type_id for type_id,pattern in patterns.items() if re.search(pattern,text)}
    # Hydrating/moisturizing language is descriptive when an explicit serum or
    # cleanser identity is present.
    if "serum" in matches or "cleanser" in matches:
        matches.discard("moisturizer")
    if len(matches)!=1:
        return None
    type_id=next(iter(matches))
    if category and type_id not in {x["id"] for x in compatible_product_types(category)}:
        return None
    return type_id

def public_discovery_metadata(product):
    """Expose only explicitly approved structured values."""
    meta=product.get("discovery_metadata") or {}
    if meta.get("status") != "approved": return {}
    return deepcopy(meta.get("values") or {})

def normalize_discovery_metadata(payload, *, allow_approval=False):
    """Validate the review state without promoting a suggestion to approved."""
    payload = payload if isinstance(payload, dict) else {}
    status = payload.get("status", "existing")
    if status not in {"existing", "suggested", "approved"}:
        raise ValueError("Unsupported discovery metadata status")
    if status == "approved" and not allow_approval:
        raise PermissionError("Approval requires an authorized server action")
    values = payload.get("values") or {}
    if not isinstance(values, dict):
        raise ValueError("Discovery metadata values must be an object")
    return {"status": status, "values": deepcopy(values)}

def approve_discovery_metadata(payload, *, category, subcategory, product_type_id,
                               reviewer_id):
    """Validate and stamp metadata inside an authenticated admin action."""
    product_type_id=resolve_product_type_id(product_type_id)
    if not product_type_id or not is_product_type_compatible(category,subcategory,product_type_id):
        raise ValueError("A compatible canonical product type is required for approval")
    normalized=normalize_discovery_metadata(
        {"status":"approved","values":(payload or {}).get("values") or {}},
        allow_approval=True)
    errors={}
    for identifier,value in list(normalized["values"].items()):
        canonical_id=resolve_characteristic_id(identifier)
        try:
            normalized["values"][canonical_id or identifier]=normalize_characteristic_value(
                category,subcategory,product_type_id,identifier,value)
            if canonical_id and canonical_id != identifier:
                normalized["values"].pop(identifier,None)
        except ValueError as exc:
            errors[identifier]=str(exc)
    if errors:
        raise ValueError({"invalid_values":errors})
    normalized["approved_by"]=str(reviewer_id)
    return normalized
