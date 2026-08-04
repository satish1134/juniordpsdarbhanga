# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Pixel-perfect, modern, multi-page setup with a comprehensive Admin CMS.

## Architecture
- **Frontend**: React + TailwindCSS + shadcn/ui + `ContentContext`. Runtime **ThemeVars** re-skins the site and auto-switches on festivals.
- **Backend**: FastAPI + MongoDB (Motor). HTTPOnly cookie auth + optional TOTP 2FA. bcrypt password hashes with env fallback. Resend for email. Security-hardened middleware.
- **CMS**: `content` collection stores `{section, data}` docs, falls back to `DEFAULT_CONTENT` seed.

## Completed
- Multi-page site with full Admin CMS
- Editable sections: Mission/Vision/Purpose, Awards, Transport, Brochure, Careers
- Resend email alerts for admission enquiries
- Theme Colors editor — 7 presets + 8 custom slots + seasonal auto-swap
- Security hardening — HSTS, CSP, XFO, nosniff, strict CORS, brute-force lockout, robots.txt
- TOTP 2FA + Admin Audit Log
- **Feb 2026 (this iteration)** Password change + hidden admin access

## This iteration
### Admin password change (owner)
- `POST /api/admin/password/change` (admin-only) — accepts `{current_password, new_password}`
- Minimum length 10; must differ from current
- Stores bcrypt hash in `admin_security.password_hash`; login checks DB first, env fallback second
- Frontend: Admin → Security → **Change password** block with current-password verification, dual show/hide eye toggles, live strength meter, confirm-password validation
- Audit events: `admin.password_changed`, `admin.password_change_failed`
- Verified end-to-end: wrong current → 400, right → 200, old password no longer logs in, same-password rejected

### Hidden Staff Login (bottom-right floater removed)
- `AdminFloatingLink.jsx` deleted entirely — the public site no longer shows any "Edit Site" / "Staff Login" pill
- New `AdminAccessHotkey.jsx` mounts on every public page:
  - Silent (renders nothing)
  - `Alt+Shift+A` shortcut → jumps signed-in admins to `/admin`, everyone else to `/admin/login`
- `robots.txt` already disallows `/admin/*` so search engines don't index the console

## Test Credentials
See `/app/memory/test_credentials.md`.

## Backlog (P1 → P2)
- **P1** Populate CBSE Affiliation No.
- **P1** Verify domain at resend.com/domains
- **P2** Recovery codes for lost authenticator
- **P2** CSV export of audit log with retention policy
- **P2** Refactor ContentEditor.jsx into per-section sub-editors

## Key Files
- `/app/backend/server.py` — `_hash_password`, `_verify_password`, `_check_admin_password`, `/admin/password/change`
- `/app/frontend/src/components/TwoFactorPanel.jsx` — 2FA + password change (via `PasswordChangeBlock`)
- `/app/frontend/src/components/AdminAccessHotkey.jsx` — invisible Alt+Shift+A trigger
- `/app/frontend/src/App.js` — mounts hotkey, removed old floater

## Notes for Next Agent
- bcrypt round=12 default; upgrade with `bcrypt.gensalt(rounds=14)` if compute allows.
- To reset admin to env password: clear `admin_security.password_hash` in Mongo.
- The Alt+Shift+A hotkey is captured on `keydown` at the window level — it works on every public page.
