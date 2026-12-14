# R2 Credential Exposure — Security Fix

## What the exposure was

| Field | Value |
|---|---|
| **File** | `templates/admin/product_form.html` |
| **Line (before fix)** | 1693 |
| **Severity** | HIGH |
| **Impact** | Any authenticated admin could read `WORKER_UPLOAD_SECRET` from browser DevTools (Sources / Network tab). The secret authorised writes to the Cloudflare R2 bucket via the Worker; anyone with it could upload arbitrary files to the bucket. |

The vulnerable code rendered the secret as a JavaScript constant visible to any browser that loaded the product form:

```js
// BEFORE (removed)
const _WORKER_SECRET = "{{ worker_secret }}";
```

The Flask routes for `new_product`, `edit_product`, and their error paths passed `worker_secret=os.environ.get('WORKER_UPLOAD_SECRET','')` into the template context.

## What was changed

### `routes/admin.py`

1. **New route `POST /admin/upload_image_secure`** (added after the existing `/upload-image` route):
   - `@login_required` and `@admin_required` — only authenticated admins reach it.
   - Validates `Content-Type` starts with `image/`.
   - Rejects files larger than 10 MB.
   - Checks magic bytes (first 12 bytes): JPEG (`FF D8 FF`), PNG (`89 50 4E 47`), WebP (`52 49 46 46`), GIF (`47 49 46 38`), AVIF/HEIC (`66 74 79 70` at offset 4). Rejects anything that doesn't match.
   - Processes the image server-side with Pillow (resize + normalise), then uploads to R2 via boto3 — the same method the existing `/upload-image` route uses.
   - Generates object key `products/<uuid4()>.jpg` or `banners/<uuid4()>.jpg` — never derived from the client-supplied filename.
   - Returns `{"url": "..."}` on success, `{"error": "..."}` with appropriate HTTP status on failure.

2. **Removed `worker_url=` and `worker_secret=`** from all three `render_template('admin/product_form.html', ...)` calls (lines ~810, ~834, ~896 before the fix).

### `templates/admin/product_form.html`

Replaced the entire direct-to-Worker JS block:

```js
// BEFORE — removed
const _WORKER_URL    = "{{ worker_url }}";
const _WORKER_SECRET = "{{ worker_secret }}";
const _USE_WORKER    = !!_WORKER_URL;
const _R2_UPLOAD_URL = _USE_WORKER ? _WORKER_URL : "{{ url_for('admin.upload_image') }}";
...
function _buildFetchOpts(fd) {
    if (_USE_WORKER) {
        opts.headers = { 'Authorization': 'Bearer ' + _WORKER_SECRET };
    } else { ... }
}
```

With a simple server-proxy call:

```js
// AFTER — safe
const _R2_UPLOAD_URL = "{{ url_for('admin.upload_image_secure') }}";
...
function _buildFetchOpts(fd) {
    fd.append('csrf_token', document.querySelector('input[name=csrf_token]').value);
    return opts;
}
```

CSRF token is always appended. No secret ever reaches the browser.

## Why it is now safe

Credentials (`R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`) remain on the server as environment variables. The browser sends a multipart POST to `/admin/upload_image_secure`, which is protected by Flask-Login session cookies and CSRF. The server uploads to R2 on the admin's behalf. No credential is serialised into any HTTP response.

## Is the Cloudflare Worker still needed?

The Worker (`cloudflare-worker/`) existed to allow browser-direct uploads to R2 without routing file bytes through the Flask server. After this fix, all uploads go through the Flask server.

**The Worker is no longer needed for the admin upload flow.** It can be left deployed (it is harmless as long as `WORKER_UPLOAD_SECRET` is rotated — see below), or deactivated in the Cloudflare dashboard. If other features (e.g. a future customer-facing image upload) still require it, keep it; otherwise, delete the Worker route.

## Credential rotation instructions

> No actual values are written here. Follow the steps in order.

1. **Generate a new secret.** Use a cryptographically random value of at least 32 bytes (e.g. `openssl rand -hex 32`). Do not reuse the old value.

2. **Update the Worker secret in Cloudflare.** In the Cloudflare dashboard → Workers & Pages → your upload Worker → Settings → Variables and Secrets, update or delete the `WORKER_UPLOAD_SECRET` binding. If the Worker is no longer used, you may delete it entirely.

3. **Remove `WORKER_UPLOAD_SECRET` from the Flask app's environment.** In your Fly.io secrets (or wherever the app is deployed), run:
   ```
   fly secrets unset WORKER_UPLOAD_SECRET
   ```
   Verify the app restarts cleanly.

4. **Remove `WORKER_UPLOAD_URL` from the Flask app's environment** (also no longer used):
   ```
   fly secrets unset WORKER_UPLOAD_URL
   ```

5. **Verify the old credential is no longer used.** Search the entire codebase:
   ```
   grep -r "WORKER_UPLOAD_SECRET\|WORKER_UPLOAD_URL" .
   ```
   Expected: zero results after the fix.

6. **Test an image upload** on the admin product form to confirm the new `/admin/upload_image_secure` route works end-to-end.

7. **Check Cloudflare Worker logs** for any remaining traffic using the old secret. If you see requests, trace their source and block them.

## Cloudflare Worker config that may need updating

- If the Worker is kept for another purpose: its `WORKER_UPLOAD_SECRET` environment variable must be updated to the new value generated in step 1.
- If the Worker is deactivated or deleted: remove any routes in Cloudflare that point to it.
- The R2 bucket CORS policy and access bindings are unaffected by this change (they are server-side credentials, not Worker config).
