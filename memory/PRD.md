# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Pixel-perfect, modern, multi-page setup with a comprehensive Admin CMS.

## Architecture
- **Frontend**: React + TailwindCSS + shadcn/ui + `ContentContext`. Runtime **ThemeVars** re-skins the site and auto-switches on festivals.
- **Backend**: FastAPI + MongoDB (Motor). HTTPOnly cookie auth + TOTP 2FA. Resend for email. Security-hardened.
- **CMS**: `content` collection stores `{section, data}` docs, falls back to `DEFAULT_CONTENT` seed.

## Completed
- Multi-page site with full Admin CMS
- Editable sections: Mission/Vision/Purpose, Awards, Transport, Brochure, Careers
- Admission enquiry email alerts via Resend with editor
- Theme Colors editor — 7 presets + 8 custom slots + seasonal auto-swap
- Security hardening — HSTS, CSP, XFO, nosniff, strict CORS, brute-force lockout, robots.txt
- **Feb 2026 (this iteration)** TOTP 2FA + Admin Audit Log

## TOTP 2FA (this iteration)
- `pyotp` + `qrcode[pil]` backend, `qrcode.react` frontend
- MongoDB `admin_security` collection stores `{username, secret, enabled}`
- Endpoints: `GET /api/admin/2fa/status`, `POST /api/admin/2fa/setup`, `POST /api/admin/2fa/enable`, `POST /api/admin/2fa/disable`
- Login (`POST /api/admin/login`) accepts optional `otp`; if 2FA enabled, returns 401 "OTP required" without one, 401 "Invalid OTP" for wrong codes
- Login UI on `AdminLogin.jsx` shows a 6-digit input when the backend requests OTP
- Setup UI in Admin → Security tab: QR code + manual secret + verify input
- Disable requires the current authenticator code
- End-to-end verified: enable → login-without-OTP 401 → login-with-OTP 200 → disable

## Audit Log (this iteration)
- MongoDB `audit_log` collection stores `{id, timestamp, action, actor, ip, user_agent, details}`
- Helper `audit_log(action, actor, request, details)` records every important admin/user action
- Instrumented events: `admin.login_success`, `admin.login_failed`, `admin.logout`, `admin.2fa_setup_started`, `admin.2fa_enabled`, `admin.2fa_disabled`, `enquiry.created`, `enquiry.status_updated`, `enquiry.deleted`, `content.save.{section}`, `content.reset.{section}`
- `GET /api/audit-log?limit&skip&action` returns paginated events (admin-only)
- Admin → Audit Log tab shows events in a searchable table with action-filter chips, colored badges, pagination, refresh button

## Test Credentials
See `/app/memory/test_credentials.md` — admin/admin123. TOTP secret is generated in-app; enable via Admin → Security.

## Backlog (P1 → P2)
- **P1** Populate CBSE Affiliation No.
- **P1** Verify domain at resend.com/domains
- **P2** Refactor ContentEditor.jsx into sub-editors
- **P2** Move brute-force store from in-memory to Redis for multi-worker setups
- **P2** Export audit-log to CSV, retention/pruning policy
- **P2** Backup recovery codes for lost authenticator

## Key Files
- `/app/backend/server.py` — all routes + SecurityHeadersMiddleware + TOTP endpoints + audit_log helper
- `/app/frontend/src/pages/AdminLogin.jsx` — OTP prompt on 401 "OTP required"
- `/app/frontend/src/pages/AdminDashboard.jsx` — Security + Audit Log tabs
- `/app/frontend/src/components/TwoFactorPanel.jsx` — QR + enable/disable UI
- `/app/frontend/src/components/AuditLogPanel.jsx` — event table with filters + pagination
- `/app/frontend/src/lib/api.js` — 2FA + audit APIs

## Notes for Next Agent
- TOTP secret is stored plaintext in Mongo (single admin, MVP). For higher security, use client-side field encryption (CSFLE) — see playbook.
- `valid_window=1` is used for OTP verification (accepts adjacent 30 s windows) to smooth over clock drift; tighten to 0 if you want stricter.
- Audit log is unbounded — add a TTL index on `timestamp` (e.g., 180 days) once volume warrants.
