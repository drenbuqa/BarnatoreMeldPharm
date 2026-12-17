from flask import Blueprint, render_template, session, redirect, url_for, request, jsonify, flash, abort
from models.db import mongo
from models.product import Product
from models.order import Order
from models.user import User
from models.categories import CATEGORIES
from models.banner import Banner
from models.conversation import Conversation
from services.discovery import search_result_contract
from services.product_taxonomy import (
    BADGE_PRIORITIES, public_characteristic_config, resolve_category,
    resolve_subcategory,
)
from flask_login import current_user, login_required
from bson import ObjectId
import uuid
import re
import json
import math
import urllib.request
import urllib.error
import os
import ssl
import certifi
from dotenv import load_dotenv
import time
import random

# Load .env into environment for local development (keys remain on server only)
load_dotenv()

main = Blueprint('main', __name__)

_HOME_CACHE_TTL_SECONDS = int(os.getenv('HOME_CACHE_TTL_SECONDS', '300'))
_HOME_CACHE: dict[str, object] = {
    'expires_at': 0.0,
    'payload': None,
}


def _get_guest_id():
    """Get or create a stable guest ID stored in session"""
    if 'guest_id' not in session:
        session['guest_id'] = 'guest_' + uuid.uuid4().hex
    return session['guest_id']


def _normalize_chat_query(value):
    return str(value or '').strip()


# Maps symptom/need phrases → product ingredient/type keywords for database search
_SYMPTOM_TO_SEARCH = {
    'dhimbje koke': 'paracetamol ibuprofen analgjezik',
    'headache': 'paracetamol ibuprofen analgjezik',
    'migrenë': 'migraine paracetamol ibuprofen',
    'grip': 'flu ftohje vitamin c zink echinacea',
    'ftohje': 'grip flu vitamin c zink echinacea decongestant',
    'kollë': 'cough syrup shurup kollë bronkit',
    'alergjia': 'antihistamin loratadin cetirizin allergy rhinit',
    'stomak': 'antacid gastrit omeprazol pantoprazol digestiv',
    'refluks': 'antacid omeprazol refluks gastrit',
    'diare': 'probiotik loperamide elektrolitë zorrë',
    'konstipacion': 'laksativ fibra probiotik macrogol',
    'gjumë': 'melatonin sleep relaksim valerian',
    'stres': 'magnez ashwagandha stres relaksim b-complex',
    'ankth': 'magnez valerian ashwagandha relaksim',
    'lodhje': 'b12 hekur magnez energy fatigue multivitamin',
    'presion': 'magnez omega 3 hipertension',
    'kolesterol': 'omega 3 statin kolesterol berberine',
    'diabet': 'glukozë sheqer chromium berberine metformin',
    'imunitet': 'vitamin c zink echinacea propolis probiotik',
    'dhimbje muskulore': 'magnez krem muskulor ibuprofen',
    'plagë': 'antiseptik betadine kloheksidin bandazh',
    'sy': 'pika sysh lacrime artificiale konjunktivit',
    'vesh': 'pika veshësh otit cerumen',
    'dhëmbë': 'pasta dhëmbësh gingival mouthwash',
    'humbje peshe': 'diet slimming metabolism carnitine',
    'shtatzëni': 'acid folik multivitamin prenatal hekur',
}

_CHATBOT_QUERY_EXPANSIONS = {
    # Skin
    'akne': ['akne', 'acne', 'pimple', 'blemish', 'breakout', 'papule', 'comedone'],
    'hidrat': ['hidratues', 'hydrat', 'moistur', 'dry skin', 'lëkurë e thatë'],
    'diell': ['diell', 'sun', 'spf', 'uv', 'sunscreen', 'solar', 'bronzim'],
    'lëkur': ['lëkur', 'lekur', 'skin', 'derma', 'face', 'fytyrë', 'serum', 'tonik'],
    'anti aging': ['anti aging', 'anti-aging', 'rrudhat', 'wrinkle', 'aging', 'rinovim'],
    'njolla': ['njolla', 'hiperpigmentim', 'dark spot', 'pigment', 'tone', 'brightening'],
    'sensitive': ['sensitive', 'lëkurë e ndjeshme', 'ndjeshme', 'e kuqe', 'skuqje'],
    # Hair & body
    'flok': ['flok', 'hair', 'shampoo', 'shampo', 'conditioner', 'maskë flokësh', 'rënie flokësh'],
    'trup': ['trup', 'body', 'locion', 'krem trupi', 'dush', 'shower'],
    # Supplements & vitamins
    'vitamin': ['vitamin', 'multivitamin', 'supplement', 'suplemente', 'omega', 'zink', 'minerale', 'magnez'],
    'suplement': ['suplement', 'supplement', 'vitamin', 'omega', 'zink', 'minerale', 'magnez', 'probiotik'],
    'probiotik': ['probiotik', 'probiotic', 'flora', 'zorrë', 'tretje', 'mikrobiotë'],
    'imunitet': ['imunitet', 'imunitetin', 'immunity', 'echinacea', 'vitamin c', 'zink', 'propolis'],
    'energji': ['energji', 'energy', 'lodhje', 'fatigue', 'b12', 'hekur', 'iron', 'magnez'],
    'kolesterol': ['kolesterol', 'cholesterol', 'omega 3', 'trigliceride', 'zemër'],
    'diabet': ['diabet', 'diabetes', 'sheqer', 'glukozë', 'insulin', 'glicemi'],
    # Baby & family
    'baby': ['baby', 'fëmij', 'femij', 'pelen', 'formula', 'infant', 'foshnjë', 'lodër'],
    'shtatzëni': ['shtatzëni', 'shtatzen', 'shtatzani', 'graviditet', 'folat', 'acid folik', 'mami'],
    # Pain & cold
    'dhimbje': ['dhimbje', 'pain', 'ibuprofen', 'paracetamol', 'analgjezik', 'koke', 'muskulor'],
    'dhimbje koke': ['headache', 'migrenë', 'migraine', 'tension', 'paracetamol', 'ibuprofen'],
    'grip': ['grip', 'flu', 'ftohje', 'cold', 'hundë', 'kollë', 'temperature', 'ethe', 'febër'],
    'kollë': ['kollë', 'cough', 'bronkit', 'frymëmarrje', 'syrup', 'shurup'],
    'alergjia': ['alergjia', 'allergy', 'antihistamin', 'rhinit', 'sytë', 'hundë', 'sezonale'],
    # Digestive
    'stomak': ['stomak', 'stomach', 'gastrit', 'refluks', 'antacid', 'tretje', 'dispepsi'],
    'konstipacion': ['konstipacion', 'constipation', 'laksativ', 'fibra', 'zorrë'],
    'diare': ['diare', 'diarrhea', 'probiotik', 'elektrolitë', 'zorrë'],
    # Sleep & stress
    'gjumë': ['gjumë', 'sleep', 'insomni', 'melatonin', 'relaksim', 'ankth'],
    'stres': ['stres', 'stress', 'ankth', 'anxiety', 'magnez', 'ashwagandha', 'relaksim'],
    # Other
    'sy': ['sy', 'eye', 'pika sysh', 'konjunktivit', 'lodhje sysh'],
    'vesh': ['vesh', 'ear', 'pika veshësh', 'otit'],
    'dhëmbë': ['dhëmbë', 'dheмbe', 'gojë', 'oral', 'pasta dhëmbësh', 'gingival'],
    'plagë': ['plagë', 'wound', 'plaga', 'antiseptik', 'bandazh', 'dezinfektim'],
    'presion': ['presion', 'blood pressure', 'hipertension', 'magnez', 'omega'],
    'humbje peshe': ['humbje peshe', 'diete', 'diet', 'slimming', 'metabolism', 'kalorite'],
    'muskulor': ['muskulor', 'muscle', 'kreme muskulore', 'kreatin', 'protein', 'sport', 'artitriti'],
}


def _expand_chatbot_query(query_text):
    normalized = _normalize_chat_query(query_text).lower()
    if not normalized:
        return normalized, []

    expanded_terms = []
    for raw_term in re.split(r'\s+', normalized):
        term = raw_term.strip()
        if term:
            expanded_terms.append(term)

    # Symptom → product ingredient mapping (checked first for longest match)
    for symptom, product_terms in sorted(_SYMPTOM_TO_SEARCH.items(), key=lambda x: -len(x[0])):
        if symptom in normalized:
            expanded_terms.extend(product_terms.split())
            break  # one symptom match is enough to anchor the search

    # General synonym expansion
    for key, values in _CHATBOT_QUERY_EXPANSIONS.items():
        if key in normalized:
            expanded_terms.extend(values)

    seen = set()
    deduped_terms = []
    for term in expanded_terms:
        normalized_term = term.lower().strip()
        if normalized_term and normalized_term not in seen:
            seen.add(normalized_term)
            deduped_terms.append(normalized_term)

    return normalized, deduped_terms


def _chatbot_search_terms(query_text):
    return _expand_chatbot_query(query_text)


def _rank_best_random(rows, limit):
    """Order products with 'best' ones more likely near the top, but not
    guaranteed — weighted random shuffle (Efraimidis-Spirakis) so plain
    products from other categories still surface, not just best-sellers."""
    def weight(p):
        w = 1.0
        if p.get('is_best_seller'):
            w += 3
        if p.get('is_pharmacist_choice'):
            w += 2
        if p.get('discount_price'):
            w += 1
        return w
    def key(p):
        u = random.random()
        return u ** (1.0 / weight(p))
    ranked = sorted(rows, key=key, reverse=True)
    return ranked[:limit]


REGULAR_PRODUCTS_HOME_COUNT = 24  # multiple of 6/4/3/2 so the grid never ends with a partial row

from routes.promo import (
    apply_oct_5pct_discount as _apply_oct_5pct_discount,
    is_oct_promo_active as _is_oct_promo_active,
    apply_bf_discounts as _apply_bf_discounts,
    get_bf_promo_status,
)


def _apply_active_promo(products):
    """Apply whichever auto-promo is currently live (BF takes priority over Oct)."""
    if get_bf_promo_status()['active']:
        return _apply_bf_discounts(products)
    if _is_oct_promo_active():
        return _apply_oct_5pct_discount(products)
    return products


def _get_home_payload():
    now = time.time()
    cached_payload = _HOME_CACHE.get('payload')
    expires_at = float(_HOME_CACHE.get('expires_at') or 0.0)
    if cached_payload and now < expires_at:
        return cached_payload

    # Run offer expiry cleanup once before the three product queries below,
    # so each individual method doesn't repeat it (they're all throttled anyway,
    # but an explicit single call avoids three monotonic clock reads).
    Product.revert_expired_offers()

    from datetime import datetime as _dt_home
    _now_home = _dt_home.now()
    _featured_rows = list(mongo.db.products.find({
        "discount_price": {"$ne": None, "$gt": 0},
        "is_deleted": {"$ne": True},
        "in_stock": {"$ne": False},
        "$or": [
            {"discount_from": {"$exists": False}},
            {"discount_from": None},
            {"discount_from": {"$lte": _now_home}},
        ],
    }).limit(200))
    featured_products = Product._decorate_products(_rank_best_random(_featured_rows, 16))

    _best_seller_rows = list(mongo.db.products.find({
        "is_best_seller": True,
        "is_deleted": {"$ne": True},
        "in_stock": {"$ne": False},
    }).limit(200))
    best_sellers = Product._decorate_products(_rank_best_random(_best_seller_rows, 16))


    # Category spotlight carousels
    _suplemente_rows = list(mongo.db.products.find({
        "category": "Suplemente & Vitamina",
        "is_deleted": {"$ne": True},
        "in_stock": {"$ne": False},
    }).limit(100))
    suplemente_products = Product._decorate_products(_rank_best_random(_suplemente_rows, 16))
    suplemente_products = _apply_active_promo(suplemente_products)

    kujdes_products = []

    # Apply virtual discount to non-discounted products in all homepage sections
    best_sellers       = _apply_active_promo(best_sellers)

    offer_banners = Banner.get_active()

    from models.categories import CATEGORIES
    category_images = {}
    for cat_name in CATEGORIES.keys():
        # Prefer a discounted/featured product for a more visual image
        product = mongo.db.products.find_one(
            {"category": cat_name, "is_deleted": {"$ne": True},
             "image_url": {"$exists": True, "$nin": [None, ""]},
             "discount_price": {"$ne": None, "$gt": 0}},
            {"image_url": 1},
            sort=[("_id", -1)]
        )
        if not product:
            product = mongo.db.products.find_one(
                {"category": cat_name, "is_deleted": {"$ne": True},
                 "image_url": {"$exists": True, "$nin": [None, ""]}},
                {"image_url": 1},
                sort=[("_id", -1)]
            )
        if product and product.get("image_url"):
            category_images[cat_name] = product["image_url"]

    payload = {
        'featured_products': featured_products,
        'best_sellers': best_sellers,
        'offer_banners': offer_banners,
        'category_images': category_images,
        'suplemente_products': suplemente_products,
        'kujdes_products': kujdes_products,
        'show_oct_promo': _is_oct_promo_active(),
    }
    _HOME_CACHE['payload'] = payload
    # Cache expires at the next full minute, so offer start times take effect within 60s
    _HOME_CACHE['expires_at'] = now + min(max(_HOME_CACHE_TTL_SECONDS, 1), 300)
    return payload


def _load_chatbot_catalog_candidates(limit=120):
    try:
        products = Product.get_all() or []
    except Exception:
        products = []

    if not products:
        return []

    # Keep the candidate pool bounded so ranking stays cheap even if the catalog grows.
    return products[:limit]


def _rank_chatbot_products(products, query_text, prefer_offers=False, limit=5):
    normalized, terms = _chatbot_search_terms(query_text)
    ranked = []

    for product in products or []:
        name = str(product.get('name') or '').lower()
        brand = str(product.get('brand') or '').lower()
        category = str(product.get('category') or '').lower()
        subcategory = str(product.get('subcategory') or '').lower()
        size = str(product.get('size') or '').lower()
        description = str(product.get('description') or '').lower()
        searchable_text = ' '.join([name, brand, category, subcategory, size, description]).strip()

        score = 0
        if normalized and normalized in searchable_text:
            score += 8

        for term in terms:
            if term in name:
                score += 5
            elif term in brand:
                score += 4
            elif term in subcategory:
                score += 4
            elif term in category:
                score += 3
            elif term in description:
                score += 2
            elif term in size:
                score += 1

        if product.get('is_best_seller'):
            score += 2
        if product.get('is_pharmacist_choice'):
            score += 2
        if prefer_offers and product.get('discount_price') not in (None, 0, 0.0):
            score += 3

        ranked.append((score, product))

    ranked.sort(key=lambda item: (
        item[0],
        0 if item[1].get('discount_price') in (None, 0, 0.0) else 1,
        str(item[1].get('_id') or '')
    ), reverse=True)

    return [product for _, product in ranked[:limit]]


def _find_chatbot_products(query_text, limit=5):
    normalized_query, terms = _expand_chatbot_query(query_text)
    if not normalized_query:
        return []

    # Try the built-in search first, then rank against the broader catalog if it is too narrow.
    exact_products, _, _ = Product.get_paginated(
        page=1,
        per_page=limit,
        search_query=normalized_query,
        sort='relevance'
    )
    if exact_products:
        ranked_exact = _rank_chatbot_products(exact_products, normalized_query, limit=limit)
        if ranked_exact:
            return ranked_exact

    broad_candidates = _load_chatbot_catalog_candidates(limit=120)
    if not broad_candidates:
        return []

    return _rank_chatbot_products(broad_candidates, normalized_query, limit=limit)


def _product_summary(product):
    price = product.get('discount_price') or product.get('price') or 0
    brand = product.get('brand') or 'Pa markë'
    category = product.get('subcategory') or product.get('category') or 'Produkt'
    size = product.get('size') or ''
    stock = 'Në stok' if product.get('in_stock', True) else 'Jashtë stokut'
    details = [brand, category]
    if size:
        details.append(str(size))
    details.append(stock)
    return {
        'id': str(product.get('_id')),
        'name': product.get('name'),
        'brand': product.get('brand'),
        'category': product.get('category'),
        'subcategory': product.get('subcategory'),
        'size': product.get('size'),
        'price': product.get('price'),
        'discount_price': product.get('discount_price'),
        'image_url': product.get('image_url'),
        'summary': f"{product.get('name')} — {' • '.join([part for part in details if part])} — €{float(price):.2f}"
    }


def _build_products_url(user_query='', category=None, subcategory=None):
    params = {}
    if user_query:
        params['search'] = user_query
    if category:
        params['category'] = category
    if subcategory:
        params['subcategory'] = subcategory
    return url_for('main.products', **params) if params else url_for('main.products')


def _call_openai_chat(user_query, products_context, conversation_history=None, selected_category=None, selected_subcategory=None, include_offers=False, offers_context=None):
    api_key = (os.getenv('OPENAI_API_KEY') or os.getenv('GEMINI_API_KEY') or '').strip()
    if not api_key:
        return None

    api_url = os.getenv('OPENAI_API_URL') or os.getenv('GEMINI_API_URL') or 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions'
    model = os.getenv('OPENAI_MODEL') or os.getenv('GEMINI_MODEL') or 'gemini-2.5-flash'

    context_lines = []
    for product in products_context[:8]:
        context_lines.append(product['summary'])

    pharmacy_location = os.getenv('PHARMACY_LOCATION', 'Rruga Eqrem Çabej 72, Prishtinë, Kosovë')
    
    system_prompt = (
        'Ti je asistenti profesional i farmacisë Barnatore Meld Pharm — farmaci online në Kosovë. '
        'GJITHMONË përgjigju VETËM në gjuhën shqipe. Mos shkruaj asnjëherë në anglisht apo gjuhë tjetër. '
        'Roli yt: ndihmon klientët të gjejnë produktet e duhura, u jep këshilla profesionale farmaceutike, '
        'dhe u tregon informacion për farmacitë, kategorinë, markat dhe ofertat. '
        '\n\nFarmacia jonë shet produkte në këto kategori kryesore:\n'
        '- Dermokozmetikë (Kundër Akneve, Anti-aging & Rrudhat, Hidratues, Mbrojtje nga Dielli, Serum, Tonik, Pastrime)\n'
        '- Flokët (Shampo, Kondicionerë, Maska, Kundër rënies së flokëve, Leshteriku)\n'
        '- Suplementë & Vitamina (Vitamina C/D/B, Magnez, Omega-3, Probiotikë, Hekur, Kolagjen, Energia)\n'
        '- Baby & Mami (Kujdesi për lëkurën e foshnjës, produktet për shtatzëninë, ushqimi)\n'
        '- Higjiena Gojore (Pasta dhëmbësh, Fije dentale, Gargara)\n'
        '- Parfumeri & Kozmetikë\n'
        '\nMarkat kryesore: Eucerin, La Roche-Posay, Vichy, Avène, CeraVe, Bioderma, Neutrogena, Cetaphil, Nuxe, '
        'Lierac, SVR, Uriage, Dermaceutic, Medik8, Isdin, Rilastil, Mixa, Caudalie, Weleda, Mustela, '
        'Pharmaceris, Klorane, Rene Furterer, Ducray, Vichy Dercos.\n'
        '\nAdresa fizike: ' + pharmacy_location + '\n'
        '\nUdhëzime për përgjigjet:\n'
        '1. Kur ke produkte të disponueshme nga konteksti, prezento ato me emrin, markën dhe çmimin — mos pyet për informacion shtesë.\n'
        '2. Kur nuk ke produkte specifikë, jep këshilla të dobishme për shqetësimin e klientit (p.sh. për lëkurë të thatë, akneve, flokë) dhe sugjero kategorinë ku mund të gjejë.\n'
        '3. Për pyetje mjekësore serioze (barëra me recetë, sëmundje specifike), thuaji të konsultohet me farmacistin ose mjekun.\n'
        '4. Përgjigju shkurt dhe qartë — 2-4 fjali maksimum, pastaj produktet. Mos bëj lista të gjata teksti.\n'
        '5. Mos përdor simbole ** ose ### ose bullet points me *. Teksti duhet të jetë i thjeshtë dhe i lexueshëm.\n'
        '6. Përshëndetjet i kthe me ngrohtësi dhe pyet si mund të ndihmosh.\n'
        '7. Gjithmonë je i ndihmëshëm, profesional dhe i sjellshëm.'
    )
    
    if include_offers and offers_context:
        system_prompt += '\n\nActive offers available: ' + offers_context

    user_prompt = f"User request: {user_query}"
    if context_lines:
        user_prompt += "\n\nYou have these products available to recommend:\n- " + "\n- ".join(context_lines)

    messages = []
    
    # Add system prompt
    messages.append({'role': 'system', 'content': system_prompt})
    
    # Add conversation history (last 10 messages to keep context manageable)
    if conversation_history:
        for msg in conversation_history[-10:]:  # Limit to last 10 messages
            if msg.get('role') in ['user', 'assistant']:
                messages.append({
                    'role': msg['role'],
                    'content': msg['content']
                })
    
    # Add current user message
    messages.append({'role': 'user', 'content': user_prompt})

    payload = {
        'model': model,
        'messages': messages,
        'temperature': 0.4,
        'max_tokens': 4096,
        'top_p': 0.95,
    }

    request_obj = urllib.request.Request(
        api_url,
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'Authorization': f'Bearer {api_key}',
            'Content-Type': 'application/json',
        },
        method='POST'
    )

    try:
        with urllib.request.urlopen(request_obj, timeout=20, context=ssl.create_default_context(cafile=certifi.where())) as response:
            response_payload = json.loads(response.read().decode('utf-8'))
    except Exception as e:
        print(f"LLM API Error: {e}")
        return None

    text_chunks = []
    # Standard OpenAI / Gemini OpenAI compatibility structure
    for choice in response_payload.get('choices', []):
        msg = choice.get('message', {})
        content = msg.get('content')
        if isinstance(content, str) and content.strip():
            text_chunks.append(content)
        elif isinstance(content, list):
            for part in content:
                if isinstance(part, str) and part.strip():
                    text_chunks.append(part)
                elif isinstance(part, dict):
                    part_text = part.get('text') or part.get('content')
                    if isinstance(part_text, str) and part_text.strip():
                        text_chunks.append(part_text)

    if not text_chunks:
        output_text = response_payload.get('output_text')
        if isinstance(output_text, str) and output_text.strip():
            text_chunks.append(output_text)

    # Join chunks preserving paragraph structure
    full_text = ''.join(chunk for chunk in text_chunks if chunk).strip()
    
    # Clean up markdown formatting (remove ** bold, ## headers, etc)
    full_text = full_text.replace('**', '').replace('##', '').replace('###', '')
    # Clean up excessive numbering and bullets to make it more readable
    import re
    full_text = re.sub(r'\*\s+', '', full_text)  # Remove bullet points
    full_text = re.sub(r'^\d+\.\s+', '', full_text, flags=re.MULTILINE)  # Remove numbered lists
    
    return full_text if full_text else None


def _is_greeting(text):
    """Check if the text is ONLY a greeting (not a greeting + a question)"""
    greetings = ['përshëndetje', 'përshëndetje!', 'hello', 'hi', 'salam', 'hey', 'përshëndetjet', 'përshëndetjeje', 'çka zbarohet', 'si qenka']
    lowered = text.lower().strip()
    
    # Only treat as pure greeting if text is very short and matches exactly
    if len(lowered) > 30:
        return False
    
    # Check for exact or near-exact match
    for greeting in greetings:
        if lowered == greeting or lowered == greeting + '!' or lowered == greeting + '?' or lowered.startswith(greeting + ' '):
            # If it starts with greeting but has more text, only treat as pure greeting if very short
            if len(lowered) <= 20:
                return True
    
    return False


def _is_location_query(text):
    """Check if the text is asking about location"""
    lowered = text.lower().strip()
    location_patterns = [
        r'\bku jeni\b',
        r'\bku ndodhet\b',
        r'\bku mund\b',
        r'\badresa\b',
        r'\blokacioni?\b',
    ]
    return any(re.search(pattern, lowered) for pattern in location_patterns)


def _is_offer_query(text):
    """Check if the text is asking about offers"""
    lowered = text.lower().strip()
    offer_keywords = [
        'ofert', 'oferta', 'ofertë', 'oferte', 'zbrit', 'promoc', 'promo',
        'special', 'me zbritje', 'a keni oferta', 'keni oferta', 'ofertat'
    ]
    return any(keyword in lowered for keyword in offer_keywords)


def _get_active_offers_context():
    """Get context about active offers for the AI"""
    try:
        active_offers = list(mongo.db.products.find({
            'is_deleted': {'$ne': True},
            'offer_status': {'$ne': 'expired'},
            '$or': [
                {'discount_price': {'$exists': True, '$ne': None, '$gt': 0}},
                {'offer_name': {'$exists': True, '$ne': None}},
                {'offer_type': {'$exists': True, '$ne': None}},
            ]
        }).limit(10))
        
        if not active_offers:
            return "No offers available."
        
        offer_list = []
        for product in active_offers:
            price = product.get('price', 0)
            discount_price = product.get('discount_price', 0)
            offer_name = product.get('offer_name') or product.get('offer_type')
            if discount_price and price:
                discount_percent = int(((price - discount_price) / price) * 100)
                label = f"{offer_name}: " if offer_name else ""
                offer_list.append(f"{label}{product.get('name', 'Produkt')} - {discount_percent}% zbritje: €{discount_price:.2f} (zakonisht €{price:.2f})")
            elif offer_name:
                offer_list.append(f"{offer_name}: {product.get('name', 'Produkt')}")
        
        return ' | '.join(offer_list[:5]) if offer_list else "No active offers currently."
    except:
        return "Unable to fetch offer information."


def _get_offer_banner_target(link_value):
    offer_name = str(link_value or '').strip()
    if not offer_name:
        return None
    return url_for('main.products', discount_only='true', offer_name=offer_name)


_CATEGORY_HINTS = [
    # Skin / Dermokozmetikë
    ('akne', 'Dermokozmetikë', 'Kundër Akneve'),
    ('pimple', 'Dermokozmetikë', 'Kundër Akneve'),
    ('anti aging', 'Dermokozmetikë', 'Anti-aging & Rrudhat'),
    ('anti-aging', 'Dermokozmetikë', 'Anti-aging & Rrudhat'),
    ('rrudhat', 'Dermokozmetikë', 'Anti-aging & Rrudhat'),
    ('hidrat', 'Dermokozmetikë', 'Hidratues'),
    ('moistur', 'Dermokozmetikë', 'Hidratues'),
    ('thatë', 'Dermokozmetikë', 'Hidratues'),
    ('that', 'Dermokozmetikë', 'Hidratues'),
    ('diell', 'Dermokozmetikë', 'Kremra Dielli (SPF)'),
    ('spf', 'Dermokozmetikë', 'Kremra Dielli (SPF)'),
    ('sunscreen', 'Dermokozmetikë', 'Kremra Dielli (SPF)'),
    ('serum', 'Dermokozmetikë', 'Serume & Trajtime'),
    ('njolla', 'Dermokozmetikë', 'Pigmentim & Njolla'),
    ('pigment', 'Dermokozmetikë', 'Pigmentim & Njolla'),
    ('sensitive', 'Dermokozmetikë', 'Lëkurë Sensitive'),
    ('ndjeshmëri', 'Dermokozmetikë', 'Lëkurë Sensitive'),
    ('lëkur', 'Dermokozmetikë', None),
    ('lekur', 'Dermokozmetikë', None),
    ('fytyrë', 'Dermokozmetikë', 'Kujdesi për Fytyrën'),
    ('fytyra', 'Dermokozmetikë', 'Kujdesi për Fytyrën'),
    ('krem', 'Dermokozmetikë', None),
    # Hair (within Dermokozmetikë)
    ('flok', 'Dermokozmetikë', 'Kujdes për flokët'),
    ('shampoo', 'Dermokozmetikë', 'Kujdes për flokët'),
    ('shampo', 'Dermokozmetikë', 'Kujdes për flokët'),
    ('hair', 'Dermokozmetikë', 'Kujdes për flokët'),
    # Supplements & vitamins
    ('vitamin', 'Suplemente & Vitamina', None),
    ('suplement', 'Suplemente & Vitamina', None),
    ('omega', 'Suplemente & Vitamina', 'Omega 3 & produkte natyrale'),
    ('magnez', 'Suplemente & Vitamina', 'Minerale (magnez, hekur, zink)'),
    ('probiotik', 'Suplemente & Vitamina', None),
    ('imunitet', 'Suplemente & Vitamina', 'Imunitet'),
    ('kolesterol', 'Suplemente & Vitamina', None),
    ('hekur', 'Suplemente & Vitamina', 'Minerale (magnez, hekur, zink)'),
    ('energji', 'Suplemente & Vitamina', 'Energji & lodhje'),
    ('kolagjen', 'Suplemente & Vitamina', None),
    # Baby & family
    ('baby', 'Nënë & Fëmijë', None),
    ('fëmij', 'Nënë & Fëmijë', 'Vitamina për fëmijë'),
    ('femij', 'Nënë & Fëmijë', 'Vitamina për fëmijë'),
    ('foshnjë', 'Nënë & Fëmijë', None),
    ('foshnja', 'Nënë & Fëmijë', None),
    ('shtatzëni', 'Nënë & Fëmijë', 'Për gra shtatzëna'),
    ('shtatzani', 'Nënë & Fëmijë', 'Për gra shtatzëna'),
    ('mami', 'Nënë & Fëmijë', None),
    # Oral (within Kujdes Personal & Higjienë)
    ('dhëmbë', 'Kujdes Personal & Higjienë', 'Kujdes Oral'),
    ('dheмbe', 'Kujdes Personal & Higjienë', 'Kujdes Oral'),
    ('pasta dhëmbësh', 'Kujdes Personal & Higjienë', 'Kujdes Oral'),
    ('gojë', 'Kujdes Personal & Higjienë', 'Kujdes Oral'),
]

_CHATBOT_SESSION_MAX = 40
_CHATBOT_MIN_INTERVAL = 1.5


def _check_chatbot_rate_limit():
    import time
    now = time.time()
    count = session.get('chatbot_count', 0)
    if count >= _CHATBOT_SESSION_MAX:
        return False, 'Keni arritur limitin e mesazheve për këtë sesion. Ju lutemi rifrisoni faqen për të filluar bisedë të re.'
    last_time = session.get('chatbot_last_time', 0.0)
    if now - last_time < _CHATBOT_MIN_INTERVAL:
        return False, 'Ju lutemi prisni pak para se të dërgoni mesazhin tjetër.'
    session['chatbot_count'] = count + 1
    session['chatbot_last_time'] = now
    session.modified = True
    return True, None


def _build_chatbot_reply(user_query, conversation_id=None):
    normalized = _normalize_chat_query(user_query)

    conversation_history = None
    if conversation_id:
        user_id = str(current_user.id) if current_user.is_authenticated else None
        conversation_history = Conversation.get_conversation_messages(conversation_id, user_id)

    if not normalized:
        return {
            'reply': 'Përshëndetje! Jam asistenti i Barnatore Meld Pharm. Si mund t\'ju ndihmoj?',
            'products': [],
            'quick_replies': ['Për akne', 'Hidratues', 'Vitaminë C', 'Oferta'],
            'needs_clarification': False,
        }

    prefer_offers = _is_offer_query(normalized)
    lowered = normalized.lower()

    # Determine category from message for better product search
    selected_category = None
    selected_subcategory = None
    for hint, category_name, subcategory_name in _CATEGORY_HINTS:
        if hint in lowered:
            selected_category = category_name
            selected_subcategory = subcategory_name
            break

    # Always do a broad product search to give Gemini context
    products = []
    if prefer_offers:
        try:
            products = Product.get_paginated(page=1, per_page=6, discount_only=True, sort='relevance')[0]
        except Exception:
            products = []
    elif selected_subcategory:
        products = Product.get_paginated(
            page=1, per_page=6, category=selected_category,
            subcategory=selected_subcategory, search_query=normalized, sort='relevance'
        )[0]
    elif selected_category:
        products = Product.get_paginated(
            page=1, per_page=6, category=selected_category,
            search_query=normalized, sort='relevance'
        )[0]
    else:
        products = _find_chatbot_products(normalized, limit=6)

    products = _rank_chatbot_products(products, normalized, prefer_offers=prefer_offers, limit=5)
    product_cards = [_product_summary(p) for p in products]
    offers_context = _get_active_offers_context() if prefer_offers else None

    # Always call Gemini — it handles greetings, location, recommendations, general questions
    ai_reply = _call_openai_chat(
        normalized, product_cards, conversation_history,
        selected_category, selected_subcategory,
        include_offers=prefer_offers, offers_context=offers_context
    )

    if not ai_reply:
        if product_cards:
            reply = 'Këtu janë disa rekomandime nga koleksioni ynë:'
        else:
            reply = 'Nuk gjeta produkte të përshtatshme. Provoni të kërkoni me terma tjerë ose shikoni kategorinë e duhur.'
    else:
        reply = ai_reply

    if prefer_offers:
        quick_replies = ['Më shumë oferta', 'Për akne', 'Për hidratim', 'Suplementë']
    elif selected_category == 'Dermokozmetikë':
        quick_replies = ['Alternativa', 'Për lëkurë të thatë', 'Mbrojtje nga dielli', 'Anti-aging']
    elif selected_category == 'Suplementë & Vitamina':
        quick_replies = ['Vitamina D', 'Magnez', 'Omega-3', 'Probiotik']
    elif selected_category == 'Flokët':
        quick_replies = ['Shampo', 'Maskë flokësh', 'Kundër rënies', 'Leshteriku']
    elif selected_category == 'Baby & Mami':
        quick_replies = ['Krem fëmijësh', 'Shampo fëmijësh', 'Vitamina fëmijësh', 'Për shtatzëni']
    else:
        quick_replies = ['Për akne', 'Hidratues', 'Vitaminë C', 'Oferta']

    result = {
        'reply': reply,
        'products': [
            {
                'id': card['id'],
                'name': card['name'],
                'brand': card['brand'],
                'category': card['category'],
                'subcategory': card['subcategory'],
                'size': card['size'],
                'price': card['price'],
                'discount_price': card['discount_price'],
                'image_url': card['image_url'],
            }
            for card in product_cards
        ],
        'quick_replies': quick_replies,
        'needs_clarification': False,
    }
    if product_cards or selected_category or selected_subcategory:
        result['see_more_url'] = _build_products_url(normalized, selected_category, selected_subcategory)
    return result

@main.route('/')
def index():
    from models.analytics import log_unique_visit
    log_unique_visit()
    payload = _get_home_payload()

    return render_template('index.html',
                            featured_products=payload['featured_products'],
                            best_sellers=payload['best_sellers'],
                            categories=CATEGORIES,
                            offer_banners=payload['offer_banners'],
                            category_images=payload.get('category_images', {}),
                            suplemente_products=payload.get('suplemente_products', []),
                            kujdes_products=payload.get('kujdes_products', []),
                            show_oct_promo=payload.get('show_oct_promo', False))

@main.route('/guest_login')
def guest_login():
    session['guest_mode'] = True
    return redirect(url_for('main.index'))

@main.route('/exit_guest')
def exit_guest():
    session.pop('guest_mode', None)
    return redirect(url_for('main.index'))

@main.route('/products')
def products():
    from models.analytics import log_event
    page = request.args.get('page', 1, type=int)
    category = request.args.get('category', 'all')
    subcategory = request.args.get('subcategory', 'all')
    # Accept stable IDs and historical labels, but keep querying the unchanged
    # catalogue with its legacy Albanian display values.
    if category != 'all':
        canonical_category = resolve_category(category)
        if canonical_category:
            category = canonical_category['label']
    if category != 'all' and subcategory != 'all':
        canonical_subcategory = resolve_subcategory(category, subcategory)
        if canonical_subcategory:
            subcategory = canonical_subcategory['label']
    search_query = request.args.get('search') or request.args.get('q', '')
    offer_name = request.args.get('offer_name', '').strip()
    
    # Custom products comma separated support
    comma_searches = [s.strip() for s in search_query.split(',')] if ',' in search_query else None
    import random as _random
    sort = request.args.get('sort', 'featured')
    seed = request.args.get('seed', type=float)
    if seed is None and sort == 'featured':
        seed = _random.random()
    brand = request.args.get('brand', 'all')
    min_price = request.args.get('min_price', type=float)
    max_price = request.args.get('max_price', type=float)
    discount_only = request.args.get('discount_only') == 'true'
    no_discount = request.args.get('no_discount') == 'true'
    best_sellers = request.args.get('best_sellers') == 'true'
    requested_per_page = request.args.get('per_page', 24, type=int)
    per_page = min(max(requested_per_page, 4), 32)

    pharmacist_choice = request.args.get('pharmacist_choice') == 'true'
    product_labels = [
        label.strip() for label in request.args.get('labels', '').split(',')
        if label.strip()
    ]

    # During BF every product has an auto-discount, so the DB-level discount_only
    # filter (which checks discount_price in the database) would wrongly exclude them.
    # Disable it for the DB query; _apply_active_promo handles the rest.
    _bf_promo_active = get_bf_promo_status()['active']
    _db_discount_only = discount_only and not _bf_promo_active

    products, total_pages, total_count = Product.get_paginated(
        page, per_page, category, search_query, subcategory,
        sort=sort, brand=brand, min_price=min_price, max_price=max_price,
        discount_only=_db_discount_only, best_seller_only=best_sellers,
        no_discount=no_discount, pharmacist_choice=pharmacist_choice,
        offer_name=offer_name or None, product_labels=product_labels,
        seed=seed
    )
    
    # Get all unique brands for the filter sidebar
    filter_query: dict[str, object] = {"is_deleted": {"$ne": True}}
    if category != 'all':
        filter_query["category"] = category
    if subcategory != 'all':
        escaped_sub = re.escape(subcategory.strip())
        filter_query["subcategory"] = {"$regex": f"^\\s*{escaped_sub}\\s*$", "$options": "i"}
    raw_brands = mongo.db.products.distinct("brand", filter_query)
    brand_map = {}
    for rb in raw_brands:
        if rb:
            normalized = rb.strip().lower()
            # If we see multiple versions, prefer the one with most capital letters or just the first one
            if normalized not in brand_map:
                brand_map[normalized] = rb.strip()
    available_brands = sorted(brand_map.values(), key=lambda x: x.lower())
    
    # Apply active promo before serializing (AJAX or HTML)
    products = _apply_active_promo(list(products))

    # Build base label/flag query (shared across all facet count computations)
    def _facet_base_q() -> dict:
        from datetime import datetime as _dt
        q: dict[str, object] = {"is_deleted": {"$ne": True}}
        _lc: list[dict] = []
        if _db_discount_only:
            _lc.append({"$and": [
                {"discount_price": {"$ne": None, "$gt": 0}},
                {"$or": [
                    {"discount_from": {"$exists": False}},
                    {"discount_from": None},
                    {"discount_from": {"$lte": _dt.now()}},
                ]}
            ]})
        if best_sellers:
            _lc.append({"is_best_seller": True})
        if pharmacist_choice:
            _lc.append({"is_pharmacist_choice": True})
        if product_labels:
            clean = list(dict.fromkeys(l for l in product_labels if l))
            conds: list[dict] = [{"labels": {"$in": clean}}]
            if "best_seller" in clean:
                conds.append({"is_best_seller": True})
            if "pharmacist_choice" in clean:
                conds.append({"is_pharmacist_choice": True})
            if "featured" in clean:
                conds.append({"featured": True})
            _lc.append({"$or": conds})
        if len(_lc) == 1:
            q.setdefault("$and", []).append(_lc[0])
        elif len(_lc) > 1:
            q.setdefault("$and", []).append({"$or": _lc})
        if offer_name and offer_name != 'all':
            escaped_offer = re.escape(offer_name.strip())
            q["offer_name"] = {"$regex": f"^\\s*{escaped_offer}\\s*$", "$options": "i"}
        return q

    import copy as _copy

    # Brand counts: all active filters except brand (so all brands are shown with correct counts)
    _bq = _copy.deepcopy(_facet_base_q())
    if category != 'all':
        _bq["category"] = category
    if subcategory != 'all':
        escaped_sub2 = re.escape(subcategory.strip())
        _bq["subcategory"] = {"$regex": f"^\\s*{escaped_sub2}\\s*$", "$options": "i"}
    _raw_brand_counts = {
        r["_id"]: r["count"]
        for r in mongo.db.products.aggregate([
            {"$match": _bq},
            {"$group": {"_id": "$brand", "count": {"$sum": 1}}}
        ])
        if r["_id"]
    }
    # Normalize keys to match available_brands capitalization (case-insensitive merge)
    _brand_map_lower = {b.lower(): b for b in available_brands}
    ajax_brand_counts: dict[str, int] = {}
    for _bname, _cnt in _raw_brand_counts.items():
        _canonical = _brand_map_lower.get(_bname.lower(), _bname)
        ajax_brand_counts[_canonical] = ajax_brand_counts.get(_canonical, 0) + _cnt

    # Category counts: only label/flag filters (NOT category/subcategory)
    _cq = _facet_base_q()
    ajax_cat_counts = {
        r["_id"]: r["count"]
        for r in mongo.db.products.aggregate([
            {"$match": _cq},
            {"$group": {"_id": "$category", "count": {"$sum": 1}}}
        ])
        if r["_id"]
    }

    # Subcategory counts: label/flag filters + current category (NOT subcategory)
    _sq = _copy.deepcopy(_facet_base_q())
    if category != 'all':
        _sq["category"] = category
    ajax_subcat_counts = {
        r["_id"]: r["count"]
        for r in mongo.db.products.aggregate([
            {"$match": _sq},
            {"$group": {"_id": "$subcategory", "count": {"$sum": 1}}}
        ])
        if r["_id"]
    }

    # If it's an AJAX request (from our new filter system)
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.args.get('ajax') == '1':
        results = []
        for p in products:
            results.append({
                'id': str(p['_id']),
                'name': p['name'],
                'brand': p.get('brand', ''),
                'price': p['price'],
                'discount_price': p.get('discount_price'),
                'offer_type': p.get('offer_type'),
                'multi_buy_type': p.get('multi_buy_type'),
                'offer_badge_text': p.get('offer_badge_text'),
                'offer_detail_text': p.get('offer_detail_text'),
                'image_url': p.get('image_url'),
                'images': p.get('images', []),
                'category': p.get('category'),
                'subcategory': p.get('subcategory'),
                'in_stock': p.get('in_stock', True),
                'size': p.get('size', ''),
                'is_best_seller': p.get('is_best_seller', False),
                'is_pharmacist_choice': p.get('is_pharmacist_choice', False),
                'featured': p.get('featured', False),
                'labels': p.get('labels', []),
                'is_favorite': (current_user.is_authenticated and p.get('favorites') and current_user.id in p.get('favorites')) or
                               (not current_user.is_authenticated and str(p['_id']) in session.get('liked_products', [])),
                'auto_oct_discount': p.get('auto_oct_discount', False),
                'auto_bf_discount': p.get('auto_bf_discount', False),
                'bf_badge_pct': p.get('bf_badge_pct'),
                'display_price': p.get('display_price', p.get('price')),
                'display_original_price': p.get('display_original_price'),
                'discount_until': p.get('discount_until'),
            })
        
        return jsonify({
            'products': results,
            'page': page,
            'total_pages': total_pages,
            'total_count': total_count,
            'current_category': category,
            'current_subcategory': subcategory,
            'current_brand': brand,
            'sort': sort,
            'seed': seed,
            'best_sellers': best_sellers,
            'pharmacist_choice': pharmacist_choice,
            'product_labels': product_labels,
            'available_brands': available_brands,
            'brand_counts': ajax_brand_counts,
            'cat_counts': ajax_cat_counts,
            'subcat_counts': ajax_subcat_counts,
        })

    # Compute slider ceiling from highest product price in the DB
    price_agg = mongo.db.products.aggregate([
        {"$match": {"is_deleted": {"$ne": True}}},
        {"$group": {"_id": None, "max_p": {"$max": "$price"}}}
    ])
    price_agg_result = list(price_agg)
    raw_max = price_agg_result[0]["max_p"] if price_agg_result else 5000
    price_slider_max = int(math.ceil(float(raw_max or 5000)))

    # Category counts for the filter nav panel
    cat_count_agg = list(mongo.db.products.aggregate([
        {"$match": {"is_deleted": {"$ne": True}}},
        {"$group": {"_id": "$category", "count": {"$sum": 1}}}
    ]))
    cat_counts = {r["_id"]: r["count"] for r in cat_count_agg if r["_id"]}
    total_products_all = sum(cat_counts.values())

    # Subcategory counts (all subcategories, for the subcat sub-screen)
    subcat_count_agg = list(mongo.db.products.aggregate([
        {"$match": {"is_deleted": {"$ne": True}}},
        {"$group": {"_id": "$subcategory", "count": {"$sum": 1}}}
    ]))
    subcat_counts = {r["_id"]: r["count"] for r in subcat_count_agg if r["_id"]}

    # Brand counts (filtered by current category) — for popular brands section
    brand_count_query: dict[str, object] = {"is_deleted": {"$ne": True}}
    if category != 'all':
        brand_count_query["category"] = category
    brand_count_agg = list(mongo.db.products.aggregate([
        {"$match": brand_count_query},
        {"$group": {"_id": "$brand", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}}
    ]))
    _raw_bc = {r["_id"]: r["count"] for r in brand_count_agg if r["_id"]}
    brand_counts: dict[str, int] = {}
    for _bn, _bc in _raw_bc.items():
        _can = _brand_map_lower.get(_bn.lower(), _bn)
        brand_counts[_can] = brand_counts.get(_can, 0) + _bc

    return render_template('products.html',
                         products=products,
                         page=page,
                         total_pages=total_pages,
                         total_count=total_count,
                         current_category=category,
                         current_subcategory=subcategory,
                         current_brand=brand,
                         search_query=search_query,
                         categories=CATEGORIES,
                         brands=available_brands,
                         discount_only=discount_only,
                         best_sellers=best_sellers,
                         pharmacist_choice=pharmacist_choice,
                         product_labels=product_labels,
                         offer_name=offer_name,
                         price_slider_max=price_slider_max,
                         cat_counts=cat_counts,
                         total_products_all=total_products_all,
                         subcat_counts=subcat_counts,
                         brand_counts=brand_counts,
                         seed=seed)

    # Debug print
    print(f"Products found: {len(products)} on page {page} in category {category} subcategory {subcategory} search: {search_query}")
    return render_template('products.html', 
                         products=products, 
                         page=page, 
                         total_pages=total_pages,
                         current_category=category,
                         current_subcategory=subcategory,
                         search_query=search_query,
                         categories=CATEGORIES)

@main.route('/product/<product_id>')
def product_detail(product_id):
    product = Product.get_by_id(product_id)
    if not product:
        return render_template('index.html') # Should be 404

    # If the product-level offer is no longer active, clear stale discount_price
    # from every variant too — otherwise the JS renders outdated crossed-out prices.
    if not Product._offer_is_active(product):
        for v in (product.get('variants') or []):
            v['discount_price'] = None

    # Increment view count and log behaviour event
    try:
        from bson import ObjectId
        from models.db import mongo
        mongo.db.products.update_one({"_id": ObjectId(product_id)}, {"$inc": {"views": 1}})
    except Exception as e:
        print(f"Error incrementing views: {e}")
    from models.analytics import log_event
    log_event('vp', product_id=product_id,
              user_id=current_user.id if current_user.is_authenticated else None)

    # CAPI: ViewContent
    try:
        from routes.capi import send_view_content
        from routes.promo import effective_price_with_promo
        _bp = float(product.get('price') or 0)
        _bd = float(product['discount_price']) if product.get('discount_price') else None
        _, _sp = effective_price_with_promo(product, _bp, _bd)
        send_view_content(request, product_id, float(_sp if _sp is not None else _bp))
    except Exception:
        pass

    favorite_usernames = []
    if product.get('favorites'):
        for uid in product.get('favorites'):
            u = User.get_by_id(uid)
            if u:
                favorite_usernames.append(u.username)

    related_products = Product.get_related(product, product.get('_id'), limit=12)

    # Apply active promo if product has no existing discount
    applied = _apply_active_promo([product])
    product = applied[0] if applied else product
    related_products = _apply_active_promo(list(related_products))

    # Phase 4A storefront allow-list: only verified, customer-safe fields.
    public_attribute_config = public_characteristic_config()

    def public_value(key, value):
        if value in (None, '', [], {}, 'unknown', 'not_applicable', 'Pa verifikuar'):
            return None
        if isinstance(value, bool):
            return 'Po' if value else 'Jo'
        if value == 'yes':
            return 'Po'
        if value == 'no':
            return 'Pa parfum' if key == 'parfume' else 'Jo'
        if isinstance(value, list):
            return ', '.join(str(item) for item in value if item)
        if isinstance(value, dict):
            if set(value).issubset({'amount', 'unit'}) and value.get('amount') is not None:
                amount = value.get('amount')
                unit = str(value.get('unit') or '').strip()
                return f"{amount} {unit}".strip()
            # Structured administrative objects are never rendered raw.
            return None
        if key in ('spf', 'spf_value'):
            return f"SPF {value}"
        return str(value).strip() or None

    characteristics = []
    if product.get('product_type'):
        characteristics.append({'key': 'product_type', 'label': 'Lloji i produktit',
                                'value': product['product_type'], 'order': 0})
    for key, value in (product.get('attributes') or {}).items():
        if key not in public_attribute_config:
            continue
        label, order = public_attribute_config[key]
        formatted = public_value(key, value)
        if formatted:
            characteristics.append({'key': key, 'label': label, 'value': formatted, 'order': order})
    if product.get('size'):
        characteristics.append({'key': 'size', 'label': 'Madhësia / sasia',
                                'value': product['size'], 'order': 90})
    characteristics.sort(key=lambda row: row['order'])

    by_key = {row['key']: row for row in characteristics}
    characteristic_badges = []
    for key in BADGE_PRIORITIES.get(product.get('attribute_group'), ['skin_type', 'spf_value', 'spf', 'hair_type', 'supplement_form', 'form']):
        row = by_key.get(key)
        if row and row['value'] not in characteristic_badges:
            characteristic_badges.append(row['value'])
        if len(characteristic_badges) == 3:
            break
    variant_content_fields = {
        field: any((variant.get(field) or '').strip() for variant in (product.get('variants') or [])
                   if isinstance(variant.get(field), str))
        for field in ('description', 'how_to_use', 'key_ingredients', 'full_ingredients')
    }

    return render_template('product_detail.html',
                            product=product,
                            related_products=related_products,
                            favorite_usernames=favorite_usernames,
                            public_characteristics=characteristics,
                            characteristic_badges=characteristic_badges,
                            variant_content_fields=variant_content_fields)

@main.route('/about')
def about():
    return render_template('about.html')

@main.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        profile_data = {
            'first_name': request.form.get('first_name'),
            'last_name': request.form.get('last_name'),
            'phone': request.form.get('phone')
        }
        User.update_profile(current_user.id, profile_data)
        flash('Të dhënat personale u përditësuan!', 'success')
        return redirect(url_for('main.profile'))
    return render_template('profile.html')

@main.route('/profile/address', methods=['GET', 'POST'])
@login_required
def address():
    if request.method == 'POST':
        address_data = {
            'address': request.form.get('address'),
            'city': request.form.get('city'),
            'country': request.form.get('country'),
            'specifikat': request.form.get('specifikat') # Optional field
        }
        User.update_profile(current_user.id, address_data)
        flash('Adresa u përditësua me sukses!', 'success')
        return redirect(url_for('main.address'))
    return render_template('address.html')

@main.route('/wishlist')
def wishlist():
    return redirect(url_for('main.profile_wishlist'))

@main.route('/profile/wishlist')
def profile_wishlist():
    if not current_user.is_authenticated:
        liked_ids = session.get('liked_products', [])
        favorites = Product.get_by_ids(liked_ids) if liked_ids else []
        return render_template('wishlist_tab.html', favorites=favorites)
    favorites = Product.get_favorites_by_user(current_user.id)
    return render_template('wishlist_tab.html', favorites=favorites)

@main.route('/orders')
def orders():
    if not current_user.is_authenticated:
        flash('Ju lutem kyçuni për të parë historinë e porosive.', 'info')
        return redirect(url_for('auth.login'))
        
    from datetime import datetime as _dt
    user_orders = Order.get_by_user(current_user.id)
    return render_template('orders.html', orders=user_orders, now=_dt.utcnow())


@main.route('/order/<order_id>/invoice')
@login_required
def order_invoice(order_id):
    """Printable customer invoice, accessible only by the order owner."""
    order = Order.get_by_id(order_id)
    if not order or str(order.get('user_id', '')) != str(current_user.id):
        abort(404)
    return render_template('order_invoice.html', order=order)


@main.route('/order/<order_id>/cancel', methods=['POST'])
@login_required
def cancel_order(order_id):
    from bson import ObjectId
    from datetime import datetime as _dt, timedelta
    try:
        order = mongo.db.orders.find_one({'_id': ObjectId(order_id)})
    except Exception:
        flash('Porosia nuk u gjet.', 'danger')
        return redirect(url_for('main.orders'))

    if not order:
        flash('Porosia nuk u gjet.', 'danger')
        return redirect(url_for('main.orders'))

    # Only the owner can cancel
    if str(order.get('user_id', '')) != str(current_user.id):
        flash('Nuk keni leje për të anuluar këtë porosi.', 'danger')
        return redirect(url_for('main.orders'))

    # Only cancellable if within 24h and still Pending or Konfirmuar
    cancellable_statuses = ['Pending', 'Në Pritje', 'Konfirmuar']
    if order.get('status') not in cancellable_statuses:
        flash('Kjo porosi nuk mund të anulohet (statusi nuk lejon anulim).', 'warning')
        return redirect(url_for('main.orders'))

    created = order.get('created_at')
    if created and (_dt.utcnow() - created) > timedelta(hours=24):
        flash('Koha e anulimit (24 orë) ka kaluar. Kontaktoni barnatoren direkt.', 'warning')
        return redirect(url_for('main.orders'))

    mongo.db.orders.update_one(
        {'_id': ObjectId(order_id)},
        {'$set': {'status': 'Anuluar', 'cancel_reason': 'Anuluar nga klienti', 'updated_at': _dt.utcnow()}}
    )
    flash('Porosia u anulua me sukses.', 'success')
    return redirect(url_for('main.orders'))


@main.route('/product/favorite/<product_id>', methods=['POST'])
def toggle_favorite(product_id):
    if current_user.is_authenticated:
        action = Product.toggle_favorite(product_id, current_user.id)
    else:
        # Guest User Logic
        liked_products = session.get('liked_products', [])
        
        if product_id in liked_products:
            liked_products.remove(product_id)
            action = 'removed'
        else:
            liked_products.append(product_id)
            action = 'added'
        
        session['liked_products'] = liked_products
        session.modified = True
    
    if action:
        # Get new count
        if current_user.is_authenticated:
            # Count products where user_id is in favorites list
            new_count = mongo.db.products.count_documents({"favorites": str(current_user.id)})
        else:
            new_count = len(session.get('liked_products', []))
            
        return jsonify({'success': True, 'action': action, 'count': new_count})
    return jsonify({'success': False}), 400

@main.route('/api/search')
def search_api():
    query = request.args.get('q', '').strip()
    limit = min(max(request.args.get('limit', 20, type=int), 1), 30)
    structured_response = request.args.get('include_count') == '1'
    active_filter = request.args.get('filter', '').strip()
    base_filter = {'is_deleted': {'$ne': True}}
    if active_filter == 'discount':
        base_filter['discount_price'] = {'$gt': 0}
    elif active_filter == 'best_seller':
        base_filter['is_best_seller'] = True

    # An empty query powers the search discovery state. Prefer useful products,
    # then select across brands/categories so the first view is not repetitive.
    if not query:
        projection = {
            'name': 1, 'price': 1, 'discount_price': 1, 'image_url': 1,
            'category': 1, 'subcategory': 1, 'brand': 1, 'size': 1,
            'is_best_seller': 1, 'is_pharmacist_choice': 1, 'featured': 1,
            'favorites': 1, 'created_at': 1,
        }
        discovery_filter = {**base_filter, 'in_stock': {'$ne': False}}
        total_count = mongo.db.products.count_documents(discovery_filter)
        candidates = list(mongo.db.products.find(
            discovery_filter, projection
        ).sort([('created_at', -1), ('_id', -1)]).limit(80))

        def discovery_score(product):
            favorites = product.get('favorites') or []
            return (
                5 if Product._offer_is_active(product) else 0,
                4 if product.get('is_best_seller') else 0,
                3 if product.get('is_pharmacist_choice') else 0,
                2 if product.get('featured') else 0,
                min(len(favorites), 10),
            )

        candidates.sort(key=discovery_score, reverse=True)
        products, seen_brands, seen_categories = [], set(), set()
        remaining = list(candidates)
        while remaining and len(products) < limit:
            choice_index = next((
                i for i, product in enumerate(remaining)
                if (product.get('brand') or '').strip().lower() not in seen_brands
                or (product.get('category') or '').strip().lower() not in seen_categories
            ), 0)
            product = remaining.pop(choice_index)
            products.append(product)
            if product.get('brand'):
                seen_brands.add(product['brand'].strip().lower())
            if product.get('category'):
                seen_categories.add(product['category'].strip().lower())
    elif len(query) < 2:
        response = search_result_contract([], 0, limit) if structured_response else []
        return jsonify(response)
    else:
        import re as _re2

        # ── Normalise query ──────────────────────────────────────────────────
        # Albanian users often omit diacritics (ë→e, ç→c). Build patterns
        # that accept both forms so "Suplemente" is found when typing "suplemente"
        # and vice-versa.
        def _diacritic_pattern(term):
            out = []
            for c in term.lower():
                if c == 'e':   out.append('[eë]')
                elif c == 'c': out.append('[cç]')
                elif c == 'a': out.append('[aä]')
                else:          out.append(_re2.escape(c))
            return ''.join(out)

        tokens = [t for t in _re2.split(r'\s+', query.strip()) if len(t) >= 2]
        if not tokens:
            response = search_result_contract([], 0, limit) if structured_response else []
            return jsonify(response)

        # ── Broad fetch: any token hits any searchable field ─────────────────
        # We fetch a wide pool and rank in Python — this is more flexible than
        # requiring every token to be present (AND), which misses partial matches.
        or_clauses = []
        for t in tokens:
            pat = _diacritic_pattern(t)
            or_clauses.append({"name":         {"$regex": pat, "$options": "i"}})
            or_clauses.append({"brand":        {"$regex": pat, "$options": "i"}})
            or_clauses.append({"category":     {"$regex": pat, "$options": "i"}})
            or_clauses.append({"subcategory":  {"$regex": pat, "$options": "i"}})
            or_clauses.append({"description":  {"$regex": pat, "$options": "i"}})
            or_clauses.append({"sku":                      {"$regex": pat, "$options": "i"}})
            or_clauses.append({"variants.sku":             {"$regex": pat, "$options": "i"}})
            or_clauses.append({"option_groups.values.sku": {"$regex": pat, "$options": "i"}})

        search_filter = {**base_filter, "$or": or_clauses}
        total_count = mongo.db.products.count_documents(search_filter)
        raw = list(mongo.db.products.find(
            search_filter,
            {"name": 1, "brand": 1, "category": 1, "subcategory": 1,
             "description": 1, "price": 1, "discount_price": 1,
             "image_url": 1, "size": 1, "is_best_seller": 1,
             "is_pharmacist_choice": 1, "offer_status": 1,
             "discount_from": 1, "in_stock": 1, "favorites": 1}
        ).limit(limit * 6))

        # ── Score in Python ──────────────────────────────────────────────────
        # Field weights: name > brand > category/subcategory > description
        # Bonus: all tokens matched (+20), exact full-name match (+30),
        #        best-seller/pharmacist-choice (+3/+2), in-stock (+5)
        def _score(p):
            sc = 0
            full_q = query.lower()
            fields = {
                'name':        (p.get('name')        or '', 10),
                'brand':       (p.get('brand')       or '',  6),
                'category':    (p.get('category')    or '',  3),
                'subcategory': (p.get('subcategory') or '',  3),
                'description': (p.get('description') or '',  1),
            }
            matched_tokens = 0
            for tok in tokens:
                pat = _re2.compile(_diacritic_pattern(tok), _re2.I)
                tok_hit = False
                for field_val, weight in fields.values():
                    if pat.search(field_val):
                        sc += weight
                        tok_hit = True
                if tok_hit:
                    matched_tokens += 1
            # Bonus: every token matched (high-precision result)
            if matched_tokens == len(tokens):
                sc += 20
            # Bonus: exact full query appears in name
            name_lower = (p.get('name') or '').lower()
            if full_q in name_lower:
                sc += 30
            # Bonus: name starts with query (prefix match)
            elif name_lower.startswith(full_q):
                sc += 15
            if p.get('is_best_seller'):       sc += 3
            if p.get('is_pharmacist_choice'): sc += 2
            if p.get('in_stock') is not False: sc += 5
            return sc

        scored = sorted(raw, key=_score, reverse=True)
        products = scored[:limit]

        # ── Fuzzy fallback ───────────────────────────────────────────────────
        # If exact/regex search returned too few results, do a similarity pass
        # over all product names using difflib. This catches typos like
        # "blemishi" → "blemish", "calcuim" → "calcium", etc.
        if len(products) < 4 and len(query) >= 4:
            from difflib import SequenceMatcher

            def _tok_sim(query_tok, text):
                """Best similarity of query_tok against any word in text."""
                if not text:
                    return 0.0
                words = _re2.split(r'\s+', text.lower())
                candidates = [w for w in words + [text.lower()] if w]
                if not candidates:
                    return 0.0
                return max(
                    SequenceMatcher(None, query_tok.lower(), w).ratio()
                    for w in candidates
                )

            def _fuzzy_score(p):
                name  = (p.get('name')  or '').lower()
                brand = (p.get('brand') or '').lower()
                total = 0.0
                for tok in tokens:
                    best = max(_tok_sim(tok, name), _tok_sim(tok, brand) * 0.6)
                    total += best
                return total / len(tokens)

            already_ids = {str(p['_id']) for p in products}
            # Light projection — fetch names/brands only for fast comparison
            all_light = list(mongo.db.products.find(
                base_filter,
                {'name': 1, 'brand': 1}
            ))
            fuzzy_hits = [
                p for p in all_light
                if str(p['_id']) not in already_ids
                and _fuzzy_score(p) >= 0.75
            ]
            if fuzzy_hits:
                total_count += len(fuzzy_hits)
                fuzzy_hits.sort(key=_fuzzy_score, reverse=True)
                fuzzy_ids = [p['_id'] for p in fuzzy_hits[:limit - len(products)]]
                fuzzy_full = list(mongo.db.products.find(
                    {'_id': {'$in': fuzzy_ids}, 'is_deleted': {'$ne': True}},
                    {"name": 1, "brand": 1, "category": 1, "subcategory": 1,
                     "description": 1, "price": 1, "discount_price": 1,
                     "image_url": 1, "size": 1, "is_best_seller": 1,
                     "is_pharmacist_choice": 1, "offer_status": 1,
                     "discount_from": 1, "in_stock": 1, "favorites": 1}
                ))
                products = products + fuzzy_full
    
    products = _apply_active_promo(products)

    results = []
    for p in products:
        results.append({
            'id': str(p['_id']),
            'name': p['name'],
            'price': p['price'],
            'discount_price': p.get('discount_price') if (p.get('auto_oct_discount') or Product._offer_is_active(p)) else None,
            'image_url': p.get('image_url'),
            'category': p.get('category'),
            'subcategory': p.get('subcategory'),
            'brand': p.get('brand', ''),
            'size': p.get('size', ''),
            'is_best_seller': p.get('is_best_seller', False),
            'is_pharmacist_choice': p.get('is_pharmacist_choice', False),
            'auto_oct_discount': p.get('auto_oct_discount', False),
        })

    if structured_response:
        return jsonify(search_result_contract(results, total_count, limit))
    return jsonify(results)


def _generate_chat_title(user_query):
    """Generate a meaningful title from the user's first message"""
    query = user_query.strip()
    if not query:
        return 'Biseda e re'
    
    # Remove common filler words and focus on the main topic
    filler_words = ['të lutem', 'më thuaj', 'a mund', 'cila', 'cilat', 'ku', 'kërkoj', 'kërkojë']
    words = query.lower().split()
    
    # Find the first substantive word (not a filler)
    for word in words:
        if not any(filler in word for filler in filler_words):
            # Capitalize and use as title
            title_word = query.split(word)[0] + word + (' ' + ' '.join(query.split(word)[1].split()[:2]) if len(query.split(word)) > 1 else '')
            title = title_word.strip().capitalize()
            if len(title) > 50:
                title = title[:47] + '...'
            return title if title else 'Biseda e re'
    
    # Fallback: use first 40 characters
    title = query[:40] + '...' if len(query) > 40 else query
    return title.capitalize()


@main.route('/api/chatbot', methods=['POST'])
def chatbot_api():
    allowed, rate_limit_msg = _check_chatbot_rate_limit()
    if not allowed:
        return jsonify({
            'success': False,
            'message': rate_limit_msg,
            'products': [],
            'quick_replies': [],
            'needs_clarification': False,
            'conversation_id': None,
        }), 429

    payload = request.get_json(silent=True) or {}
    user_query = payload.get('message', '').strip()
    conversation_id = payload.get('conversation_id')
    user_id = str(current_user.id) if current_user.is_authenticated else _get_guest_id()

    if not user_query:
        return jsonify({
            'success': False,
            'message': 'Mesazhi është bosh.',
            'products': [],
            'quick_replies': [],
            'needs_clarification': False,
            'conversation_id': conversation_id,
        }), 400

    # Create new conversation if no conversation_id provided
    if not conversation_id:
        # Auto-generate title from first message with better logic
        title = _generate_chat_title(user_query)
        conversation = Conversation.create_conversation(user_id, title)
        conversation_id = conversation['_id']
    
    # Add user message to conversation
    Conversation.add_message(conversation_id, user_query, 'user', user_id)
    
    # Get AI response
    result = _build_chatbot_reply(user_query, conversation_id)
    
    # Add AI response to conversation
    if result and result.get('reply'):
        Conversation.add_message(conversation_id, result['reply'], 'assistant', user_id)
    
    return jsonify({
        'success': True,
        'message': result['reply'],
        'products': result['products'],
        'quick_replies': result['quick_replies'],
        'needs_clarification': result['needs_clarification'],
        'conversation_id': conversation_id
    })


@main.route('/api/chatbot/status')
def chatbot_status():
    # Return whether an AI API key is present on the server (no keys are returned)
    api_key_present = bool((os.getenv('OPENAI_API_KEY') or os.getenv('GEMINI_API_KEY') or '').strip())
    return jsonify({'ai_configured': api_key_present})


@main.route('/api/conversations', methods=['GET'])
def get_conversations():
    """Get all conversations for the current user"""
    user_id = str(current_user.id) if current_user.is_authenticated else _get_guest_id()
    conversations = Conversation.get_user_conversations(user_id)
    return jsonify({'conversations': conversations})


@main.route('/api/conversations', methods=['POST'])
def create_conversation():
    """Create a new conversation"""
    payload = request.get_json(silent=True) or {}
    title = payload.get('title', 'Biseda e re')
    
    user_id = str(current_user.id) if current_user.is_authenticated else _get_guest_id()
    conversation = Conversation.create_conversation(user_id, title)
    
    return jsonify({
        'success': True,
        'conversation': conversation
    })


@main.route('/api/conversations/<conversation_id>', methods=['GET'])
def get_conversation(conversation_id):
    """Get a specific conversation with its messages"""
    user_id = str(current_user.id) if current_user.is_authenticated else _get_guest_id()
    conversation = Conversation.get_conversation(conversation_id, user_id)
    
    if not conversation:
        return jsonify({'error': 'Conversation not found'}), 404
    
    messages = Conversation.get_conversation_messages(conversation_id, user_id)
    conversation['messages'] = messages
    
    return jsonify({'conversation': conversation})


@main.route('/api/conversations/<conversation_id>', methods=['PUT'])
def update_conversation(conversation_id):
    """Update conversation title"""
    payload = request.get_json(silent=True) or {}
    title = payload.get('title')
    
    if not title:
        return jsonify({'error': 'Title is required'}), 400
    
    user_id = str(current_user.id) if current_user.is_authenticated else _get_guest_id()
    success = Conversation.update_conversation_title(conversation_id, title, user_id)
    
    if success:
        return jsonify({'success': True})
    else:
        return jsonify({'error': 'Conversation not found or update failed'}), 404


@main.route('/api/conversations/<conversation_id>', methods=['DELETE'])
def delete_conversation(conversation_id):
    """Delete a conversation"""
    user_id = str(current_user.id) if current_user.is_authenticated else _get_guest_id()
    success = Conversation.delete_conversation(conversation_id, user_id)
    
    if success:
        return jsonify({'success': True})
    else:
        return jsonify({'error': 'Conversation not found or deletion failed'}), 404


@main.route('/api/conversations/<conversation_id>/clear', methods=['POST'])
def clear_conversation(conversation_id):
    """Clear all messages in a conversation"""
    user_id = str(current_user.id) if current_user.is_authenticated else _get_guest_id()
    success = Conversation.clear_conversation_messages(conversation_id, user_id)
    
    if success:
        return jsonify({'success': True})
    else:
        return jsonify({'error': 'Conversation not found or clear failed'}), 404

@main.route('/quiz')
def quiz():
    return render_template('quiz.html')

@main.route('/quiz/results')
def quiz_results():
    skin_type = request.args.get('skin_type', '').strip()
    concern   = request.args.get('concern', '').strip()

    # Each concern maps to the exact subcategory name used in the database
    subcategory_map = {
        'Akne':         'Kundër Akneve',
        'Anti-aging':   'Anti-aging & Rrudhat',
        'Hidratim':     'Hidratues',
        'Shkëlqim':     'Pigmentim & Njolla',
        'Diell':        'Kremra Dielli (SPF)',
        'Sensitivitet': 'Lëkurë Sensitive',
    }

    subcategory = subcategory_map.get(concern)
    kwargs = {'category': 'Dermokozmetikë'}
    if subcategory:
        kwargs['subcategory'] = subcategory

    return redirect(url_for('main.products', **kwargs))

@main.route('/banner/<banner_id>')
def click_banner(banner_id):
    from bson.objectid import ObjectId
    banner = Banner.get_by_id(banner_id)
    if not banner:
        return redirect(url_for('main.index'))

    # Record click analytics
    try:
        mongo.db.banners.update_one(
            {'_id': ObjectId(banner_id)},
            {'$inc': {'click_count': 1}}
        )
    except Exception:
        pass

    link_type = banner.get('link_type') or ''
    link_value = (banner.get('link_value') or '').strip()

    if link_type == 'category' and link_value:
        return redirect(url_for('main.products', category=link_value))
    elif link_type == 'brand' and link_value:
        return redirect(url_for('main.products', brand=link_value))
    elif link_type == 'custom_products' and link_value:
        return redirect(url_for('main.products', search=link_value))
    elif link_type == 'offer' and link_value:
        return redirect(url_for('main.products', discount_only='true', offer_name=link_value))
    else:
        # all_offers — or any type whose link_value wasn't saved correctly
        return redirect(url_for('main.products', discount_only='true'))


@main.route('/newsletter/subscribe', methods=['POST'])
def newsletter_subscribe():
    from flask import jsonify
    import datetime
    email = (request.form.get('email') or (request.json or {}).get('email') or '').strip().lower()
    if not email or '@' not in email:
        return jsonify({'ok': False, 'message': 'Email i pavlefshëm.'}), 400

    already = False
    if current_user.is_authenticated:
        already = bool(current_user.newsletter_subscribed if hasattr(current_user, 'newsletter_subscribed') else False)
        User.set_newsletter(current_user.id, True)
    else:
        existing = mongo.db.newsletter_subscribers.find_one({'email': email})
        already = existing is not None
        mongo.db.newsletter_subscribers.update_one(
            {'email': email},
            {'$set': {'email': email, 'subscribed_at': datetime.datetime.utcnow()}},
            upsert=True
        )

    if already:
        return jsonify({'ok': True, 'already': True, 'message': 'Ky email është tashmë i abonuar.'}), 200

    # Query promo data while still in request context (mongo not available in threads)
    import threading as _threading
    from datetime import datetime as _dt
    try:
        _nl_now = _dt.utcnow()
        _nl_offer_prods = list(mongo.db.products.find(
            {"is_deleted": {"$ne": True}, "discount_price": {"$gt": 0},
             "image_url": {"$exists": True, "$nin": [None, ""]},
             "$or": [{"discount_from": {"$exists": False}}, {"discount_from": None}, {"discount_from": {"$lte": _nl_now}}]},
            {"_id": 1, "name": 1, "price": 1, "discount_price": 1, "image_url": 1},
        ).sort("discount_price", 1).limit(3))
    except Exception:
        _nl_offer_prods = []

    def _send_sub_welcome(_op=_nl_offer_prods):
        try:
            from models.email_utils import _get_smtp_config, _send_simple_email, _email_html, _promo_blocks_html, SITE_BASE_URL, PHARMACY_PHONE, PHARMACY_EMAIL_CONTACT
            cfg = _get_smtp_config()
            name = cfg['sender_name']
            base = SITE_BASE_URL.rstrip('/')
            promo = _promo_blocks_html(base, _op)
            body_html = f"""
<h2 style="margin:0 0 6px;color:#1a1f18;font-size:1.1rem;">Faleminderit për abonimin!</h2>
<p style="margin:0 0 18px;color:#64748b;font-size:0.9rem;">Tani jeni pjesë e komunitetit tonë. Do t'ju njoftojmë kur kemi oferta dhe produkte të reja.</p>
{promo}
<div style="text-align:center;margin-bottom:12px;">
  <a href="{base}/products?discount_only=true" style="display:inline-block;background:#4F5D4E;color:#fff;text-decoration:none;font-size:13px;font-weight:700;padding:11px 30px;border-radius:9px;">Shiko Ofertat Tona</a>
</div>
<p style="font-size:0.82rem;color:#9aa095;text-align:center;">Nëse nuk dëshironi të merrni email-e, mund të çabonoheni në çdo kohë nga profili juaj.</p>"""
            html = _email_html("Mirë se vini!", body_html, cfg)
            text = f"Faleminderit për abonimin në {name}!\n\nDo t'ju njoftojmë për ofertat dhe produktet e reja.\n\nShiko ofertat: {base}/products?discount_only=true\n\nTel: {PHARMACY_PHONE} · {PHARMACY_EMAIL_CONTACT}"
            _send_simple_email(cfg, email, f"Mirë se vini — {name}!", text, html)
        except Exception:
            pass
    _threading.Thread(target=_send_sub_welcome, daemon=True).start()

    return jsonify({'ok': True, 'already': False, 'message': 'U abonuat me sukses!'}), 200


@main.route('/profile/newsletter', methods=['POST'])
@login_required
def profile_newsletter():
    subscribed = request.form.get('subscribed') == '1'
    was_subscribed = bool(getattr(current_user, 'newsletter_subscribed', False))
    User.set_newsletter(current_user.id, subscribed)
    flash('Preferencat e abonimit u ruajtën.', 'success')
    # Send welcome email only when newly subscribing (not when unsubscribing)
    if subscribed and not was_subscribed:
        import threading as _threading
        _email = current_user.email
        _name = getattr(current_user, 'username', '') or _email.split('@')[0]
        try:
            from datetime import datetime as _dt2
            _pn_now = _dt2.utcnow()
            _pn_offer_prods = list(mongo.db.products.find(
                {"is_deleted": {"$ne": True}, "discount_price": {"$gt": 0},
                 "image_url": {"$exists": True, "$nin": [None, ""]},
                 "$or": [{"discount_from": {"$exists": False}}, {"discount_from": None}, {"discount_from": {"$lte": _pn_now}}]},
                {"_id": 1, "name": 1, "price": 1, "discount_price": 1, "image_url": 1},
            ).sort("discount_price", 1).limit(3))
        except Exception:
            _pn_offer_prods = []

        def _send(_op=_pn_offer_prods):
            try:
                from models.email_utils import send_welcome_email
                send_welcome_email(_email, _name, offer_products=_op)
            except Exception:
                pass
        _threading.Thread(target=_send, daemon=True).start()
    return redirect(url_for('main.profile'))


@main.route('/unsubscribe/<token>')
def unsubscribe(token):
    from models.db import mongo
    user = mongo.db.users.find_one({"unsub_token": token})
    if user:
        mongo.db.users.update_one({"_id": user["_id"]}, {"$set": {"newsletter_subscribed": False}})
        return render_template('unsubscribe.html', success=True)
    guest = mongo.db.newsletter_subscribers.find_one({"unsub_token": token})
    if guest:
        mongo.db.newsletter_subscribers.delete_one({"_id": guest["_id"]})
        return render_template('unsubscribe.html', success=True)
    return render_template('unsubscribe.html', success=False)


@main.route('/privacy')
def privacy():
    return render_template('privacy.html')


@main.route('/terms')
def terms():
    return render_template('terms.html')


@main.route('/sitemap.xml')
def sitemap():
    from flask import Response, url_for
    from models.db import mongo
    from datetime import datetime

    base = os.getenv('SITE_BASE_URL', 'https://barnatoremeldpharm.com').rstrip('/')
    today = datetime.utcnow().strftime('%Y-%m-%d')

    static_urls = [
        ('/', '1.0', 'daily'),
        ('/products', '0.9', 'daily'),
        ('/about', '0.5', 'monthly'),
    ]

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']

    for path, priority, freq in static_urls:
        lines.append(f'<url><loc>{base}{path}</loc><lastmod>{today}</lastmod>'
                     f'<changefreq>{freq}</changefreq><priority>{priority}</priority></url>')

    try:
        products = mongo.db.products.find(
            {'in_stock': {'$ne': False}},
            {'slug': 1, 'updated_at': 1}
        )
        for p in products:
            slug = p.get('slug') or str(p['_id'])
            lastmod = p.get('updated_at', datetime.utcnow()).strftime('%Y-%m-%d') if p.get('updated_at') else today
            lines.append(f'<url><loc>{base}/product/{slug}</loc>'
                         f'<lastmod>{lastmod}</lastmod>'
                         f'<changefreq>weekly</changefreq><priority>0.8</priority></url>')
    except Exception:
        pass

    lines.append('</urlset>')
    return Response('\n'.join(lines), mimetype='application/xml')
