# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Pixel-perfect, modern, multi-page setup with a comprehensive Admin CMS.

## Architecture
- **Frontend**: React + TailwindCSS + shadcn/ui + `ContentContext`. Runtime **ThemeVars** re-skins the site and auto-switches on festivals.
- **Backend**: FastAPI + MongoDB (Motor). HTTPOnly cookie auth. Resend for email. Security-hardened middleware.
- **CMS**: `content` collection stores `{section, data}` docs, falls back to `DEFAULT_CONTENT` seed.

## Completed
- Multi-page site with full Admin CMS
- Editable Mission/Vision/Purpose, Awards, Transport, Brochure sections
- Admission enquiry email alerts via Resend
- Theme Colors editor with 7 presets + 8 custom slots + seasonal auto-swap
- **Feb 2026 (this iteration)** Full security hardening pass — headers, CORS, brute-force, robots.txt

## Security Hardening (this iteration)
- **HSTS** — `Strict-Transport-Security: max-age=31536000; includeSubDomains; preload`
- **CSP** — strict `default-src 'self'`, `frame-ancestors 'none'`, `object-src 'none'`, `base-uri 'self'`
- **X-Frame-Options: DENY** — clickjacking protection
- **X-Content-Type-Options: nosniff** — MIME sniffing off
- **Referrer-Policy: strict-origin-when-cross-origin**
- **Cross-Origin-Opener-Policy: same-origin**
- **Permissions-Policy** — blocks camera, mic, geolocation, payment, USB, sensors, cohort tracking
- **Server header** replaced (`jdps-web`), OpenAPI/`/docs`/`/redoc` disabled
- **CORS** — no more wildcard. Restricted to explicit allow-list (env `ALLOWED_ORIGINS` + preview + `juniordpsdarbhanga.com` + localhost). Methods/headers whitelisted.
- **Brute-force login protection** — 5 failed attempts (per username + IP) within 15 minutes returns `429 Too Many Requests` with `Retry-After`. Verified via test.
- **`robots.txt`** — disallows `/admin`, `/admin/*`, `/api/`
- **HTML meta** — added `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy` as `<meta http-equiv>`, updated `<title>` and description

## Test Credentials
See `/app/memory/test_credentials.md` — admin/admin123. Locks out after 5 wrong attempts.

## Backlog (P1 → P2)
- **P1** Populate CBSE Affiliation No. via Admin
- **P1** Verify school domain at resend.com/domains
- **P2** Optional TOTP/OTP 2FA for admin (requires SMS or authenticator app provider)
- **P2** Move brute-force store from in-memory to Redis for multi-worker setups
- **P2** Refactor ContentEditor.jsx (~2600 lines) into sub-editors

## Key Files
- `/app/backend/server.py` — routes, SecurityHeadersMiddleware, brute-force helpers, restricted CORS
- `/app/backend/.env` — `RESEND_API_KEY`, `SENDER_EMAIL`, optional `ALLOWED_ORIGINS`
- `/app/frontend/public/robots.txt` — search-engine block for admin/api
- `/app/frontend/public/index.html` — updated meta + title
- `/app/frontend/src/components/ThemeVars.jsx` — theme injector + seasonal scheduler
- `/app/frontend/src/components/ContentEditor.jsx` — Admin CMS

## Notes for Next Agent
- To add another allowed CORS origin without code change, append to `ALLOWED_ORIGINS` env var (comma-separated)
- Uvicorn's default `Server: uvicorn` header appears alongside `jdps-web` when hitting the backend directly on localhost; the external URL goes through Cloudflare which further overrides. No leak to attackers via the public URL.
- OpenAPI docs are disabled — if you need `/docs` back for local API exploration, re-enable in the `FastAPI(...)` constructor.
