import os
import logging
import time
from datetime import timedelta
from dotenv import load_dotenv
from flask import Flask, render_template, request, jsonify, session
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix
try:
    from flask_compress import Compress
except ImportError:
    Compress = None

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

from models.db import init_db, mongo
from bson import ObjectId
from models.user import User
from routes.main import main
from routes.auth import auth
from routes.cart import cart_bp
from routes.admin import admin
from routes.feed import feed_bp
from models.image_utils import cld

csrf = CSRFProtect()
compress = Compress() if Compress else None
limiter = Limiter(key_func=get_remote_address, default_limits=[], storage_uri="memory://")

from authlib.integrations.flask_client import OAuth
oauth = OAuth()

# Local dotenv files are a development convenience only. Production providers
# such as Fly.io inject authoritative secrets into the process environment.
# Never let a file from the Docker build context override those secrets.
if not os.getenv('FLY_APP_NAME') and not os.getenv('RENDER'):
    load_dotenv(override=False)
    # Explicit shell/test configuration must win over local convenience values.
    # This also prevents isolated integration tests from silently connecting to
    # the URI stored in .env.local.
    load_dotenv('.env.local', override=False)

app = Flask(__name__)
app.config['TEMPLATES_AUTO_RELOAD'] = True
app.jinja_env.filters['cld'] = cld

# Detect if running behind a reverse-proxy (Render, Fly.io, or any host that sets BEHIND_PROXY)
_behind_proxy = bool(os.getenv('RENDER') or os.getenv('FLY_APP_NAME') or os.getenv('BEHIND_PROXY'))

# Trust forwarded headers from the proxy so Flask knows the real scheme/host
if _behind_proxy:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# Security Configuration
_secret_key = os.getenv('SECRET_KEY')
if not _secret_key:
    raise RuntimeError("SECRET_KEY environment variable is not set. Set it before starting the app.")
app.config['SECRET_KEY'] = _secret_key
app.config['MONGO_URI'] = os.getenv('MONGO_URI', 'mongodb://localhost:27017/meldpharm')
app.config['META_PIXEL_ID'] = os.getenv('META_PIXEL_ID', '')
app.config['META_PIXEL_DEBUG'] = os.getenv('META_PIXEL_DEBUG', '').lower() in ('1', 'true', 'yes')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(days=30)
app.config['SESSION_COOKIE_SECURE'] = _behind_proxy
# Flask-Login remember-me cookie — must be set explicitly or the cookie has no expiry
app.config['REMEMBER_COOKIE_DURATION'] = timedelta(days=30)
app.config['REMEMBER_COOKIE_HTTPONLY'] = True
app.config['REMEMBER_COOKIE_SECURE'] = _behind_proxy
# Disable SSL-strict CSRF check so Referer-less requests (e.g. from email links) are not rejected
app.config['WTF_CSRF_SSL_STRICT'] = False
app.config['REMEMBER_COOKIE_SAMESITE'] = 'Lax'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16 MB upload limit

# Gzip compression for text-based responses
app.config['COMPRESS_REGISTER'] = True
app.config['COMPRESS_LEVEL'] = 6
app.config['COMPRESS_MIN_SIZE'] = 500
app.config['COMPRESS_MIMETYPES'] = [
    'text/html', 'text/css', 'application/javascript',
    'application/json', 'text/javascript', 'text/plain',
]

# Google OAuth
app.config['GOOGLE_CLIENT_ID'] = os.getenv('GOOGLE_CLIENT_ID', '')
app.config['GOOGLE_CLIENT_SECRET'] = os.getenv('GOOGLE_CLIENT_SECRET', '')

@app.before_request
def make_session_permanent():
    session.permanent = True

_NO_CACHE_PATHS = ('/login', '/register', '/logout', '/profile', '/orders',
                   '/wishlist', '/forgot-password', '/reset-password', '/quiz',
                   '/api/', '/guest_login', '/exit_guest')

@app.after_request
def set_cache_headers(response):
    if request.path.startswith('/static/'):
        response.cache_control.max_age = 31536000
        response.cache_control.public = True
        response.cache_control.immutable = True
    elif any(request.path.startswith(p) for p in _NO_CACHE_PATHS) or request.method != 'GET':
        response.cache_control.no_store = True
        response.cache_control.private = True
    return response

@app.after_request
def set_analytics_cookie(response):
    from flask import g
    aid = getattr(g, '_meld_aid_new', None)
    if aid:
        secure = _behind_proxy
        response.set_cookie(
            '_meld_aid', aid,
            max_age=60 * 60 * 24 * 365,
            httponly=True,
            samesite='Lax',
            secure=secure
        )
    return response

# Initialize Extensions
csrf.init_app(app)
limiter.init_app(app)
if compress:
    compress.init_app(app)
init_db(app)

def _ensure_indexes():
    try:
        mongo.db.events.create_index([("ts", 1), ("e", 1)], background=True)
        mongo.db.events.create_index([("ts", 1), ("e", 1), ("pid", 1)], background=True)
        mongo.db.events.create_index([("ts", 1)], background=True)
    except Exception:
        pass

with app.app_context():
    _ensure_indexes()

bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'auth.login'
login_manager.login_message = None

# Initialize OAuth once — must happen after app config is set
oauth.init_app(app)
oauth.register(
    name='google',
    client_id=app.config['GOOGLE_CLIENT_ID'],
    client_secret=app.config['GOOGLE_CLIENT_SECRET'],
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'},
)

@login_manager.user_loader
def load_user(user_id):
    return User.get_by_id(user_id)

# ------------------------------------------------------------------
# Security headers on every response
# ------------------------------------------------------------------
@app.after_request
def set_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    if _behind_proxy:
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    # Block common scraper/bot user agents
    ua = request.headers.get('User-Agent', '')
    bot_keywords = ('scrapy', 'wget', 'curl', 'python-requests', 'go-http-client',
                    'httpclient', 'libwww', 'lynx', 'zgrab', 'masscan')
    if any(k in ua.lower() for k in bot_keywords):
        from flask import abort
        abort(403)
    return response

# ------------------------------------------------------------------
# Rate limit error handler
# ------------------------------------------------------------------
@app.errorhandler(429)
def ratelimit_handler(e):
    if request.is_json or request.path.startswith('/api/'):
        return jsonify(error="Shumë kërkesa. Provoni përsëri pas pak."), 429
    return render_template('errors/429.html'), 429

@app.context_processor
def inject_meta_pixel():
    return {
        'meta_pixel_id': app.config.get('META_PIXEL_ID', ''),
        'meta_pixel_debug': app.config.get('META_PIXEL_DEBUG', False),
    }

@app.context_processor
def inject_taxonomy_navigation():
    # Navigation consumes the same server-owned taxonomy as the editor without
    # shipping the full administrative characteristic contract on every page.
    from services.product_taxonomy import legacy_categories
    return {'taxonomy_navigation': legacy_categories()}

@app.context_processor
def inject_bf_promo():
    from routes.promo import get_bf_promo_status
    return {'bf_promo': get_bf_promo_status()}

@app.context_processor
def inject_cart_count():
    from flask import session
    from models.categories import CATEGORIES
    from flask_login import current_user
    import logging

    cart_count = 0
    cart_items = []
    cart_total = 0.0
    cart_savings = 0.0
    delivery_fee = 0.0
    grand_total = 0.0
    wish_count = 0

    try:
        try:
            from models.db import mongo
            if current_user.is_authenticated:
                wish_count = mongo.db.products.count_documents({
                    "favorites": str(current_user.id),
                    "is_deleted": {"$ne": True}
                })
            else:
                wish_count = len(session.get('liked_products', []))
        except Exception as we:
            logging.error(f"Wishlist calculation failed: {we}")

        try:
            cart = session.get('cart', {})
            if cart and mongo is not None and mongo.db is not None:
                from bson import ObjectId
                product_ids = []
                for pid in cart.keys():
                    if pid and ObjectId.is_valid(str(pid)):
                        product_ids.append(ObjectId(str(pid)))

                if product_ids:
                    products_cursor = list(mongo.db.products.find({"_id": {"$in": product_ids}}))
                    products_db = {str(p['_id']): p for p in products_cursor}

                    for pid, qty in cart.items():
                        product = products_db.get(str(pid))
                        if product:
                            try:
                                product['_id'] = str(product['_id'])
                                from routes.promo import effective_price_with_promo
                                original_price = float(product.get('price') or 0.0)
                                base_disc = float(product['discount_price']) if product.get('discount_price') else None
                                _, disc_price = effective_price_with_promo(product, original_price, base_disc)
                                p_price = float(disc_price if disc_price is not None else original_price)
                                qty_int = int(qty)
                                item_total = p_price * qty_int
                                item_savings = (original_price - p_price) * qty_int if disc_price is not None else 0.0
                                cart_total += item_total
                                cart_savings += item_savings
                                cart_count += qty_int
                                product['quantity'] = qty_int
                                product['item_total'] = item_total
                                product['item_savings'] = item_savings
                                product['display_price'] = p_price
                                cart_items.append(product)
                            except:
                                continue

                from routes.cart import calculate_shipping
                country = current_user.country if current_user.is_authenticated and current_user.country else 'Kosova'
                delivery_fee = calculate_shipping(cart_total, country)
                grand_total = cart_total + delivery_fee
        except Exception as ce:
            logging.error(f"Cart processing failed: {ce}")

    except Exception as e:
        logging.error(f"Critical error in context processor: {e}")

    return dict(
        cart_count=int(cart_count),
        cart_items=cart_items,
        cart_total=float(cart_total),
        cart_savings=float(cart_savings),
        delivery_fee=float(delivery_fee),
        grand_total=float(grand_total),
        wishlist_count=int(wish_count),
        global_categories=CATEGORIES
    )


@app.before_request
def _track_request_start_time():
    request._start_time = time.perf_counter()


@app.after_request
def _log_slow_requests(response):
    start_time = getattr(request, '_start_time', None)
    if start_time is None:
        return response
    duration_ms = (time.perf_counter() - start_time) * 1000
    if duration_ms >= 1000:
        logging.warning(
            "Slow request: %s %s -> %s in %.1fms",
            request.method, request.path, response.status_code, duration_ms,
        )
    return response


# Register Blueprints
app.register_blueprint(main)
app.register_blueprint(auth)
app.register_blueprint(cart_bp)
app.register_blueprint(admin)
app.register_blueprint(feed_bp)

# Login/register don't need CSRF — exempting them prevents "Bad Request" when
# navigating from external links (email, bookmarks) where the browser may not
# carry a valid CSRF token from a previous GET.
csrf.exempt(app.view_functions['auth.login'])
csrf.exempt(app.view_functions['auth.register'])
csrf.exempt(app.view_functions['main.toggle_favorite'])

# Error Handlers
@app.errorhandler(404)
def page_not_found(e):
    return render_template('errors/404.html'), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template('errors/500.html'), 500

@app.errorhandler(CSRFError)
def handle_csrf_error(e):
    flash('Sesioni skadoi. Ju lutemi provoni përsëri.', 'warning')
    return redirect(url_for('auth.login'))

if __name__ == '__main__':
    port = int(os.getenv('PORT', '5001'))
    debug = os.getenv('FLASK_DEBUG', '0').lower() not in ('0', 'false', 'no')
    use_reloader = os.getenv('FLASK_USE_RELOADER', '0').lower() in ('1', 'true', 'yes')
    app.run(debug=debug, use_reloader=use_reloader, host='0.0.0.0', port=port)
