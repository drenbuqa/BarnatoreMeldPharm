# Production Deployment Checklist — Server-Side Image Upload

> This checklist covers the transition from browser-direct Worker uploads to the
> new server-side `/admin/upload_image_secure` route.
>
> **Do not begin until all pre-flight checks pass.**
> **Do not rotate or unset credentials until the new route is live and verified.**

---

## 1. Required production environment variables

The new route uses the same R2 variables already in production. No new secrets are needed.

| Variable | Purpose | Required? | Action |
|---|---|---|---|
| `R2_ENDPOINT` | Cloudflare R2 S3-compatible endpoint URL | **Yes** | Already set — verify |
| `R2_BUCKET` | R2 bucket name | **Yes** | Already set — verify |
| `R2_PUBLIC_URL` | Public base URL for delivered images | **Yes** | Already set — verify |
| `R2_ACCESS_KEY_ID` | R2 API key (server-side only) | **Yes** | Already set — verify |
| `R2_SECRET_ACCESS_KEY` | R2 API secret (server-side only) | **Yes** | Already set — verify |
| `WORKER_UPLOAD_URL` | Worker endpoint (browser uploads) | **Remove** after deploy + verify |
| `WORKER_UPLOAD_SECRET` | Worker Bearer token (exposed to browser) | **Remove** after deploy + verify |

Verify the five R2 variables are present before deploying:
```bash
fly secrets list | grep -E "R2_ENDPOINT|R2_BUCKET|R2_PUBLIC_URL|R2_ACCESS_KEY_ID|R2_SECRET_ACCESS_KEY"
```
All five must appear. If any are missing, set them before continuing.

---

## 2. End-to-end testing confirmation

**Status of isolated testing:**

| Test | Environment | Result |
|---|---|---|
| Magic-bytes validation (12 types) | Isolated Python test | ✅ 12/12 PASS |
| Backup round-trip (5 synthetic products) | Isolated mongod:37017 | ✅ 12/12 PASS |
| Template: no Worker secret in JS | Code grep | ✅ Zero occurrences |
| Template: CSRF token always sent | Code review | ✅ Confirmed |
| Route: `@login_required` + `@admin_required` | Code review | ✅ Confirmed |
| Route: UUID object keys (no client filename) | Code review | ✅ Confirmed |

**Not yet tested (requires staging with live R2 credentials):**

- [ ] Actual image bytes written to and read back from the R2 bucket
- [ ] Main product image upload
- [ ] Additional gallery image upload (append mode)
- [ ] Variant image upload
- [ ] 3+ simultaneous uploads
- [ ] Upload failure handling (R2 unreachable)
- [ ] Existing image URL preserved on save (unchanged URL not re-uploaded)

Before deploying to production, perform these tests in staging (or on a development
machine with R2 credentials) by visiting `/admin/product/new`, uploading several
images, and confirming the returned URLs are accessible.

---

## 3. Deployment order

Follow this order exactly. Steps are numbered; do not skip or reorder.

```
PRE-FLIGHT
  [1] Run backup:  python scripts/backup_full.py --confirm-production
      Confirm output: "Backup complete" with expected product counts.
      Keep this backup directory until the full transition is verified.

  [2] Verify R2 variables (Section 1 above).

  [3] Test /admin/product/new on PRODUCTION in its current state (before deploy).
      Upload one image. Confirm it still works (baseline).

DEPLOY
  [4] Deploy the code (git push + fly deploy, or your normal process).
      Do not rotate or unset any secret yet.

  [5] Once healthy: test /admin/product/new again.
      Upload a main image, an extra gallery image, a variant image.
      Open DevTools → Sources. Confirm _WORKER_SECRET is absent from page source.
      Confirm uploaded URLs are r2.dev/products/<uuid>.jpg.

  [6] Test the product form save: edit an existing product without changing images.
      Confirm existing image URLs are preserved (not re-uploaded or cleared).

CREDENTIAL RETIREMENT (only after Step 5 + 6 pass)
  [7] Remove Worker variables from Fly.io:
        fly secrets unset WORKER_UPLOAD_SECRET WORKER_UPLOAD_URL
      App restarts automatically. Confirm healthy.

  [8] Invalidate the credential at Cloudflare (Section 4 below).

POST-TRANSITION VERIFICATION
  [9] Upload another test image on the live site. Confirm it works.
 [10] Verify existing product images still load (Section 5 below).
 [11] Check Cloudflare Worker logs for any traffic using the old secret.
      If you see requests, trace the source before proceeding.
```

---

## 4. Retiring the exposed Worker credential

The old `WORKER_UPLOAD_SECRET` value must be invalidated at the Cloudflare Worker
so it can no longer be used by anyone who captured it from DevTools.

**Do this only after Step 7 above (secret removed from Fly.io).**

```
Option A — Rotate the Worker secret (keep Worker deployed)
  Cloudflare dashboard
    → Workers & Pages
    → your upload Worker
    → Settings → Variables and Secrets
    → Edit UPLOAD_SECRET → set a new random value (openssl rand -hex 32)
  The old secret is immediately invalid. The Flask app no longer uses the Worker,
  so the new value does not need to be set anywhere else.

Option B — Delete the Worker entirely (recommended if nothing else uses it)
  Cloudflare dashboard
    → Workers & Pages
    → your upload Worker
    → Settings → Delete Worker
  This removes the route and invalidates all credentials by destroying the Worker.
  Confirm no other site, script or integration calls this Worker before deleting.
```

Both options prevent the exposed secret from being replayed. Option B is cleaner.

---

## 5. Verifying existing product images remain available

Existing images are stored in Cloudflare R2 and served via `R2_PUBLIC_URL`. This
deployment does not touch R2 object storage — it only changes how new images are
uploaded. Existing image URLs will continue to work.

To confirm after deploy:
```bash
# Pick any active product's image_url from the admin dashboard and curl it:
curl -I "https://<R2_PUBLIC_URL>/products/<existing-key>.jpg"
# Expected: HTTP/2 200
```

If images stop loading after deploy, the issue is with R2 environment variables
(Section 1), not the upload route change. Verify `R2_PUBLIC_URL` has not changed.

---

## 6. Rollback plan — without reintroducing the exposed credential

**The old Worker path must not return in any rollback.** The credential is
considered compromised; reintroducing it to browser JS would re-expose it.

```
If the new upload route fails in production after deploy:

  Option A — Fix forward (preferred)
    Identify the error from fly logs.
    The most likely causes are missing R2 environment variables (fix: set them)
    or a boto3 dependency issue (fix: check requirements.txt).
    Patch and redeploy. Do not revert to the Worker path.

  Option B — Code-only revert (if Option A is not possible immediately)
    git revert HEAD   # reverts only the code change
    fly deploy
    IMPORTANT: do NOT re-add WORKER_UPLOAD_SECRET to Fly.io secrets.
    Without the secret, the template will render _WORKER_SECRET = ""
    and _USE_WORKER will be false, so uploads will fall back to the
    existing /upload-image route — which is server-side and safe.
    The Worker will be called with an empty Bearer token and will reject
    all requests (401). This is acceptable as a temporary fallback.

  What NOT to do in a rollback:
    - Do not re-add WORKER_UPLOAD_SECRET to Fly.io secrets.
    - Do not restore the WORKER_UPLOAD_URL variable.
    - Do not revert the template change that removed the secret from JS.
```

---

*No credentials, secrets or connection strings in this file.*
