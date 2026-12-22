"""Deterministic, variant-safe product search for every storefront surface."""
from __future__ import annotations

import json
import math
import re
import time
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import product as cartesian_product
from pathlib import Path


SEARCH_VERSION = "5d.1.2"
MAX_QUERY_LENGTH = 160
MAX_PAGE_SIZE = 50
UNITS = {"ml", "l", "mg", "mcg", "g", "kg", "iu", "cfu", "%"}
MEASUREMENT_RE = re.compile(r"(?<!\w)(\d+(?:[.,]\d+)?)\s*(ml|l|mg|mcg|g|kg|iu|cfu|%)(?!\w)", re.I)
PACKAGE_RE = re.compile(r"(?<!\w)(\d+)\s*[x×]\s*(\d+(?:[.,]\d+)?)\s*(ml|l|mg|mcg|g|kg|iu|cfu)(?!\w)", re.I)
PROTECTED_RE = re.compile(r"^(?:spf\d+\+?|[a-z]\d+\+?|\d+(?:\.\d+)?(?:ml|l|mg|mcg|g|kg|iu|cfu|%)|\d+x\d+(?:\.\d+)?(?:ml|l|mg|mcg|g|kg|iu|cfu)|\d+)$", re.I)
TOKEN_RE = re.compile(r"\d+x\d+(?:\.\d+)?(?:ml|l|mg|mcg|g|kg|iu|cfu)|[a-z0-9]+(?:\.[0-9]+)?%?\+?|%", re.I)
_FALLBACK_ALIASES = {
    "larosh":"la roche posay", "la roche":"la roche posay", "larocheposay":"la roche posay",
    "la roche posay":"la roche posay", "cera ve":"cerave", "efaclar":"effaclar",
    "krem dielli":"dielli", "vitamina d3":"vitamin d3", "magnez":"magnesium",
    "lekure e thate":"dry skin", "shampo kunder zbokthit":"dandruff",
    "sy":"eye", "krem per sy":"eye cream",
}
CONNECTOR_WORDS = {"me", "per", "e", "te"}
PACK_DIMENSIONS = {"volume", "vellimi", "vellim", "weight", "pesha", "quantity", "sasia", "package", "paketimi"}
EXPLICIT_DIMENSIONS = {"size", "madhesia", "personal size", "orthopedic size", "shade", "nuanca",
                       "color", "ngjyra", "flavor", "shija", "strength", "doza", "formulation", "formulimi"}


@lru_cache(maxsize=120000)
def _normalize_cached(text):
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).lower()
    text = re.sub(r"(?<=\d),(?=\d)", ".", text)
    text = PACKAGE_RE.sub(lambda m: f"{m.group(1)}x{m.group(2).replace(',','.')}{m.group(3).lower()}", text)
    text = text.replace("&", " and ")
    text = re.sub(r"[-_/]+", " ", text)
    text = re.sub(r"[^a-z0-9.+%x\s]", " ", text)
    text = MEASUREMENT_RE.sub(lambda m: f"{m.group(1).replace(',','.')} {m.group(2).lower()}", text)
    return re.sub(r"\s+", " ", text).strip()


def normalize_text(value):
    return _normalize_cached(str(value or ""))


def _load_approved_aliases():
    path = Path(__file__).resolve().parents[1] / "config" / "search_dictionary_v5d1_active.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        return {normalize_text(rule["source"]): normalize_text(rule["target"]) for rule in payload["rules"]}
    except (OSError, ValueError, KeyError, TypeError):
        return dict(_FALLBACK_ALIASES)


APPROVED_ALIASES = _load_approved_aliases()


def compact_text(value):
    return re.sub(r"[^a-z0-9.+%]", "", normalize_text(value))


@lru_cache(maxsize=120000)
def _tokenize_cached(text):
    raw = TOKEN_RE.findall(text)
    tokens = []
    index = 0
    while index < len(raw):
        current = raw[index]
        if index + 1 < len(raw) and re.fullmatch(r"\d+(?:\.\d+)?", current) and raw[index + 1] in UNITS:
            tokens.append(current + raw[index + 1]); index += 2; continue
        if index + 1 < len(raw) and current in {"spf", "vitamin", "vitamina", "omega"} and re.fullmatch(r"\d+\+?|[a-z]\d+", raw[index + 1]):
            tokens.append(current + raw[index + 1])
            if current in {"vitamin", "vitamina", "omega"}: tokens.append(raw[index + 1])
            index += 2; continue
        tokens.append(current); index += 1
    return tuple(tokens)


def tokenize(value):
    return list(_tokenize_cached(normalize_text(value)))


def split_query_phrases(query):
    """Preserve decimal commas, but retain legacy comma-separated searches."""
    raw = re.sub(r"(?<=\d),(?=\d)", ".", str(query or ""))[:MAX_QUERY_LENGTH]
    return [part.strip() for part in re.split(r"\s*,\s*", raw) if part.strip()]


def clean_query_text(query):
    """Return the customer-visible request value without changing its meaning."""
    return re.sub(r"\s+", " ", str(query or "")).strip()[:MAX_QUERY_LENGTH]


def interpret_query(query, *, literal=False):
    raw = clean_query_text(query)
    normalized = normalize_text(raw)
    original_normalized = normalized
    exact_alias = None if literal else APPROVED_ALIASES.get(normalized)
    if exact_alias:
        normalized = exact_alias
    elif not literal:
        for source, target in sorted(APPROVED_ALIASES.items(), key=lambda item: len(item[0]), reverse=True):
            if source == target or (target.startswith(source) and target in normalized): continue
            normalized = re.sub(rf"(?<!\w){re.escape(source)}(?!\w)", target, normalized)
    tokens = tokenize(normalized)
    if len(tokens) > 1:
        tokens = [token for token in tokens if token not in CONNECTOR_WORDS]
    return {"raw":raw, "normalized":normalized, "original_normalized":original_normalized,
            "tokens":tokens, "alias_applied":exact_alias, "literal":bool(literal),
            "allow_fuzzy":not literal}


def _edit_distance_ok(query_token, candidate_token):
    if len(query_token) < 4 or PROTECTED_RE.match(query_token) or PROTECTED_RE.match(candidate_token): return False
    if abs(len(query_token) - len(candidate_token)) > 1: return False
    threshold = .80 if max(len(query_token), len(candidate_token)) <= 7 else .84
    return SequenceMatcher(None, query_token, candidate_token).ratio() >= threshold


def _field_index(values):
    normalized = [normalize_text(value) for value in values if value not in (None, "")]
    return {"phrases":normalized, "tokens":set(t for value in normalized for t in tokenize(value)),
            "compact":[compact_text(value) for value in normalized]}


def _match_token(token, index, *, fuzzy=True):
    if token in index["tokens"]: return 30, False
    if PROTECTED_RE.match(token):
        if token.startswith("spf") and f"{token}+" in index["tokens"]: return 28, False
        return None
    compact = compact_text(token)
    if len(compact) >= 4 and any(compact in field for field in index["compact"]): return 22, False
    if len(token) >= 3 and any(word.startswith(token) for word in index["tokens"]): return 16, False
    if fuzzy and any(_edit_distance_ok(token, word) for word in index["tokens"]): return 6, True
    return None


def _variant_values(variant):
    attrs = variant.get("attributes") or {}
    return [variant.get("name"), variant.get("variant_name"), variant.get("sku"), variant.get("barcode"),
            variant.get("size"), variant.get("volume"), variant.get("weight"), variant.get("quantity"),
            variant.get("flavor"), variant.get("shade"), variant.get("strength"), *attrs.values()]


def _resolved_variants(product):
    """Read legacy option_groups without changing the stored catalogue schema."""
    variants = [dict(v) for v in (product.get("variants") or []) if isinstance(v, dict)]
    groups = [g for g in (product.get("option_groups") or []) if isinstance(g, dict) and g.get("values")]
    for variant in variants:
        variant["_identity_resolution"] = "native" if variant.get("attributes") else "unresolved"
    if not variants or not groups: return variants
    combinations = list(cartesian_product(*(group["values"] for group in groups)))
    for index, variant in enumerate(variants):
        attrs = dict(variant.get("attributes") or {})
        if not attrs and index < len(combinations):
            attrs = {groups[pos].get("name") or f"option_{pos+1}": value.get("value")
                     for pos, value in enumerate(combinations[index]) if value.get("value") not in (None, "")}
            if attrs:
                variant["_identity_resolution"] = "cartesian_position"
        # SKU is the safest fallback when historical variant order changed.
        if variant.get("sku"):
            for group in groups:
                match = next((value for value in group["values"]
                              if str(value.get("sku") or "") == str(variant["sku"])), None)
                if match and match.get("value") not in (None, ""):
                    attrs[group.get("name") or "option"] = match["value"]
                    variant["_identity_resolution"] = "sku"
        variant["attributes"] = attrs
    return variants


def _dimension_kind(key):
    key = normalize_text(key)
    if key in PACK_DIMENSIONS or any(word in key for word in ("volume", "vellim", "weight", "pesh", "quantity", "sasi", "package", "paket")):
        return "pack"
    if key in EXPLICIT_DIMENSIONS or any(word in key for word in ("size", "madhesi", "orthopedic", "shade", "nuanc", "color", "ngjyr", "flavor", "shij", "strength", "doz", "formul")):
        return "explicit"
    return "unknown"


def _purchase_policy(product, variants, displayed, matched):
    """Conservative server-side policy; never infers formulation equivalence from names."""
    if not variants:
        return {"variant_selection_required":False, "direct_add_allowed":True,
                "direct_add_variant_id":None, "additional_variant_count":0}
    kinds = set(); safe_identity = True
    for variant in variants:
        if variant.get("_identity_resolution") not in {"native", "sku"}:
            safe_identity = False
        attrs = variant.get("attributes") or {}
        if not attrs:
            safe_identity = False; kinds.add("unknown")
        kinds.update(_dimension_kind(key) for key in attrs)
    pack_only = safe_identity and kinds == {"pack"}
    direct = bool(displayed and pack_only)
    return {"variant_selection_required":not direct, "direct_add_allowed":direct,
            "direct_add_variant_id":displayed.get("id") if direct else None,
            "additional_variant_count":max(0, len(variants)-1)}


def _approved_discovery_text(product):
    metadata = product.get("discovery_metadata") or {}
    if metadata.get("status") != "approved": return ""
    parts = []
    for value in (metadata.get("values") or {}).values():
        if isinstance(value, list): parts.extend(str(item) for item in value)
        elif isinstance(value, (str, int, float)): parts.append(str(value))
    return " ".join(parts)


def _as_datetime(value):
    if value in (None, ""): return None
    if isinstance(value, datetime): return value.replace(tzinfo=None)
    if isinstance(value, date): return datetime.combine(value, datetime.min.time())
    if isinstance(value, str):
        try: return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError: return None
    return None


def _active_manual_discount(entity, parent=None, now=None):
    try: discount = float(entity.get("discount_price") or 0)
    except (TypeError, ValueError): return None
    if discount <= 0: return None
    parent = parent or {}; now = now or datetime.now()
    start = _as_datetime(entity.get("discount_from")) or _as_datetime(parent.get("discount_from"))
    end = _as_datetime(entity.get("discount_until")) or _as_datetime(parent.get("discount_until"))
    if start and now < start: return None
    if end and now > end: return None
    return discount


def _number(value, fallback):
    try: return float(value)
    except (TypeError, ValueError): return fallback


def _promo_price(product, price, discount):
    if discount is not None: return price, discount
    try:
        from routes.promo import effective_price_with_promo
        promo_product = dict(product); promo_product["discount_price"] = None
        return effective_price_with_promo(promo_product, price, None)
    except Exception:
        return price, None


def _effective_variant(variant, product):
    price = _number(variant.get("price"), _number(product.get("price"), 0))
    discount = _active_manual_discount(variant, product)
    price, discount = _promo_price(product, price, discount)
    images = [item for item in (variant.get("images") or []) if item]
    attrs = variant.get("attributes") or {}
    size = (variant.get("size") or variant.get("volume") or variant.get("weight") or
            variant.get("quantity") or next(iter(attrs.values()), None))
    return {"id":str(variant.get("id") or variant.get("_id") or ""),
            "name":variant.get("variant_name") or variant.get("name") or size, "size":size,
            "image_url":variant.get("image_url") or (images[0] if images else product.get("image_url")),
            "price":price, "discount_price":discount, "effective_price":discount if discount is not None else price,
            "in_stock":variant.get("in_stock", product.get("in_stock", True)),
            "sku":variant.get("sku"), "barcode":variant.get("barcode")}


def _effective_parent(product):
    price = _number(product.get("price"), 0); discount = _active_manual_discount(product)
    price, discount = _promo_price(product, price, discount)
    return {"id":None, "name":None, "size":product.get("size"),
            "image_url":product.get("image_url") or ((product.get("images") or [None])[0]),
            "price":price, "discount_price":discount, "effective_price":discount if discount is not None else price,
            "in_stock":product.get("in_stock", True), "sku":product.get("sku"), "barcode":product.get("barcode")}


@dataclass
class RankedProduct:
    product: dict
    score: float
    matched_variant: dict | None
    displayed_variant: dict | None
    eligible_variants: list[dict]
    fuzzy: bool = False

    @property
    def display(self): return self.displayed_variant or _effective_parent(self.product)


def _display_variant(variants):
    if not variants: return None
    return min(variants, key=lambda row: (row.get("in_stock") is False, row["effective_price"], row.get("id") or ""))


def _rank_product(product, intent, *, min_price=None, max_price=None, stock_only=False, discount_only=False,
                  no_discount=False):
    query = intent["normalized"]; query_tokens = intent["tokens"]
    if not query_tokens: return None
    shared_values = [product.get("name"), product.get("brand"), product.get("category"),
                     product.get("subcategory"), product.get("product_type"), _approved_discovery_text(product),
                     product.get("key_ingredients"), product.get("description")]
    parent_shared = _field_index(shared_values)
    parent_protected = _field_index([product.get("name"), product.get("size"), product.get("sku"), product.get("barcode")])
    parent_short = _field_index([product.get("name"), product.get("brand"), product.get("product_type"),
                                 product.get("size"), product.get("sku"), product.get("barcode")])
    variants = _resolved_variants(product)
    variant_indexes = [(v, _field_index(_variant_values(v))) for v in variants]
    parent_results = {
        token:_match_token(token, parent_protected if PROTECTED_RE.match(token)
                           else parent_short if len(token) <= 2 else parent_shared,
                           fuzzy=intent.get("allow_fuzzy", True))
        for token in query_tokens
    }

    eligible_raw = []; variant_constraint_used = False
    if variant_indexes:
        token_has_variant = {t:any(_match_token(t, index, fuzzy=intent.get("allow_fuzzy", True)) is not None
                                   for _, index in variant_indexes) for t in query_tokens}
        for variant, index in variant_indexes:
            scores = []; fuzzy = False; valid = True
            for token in query_tokens:
                variant_result = _match_token(token, index, fuzzy=intent.get("allow_fuzzy", True))
                protected = bool(PROTECTED_RE.match(token))
                shared_protected_identity = protected and parent_results[token] is not None and not token_has_variant[token]
                constrained = bool(token_has_variant[token] or (protected and not shared_protected_identity))
                variant_constraint_used = variant_constraint_used or constrained
                result = variant_result if constrained else (parent_results[token] or variant_result)
                if result is None: valid = False; break
                scores.append(result[0]); fuzzy = fuzzy or result[1]
            if valid: eligible_raw.append((variant, sum(scores), fuzzy))
        if not eligible_raw: return None
    else:
        scores = []; fuzzy = False
        for token in query_tokens:
            result = parent_results[token]
            if result is None: return None
            scores.append(result[0]); fuzzy = fuzzy or result[1]

    if variants:
        eligible = []; raw_by_id = {}
        for variant, token_score, fuzzy in eligible_raw:
            effective = _effective_variant(variant, product)
            if min_price is not None and effective["effective_price"] < float(min_price): continue
            if max_price is not None and effective["effective_price"] > float(max_price): continue
            if stock_only and effective["in_stock"] is False: continue
            if discount_only and effective["discount_price"] is None: continue
            if no_discount and effective["discount_price"] is not None: continue
            eligible.append(effective); raw_by_id[effective["id"]] = (variant, token_score, fuzzy)
        if not eligible: return None
        displayed = _display_variant(eligible)
        chosen_raw, token_score, fuzzy_used = raw_by_id[displayed["id"]]
        matched = displayed if variant_constraint_used else None
    else:
        displayed = None; matched = None; effective = _effective_parent(product)
        if min_price is not None and effective["effective_price"] < float(min_price): return None
        if max_price is not None and effective["effective_price"] > float(max_price): return None
        if stock_only and effective["in_stock"] is False: return None
        if discount_only and effective["discount_price"] is None: return None
        if no_discount and effective["discount_price"] is not None: return None
        eligible = []; token_score = sum(scores); fuzzy_used = fuzzy

    name = normalize_text(product.get("name")); brand = normalize_text(product.get("brand"))
    sku = normalize_text(product.get("sku")); barcode = normalize_text(product.get("barcode")); score = token_score
    if query and query == barcode: score += 1000
    elif query and query == sku: score += 980
    if variants and displayed:
        raw_variant = raw_by_id[displayed["id"]][0]
        if query == normalize_text(raw_variant.get("barcode")): score += 1100
        elif query == normalize_text(raw_variant.get("sku")): score += 1080
    if query == name: score += 900
    elif query and query in name: score += 360
    elif name.startswith(query): score += 300
    if query == brand: score += 300
    if brand and query.startswith(brand) and len(query_tokens) > len(tokenize(brand)): score += 240
    if query and query in f"{brand} {name}": score += 180
    weights = ((product.get("name"),55),(product.get("brand"),35),(product.get("product_type"),22),
               (product.get("subcategory"),18),(product.get("category"),14),(_approved_discovery_text(product),12),
               (product.get("key_ingredients"),8),(product.get("description"),3))
    for value, weight in weights:
        field_tokens = set(tokenize(value)); score += sum(weight for token in query_tokens if token in field_tokens)
    if matched: score += 80
    if (displayed or _effective_parent(product)).get("in_stock") is not False: score += 3
    if product.get("is_best_seller"): score += 1.5
    if product.get("is_pharmacist_choice"): score += 1
    return RankedProduct(product, score, matched, displayed, eligible, fuzzy_used)


def _catalogue_spelling(query_intent, rows):
    """Return a conservative customer-facing correction from actual matched fields."""
    if not rows or query_intent.get("literal"):
        return None
    target = query_intent.get("alias_applied")
    if target:
        for row in rows:
            for value in (row.product.get("brand"), row.product.get("name"), row.product.get("product_type")):
                if value and normalize_text(value) == target:
                    return str(value).strip()
                for word in re.findall(r"[A-Za-zÀ-ž0-9+.-]+", str(value or "")):
                    if normalize_text(word) == target:
                        return word
        return " ".join(part.capitalize() for part in target.split())
    if not all(row.fuzzy for row in rows):
        return None
    query_tokens = query_intent.get("tokens") or []
    if not query_tokens or any(PROTECTED_RE.match(token) for token in query_tokens):
        return None
    candidates = []
    for row in rows[:8]:
        for value in (row.product.get("name"), row.product.get("brand"), row.product.get("product_type")):
            candidates.extend(re.findall(r"[A-Za-zÀ-ž0-9+.-]+", str(value or "")))
    corrected = []
    changed = False
    for token in query_tokens:
        ranked = sorted(((SequenceMatcher(None, token, normalize_text(candidate)).ratio(), candidate)
                         for candidate in candidates if _edit_distance_ok(token, normalize_text(candidate))),
                        reverse=True)
        if ranked:
            corrected.append(ranked[0][1]); changed = True
        else:
            corrected.append(token)
    return " ".join(corrected) if changed else None


def search_products(products, query, *, page=1, page_size=20, sort="relevance", min_price=None,
                    max_price=None, stock_only=False, discount_only=False, no_discount=False, timings=None,
                    literal=False):
    started = time.perf_counter(); phrases = split_query_phrases(query)
    intents = [interpret_query(part, literal=literal) for part in phrases] or [interpret_query(query, literal=literal)]
    interpretation_done = time.perf_counter(); ranked = []; matching_seconds = 0.0
    for product in products:
        if product.get("is_deleted") is True: continue
        before = time.perf_counter()
        matches = [_rank_product(product, intent, min_price=min_price, max_price=max_price,
                                 stock_only=stock_only, discount_only=discount_only,
                                 no_discount=no_discount) for intent in intents]
        matching_seconds += time.perf_counter() - before
        match = max((item for item in matches if item), key=lambda item:item.score, default=None)
        if match: ranked.append(match)
    ranking_started = time.perf_counter()
    ranked.sort(key=lambda row:(-row.score, normalize_text(row.product.get("name")), str(row.product.get("_id"))))
    if sort == "price-low": ranked.sort(key=lambda row:(row.display["effective_price"], -row.score, str(row.product.get("_id"))))
    elif sort == "price-high": ranked.sort(key=lambda row:(-row.display["effective_price"], -row.score, str(row.product.get("_id"))))
    elif sort == "newest": ranked.sort(key=lambda row:str(row.product.get("_id")), reverse=True)
    total = len(ranked); page = max(int(page or 1), 1); page_size = min(max(int(page_size or 20), 1), MAX_PAGE_SIZE)
    page_rows = ranked[(page-1)*page_size:page*page_size]
    correction = _catalogue_spelling(intents[0], page_rows) if len(intents) == 1 else None
    finished = time.perf_counter()
    if timings is not None:
        timings.update({"interpretation_ms":(interpretation_done-started)*1000,
                        "matching_ms":matching_seconds*1000,
                        "ranking_pagination_ms":(finished-ranking_started)*1000,
                        "total_in_memory_ms":(finished-started)*1000})
    return {"version":SEARCH_VERSION, "query":interpret_query(query, literal=literal), "matches":page_rows, "total_count":total,
            "page":page, "page_size":page_size, "total_pages":math.ceil(total/page_size) if total else 0,
            "correction_suggestion":correction}


SEARCH_PROJECTION = {"name":1,"brand":1,"category":1,"subcategory":1,"product_type":1,"description":1,
    "key_ingredients":1,"size":1,"sku":1,"barcode":1,"price":1,"discount_price":1,"discount_from":1,
    "discount_until":1,"in_stock":1,"image_url":1,"images":1,"variants":1,"option_groups":1,"is_best_seller":1,
    "is_pharmacist_choice":1,"featured":1,"offer_status":1,"favorites":1,"discovery_metadata":1,
    "labels":1,"created_at":1,"is_deleted":1}


def search_collection(collection, query, *, base_filter=None, page=1, page_size=20, sort="relevance",
                      min_price=None, max_price=None, stock_only=False, discount_only=False,
                      no_discount=False, timings=None, literal=False):
    mongo_filter = {"is_deleted":{"$ne":True}, **(base_filter or {})}
    retrieval_started = time.perf_counter(); products = list(collection.find(mongo_filter, SEARCH_PROJECTION))
    retrieval_done = time.perf_counter()
    result = search_products(products, query, page=page, page_size=page_size, sort=sort, min_price=min_price,
                             max_price=max_price, stock_only=stock_only, discount_only=discount_only,
                             no_discount=no_discount, timings=timings, literal=literal)
    if timings is not None:
        timings["database_retrieval_ms"] = (retrieval_done-retrieval_started)*1000
        timings["candidate_count"] = len(products)
        timings["total_request_ms"] = timings["database_retrieval_ms"] + timings["total_in_memory_ms"]
    return result


def apply_match_display(product, row):
    result = dict(product); display = row.display
    policy = _purchase_policy(product, _resolved_variants(product), row.displayed_variant, row.matched_variant)
    result.update({"price":display["price"], "discount_price":display["discount_price"],
                   "image_url":display["image_url"], "size":display["size"], "in_stock":display["in_stock"],
                   "displayed_variant":row.displayed_variant, "matched_variant":row.matched_variant,
                   "eligible_variants":row.eligible_variants, **policy})
    result["product_url"] = f"/product/{product.get('_id')}" + (f"?variant={display['id']}" if display.get("id") else "")
    if row.displayed_variant is not None:
        # The selected variant's already-validated commercial state controls the card.
        result["offer_status"] = "active" if display["discount_price"] is not None else None
        result["discount_from"] = None
        result["discount_until"] = None
    return result


def serialize_match(row):
    product = row.product; display = row.display
    variants = [_effective_variant(v, product) for v in _resolved_variants(product)]
    policy = _purchase_policy(product, _resolved_variants(product), row.displayed_variant, row.matched_variant)
    return {"id":str(product.get("_id")), "name":product.get("name"), "brand":product.get("brand") or "",
        "category":product.get("category"), "subcategory":product.get("subcategory"),
        "price":display["price"], "discount_price":display["discount_price"], "image_url":display["image_url"],
        "size":display["size"] or "", "in_stock":display["in_stock"], "displayed_variant":row.displayed_variant,
        "matched_variant":row.matched_variant, "available_variants":variants,
        "eligible_variant_ids":[v["id"] for v in row.eligible_variants], **policy,
        "is_best_seller":bool(product.get("is_best_seller")),
        "is_pharmacist_choice":bool(product.get("is_pharmacist_choice")),
        "product_url":f"/product/{product.get('_id')}" + (f"?variant={display['id']}" if display.get("id") else "")}


def serialize_listing_product(product, *, is_favorite=False):
    """Serialize an already-resolved listing row without re-running variant logic.

    Search rows have been resolved by ``apply_match_display``. Ordinary listing
    rows intentionally remain parent-level. This adapter preserves that server
    decision for every AJAX renderer instead of making the browser infer a
    variant from price, order, or availability.
    """
    product_id = str(product.get("_id"))
    variants = product.get("variants") or []
    eligible_variants = product.get("eligible_variants") or []
    displayed = product.get("displayed_variant")
    direct_add_allowed = bool(product.get("direct_add_allowed", not variants))
    direct_add_variant_id = product.get("direct_add_variant_id") if direct_add_allowed else None
    return {
        "id": product_id,
        "name": product.get("name"),
        "brand": product.get("brand", ""),
        "price": product.get("price"),
        "discount_price": product.get("discount_price"),
        "offer_type": product.get("offer_type"),
        "multi_buy_type": product.get("multi_buy_type"),
        "offer_badge_text": product.get("offer_badge_text"),
        "offer_detail_text": product.get("offer_detail_text"),
        "image_url": product.get("image_url"),
        "images": product.get("images", []),
        "category": product.get("category"),
        "subcategory": product.get("subcategory"),
        "in_stock": product.get("in_stock", True),
        "size": product.get("size", ""),
        "is_best_seller": bool(product.get("is_best_seller")),
        "is_pharmacist_choice": bool(product.get("is_pharmacist_choice")),
        "featured": bool(product.get("featured")),
        "labels": product.get("labels", []),
        "is_favorite": bool(is_favorite),
        "auto_oct_discount": bool(product.get("auto_oct_discount")),
        "auto_bf_discount": bool(product.get("auto_bf_discount")),
        "bf_badge_pct": product.get("bf_badge_pct"),
        "display_price": product.get("display_price", product.get("price")),
        "display_original_price": product.get("display_original_price"),
        "discount_until": product.get("discount_until"),
        "product_url": product.get("product_url") or f"/product/{product_id}",
        "displayed_variant": displayed,
        "matched_variant": product.get("matched_variant"),
        "eligible_variant_ids": [
            str(variant.get("id")) for variant in eligible_variants if variant.get("id") is not None
        ],
        "direct_add_allowed": direct_add_allowed,
        "direct_add_variant_id": str(direct_add_variant_id) if direct_add_variant_id is not None else None,
        "variant_selection_required": bool(product.get("variant_selection_required", bool(variants))),
        "additional_variant_count": int(product.get("additional_variant_count") or max(0, len(variants) - 1)),
    }
