# Security Transition Notes — R2 Upload Credential

> These notes supplement the production deployment checklist.
> Do not deploy, rotate or invalidate credentials without approval.

---

## 1. Which credential must be invalidated

The credential that must be invalidated is `WORKER_UPLOAD_SECRET` — the **Bearer
token the Flask app sent to the Cloudflare Worker** to authorise an upload request.

This is a secret configured in the Cloudflare Worker's own environment variables
under the name `UPLOAD_SECRET` (or equivalent — check the Worker's Settings →
Variables and Secrets in the Cloudflare dashboard). It is the value that the
Worker checks against the `Authorization: Bearer …` header it receives.

**Removing the Fly.io secret (`fly secrets unset WORKER_UPLOAD_SECRET`) is NOT
credential invalidation.** It stops the Flask app from sending the value to the
Worker in future requests. It does not invalidate the credential at the Cloudflare
Worker, which will continue to accept requests using the old value from any client
that captured it from browser DevTools during the exposure window.

**Credential invalidation** means:
- Changing or deleting the `UPLOAD_SECRET` value inside the Cloudflare Worker's
  own settings, so the Worker rejects all requests that use the old token.
- Or deleting the Worker entirely.

Both steps must be done. Fly.io `unset` alone is not sufficient.

---

## 2. What was exposed and why

During the exposure window, the Flask app rendered `WORKER_UPLOAD_SECRET` directly
into the HTML of the product form:

```html
<!-- routes/admin.py passed: worker_secret=os.environ.get('WORKER_UPLOAD_SECRET') -->
<!-- templates/admin/product_form.html rendered: -->
const _WORKER_SECRET = "{{ worker_secret }}";
```

Any logged-in admin who opened a browser DevTools session could read this value
from the page source. Because it was rendered server-side, it was present in the
raw HTML response, not behind any JavaScript obfuscation.

The Worker uses this token to authenticate image upload requests. A person with
the value could upload arbitrary files to your R2 bucket directly, bypassing all
server-side validation (magic-byte check, size limit, Pillow processing).

---

## 3. Current state of the code

After the Phase 2B fix:

- `routes/admin.py`: `worker_secret` and `worker_url` are no longer passed to any
  `render_template` call. The grep `WORKER_UPLOAD_SECRET` returns zero matches in
  `routes/admin.py`.
- `templates/admin/product_form.html`: `_WORKER_SECRET`, `_WORKER_URL`, and
  `_USE_WORKER` are absent from the template. The grep for these names returns zero
  matches.
- All image uploads from the admin form now go to `POST /admin/upload_image_secure`,
  which is a server-side route protected by `@login_required` and `@admin_required`.
  The R2 credentials never leave the server.

---

## 4. Rollback guarantee — no credential re-exposure

A code rollback using `git revert` would restore the old template and route. If
the Fly.io environment variable `WORKER_UPLOAD_SECRET` has already been unset, the
old template renders `_WORKER_SECRET = ""` and `_USE_WORKER = false`, so uploads
fall back to the existing `/upload-image` server route. The credential is not
re-exposed because the variable no longer has a value.

**This guarantee holds only as long as `WORKER_UPLOAD_SECRET` remains unset on
Fly.io.** Do not re-add it.

If a rollback is needed before the Fly.io secret is unset, do not do a code-only
revert — instead unset the Fly.io secret first, then revert the code. This
ensures the value cannot be rendered into the browser even during the rollback
window.

---

## 5. Transition sequence (reference — do not begin without approval)

```
1. Run backup_full.py and keep the backup until transition is verified.
2. Deploy the Phase 2B code (upload_image_secure route, cleaned template).
3. Smoke-test: upload images in admin, confirm DevTools has no Worker secret.
4. fly secrets unset WORKER_UPLOAD_SECRET WORKER_UPLOAD_URL
5. Invalidate UPLOAD_SECRET at the Cloudflare Worker:
     Option A: Dashboard → Worker → Settings → Variables → change UPLOAD_SECRET
     Option B: Dashboard → Worker → Settings → Delete Worker
6. Verify existing product images still load (R2 public URLs unchanged).
7. Upload a new test image. Confirm it works through the new route.
```

Removing Fly.io secrets (step 4) must happen BEFORE or at the same time as
Worker invalidation (step 5), never after, to avoid a window where new code
runs but the old Worker still accepts the old secret.

---

*No credentials or secrets in this document.*
