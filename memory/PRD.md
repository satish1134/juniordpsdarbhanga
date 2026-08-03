# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Pixel-perfect, modern, multi-page setup with a comprehensive Admin CMS.

## Architecture
- **Frontend**: React (React Router DOM), TailwindCSS, shadcn/ui, `ContentContext` for global CMS state
- **Backend**: FastAPI + MongoDB (Motor), HTTPOnly cookie auth, **Resend for transactional email**
- **CMS**: `content` collection stores `{section, data}` docs, falls back to `DEFAULT_CONTENT` seed in `server.py`

## Completed
- Multi-page site: Home, About, Academics, Facilities, Gallery, Admissions, Fees, Calendar, Careers, Transport, Privacy, Terms
- Full Admin CMS (`ContentEditor.jsx`) editing every section
- HTTPOnly cookie auth (`/api/auth/login`, `/logout`, `/me`)
- Navbar shows Careers + Transport + UDISE badge (CBSE slot ready) — logo shifted left, single-line school name
- **Feb 2026** Added editable sections: Mission/Vision/Purpose, Awards, Transport Policies page, Download Brochure
- **Feb 2026 (this iteration)** Wired Resend email alerts for admission enquiries with full CMS editor

## Email Alerts Feature (Resend)
- **When**: Every POST /api/enquiries fires a background email to configured recipients
- **Config**: Admin → Site Content → **Email Alerts** tab
  - Enable/disable toggle
  - Comma-separated recipient list
  - From address (must be a Resend-verified sender)
  - Reply-to (blank = replies go back to the parent)
  - Subject template with `{name}` and `{grade}` placeholders
  - Intro line shown at top of email
  - Optional parent thank-you email (disabled by default while Resend is in test mode)
  - "Send test email" button for one-click verification
- **Test endpoint**: `POST /api/enquiries/test-email` (admin only)
- **Test mode caveat**: Resend restricts test-mode delivery to the account owner's email. Verify a domain at resend.com/domains + update "From address" to your school domain to send to any recipient.
- **Env vars added**: `RESEND_API_KEY`, `SENDER_EMAIL` in `backend/.env`
- **Package added**: `resend>=2.0.0`

## Test Credentials
See `/app/memory/test_credentials.md`

## Backlog (P1 → P2)
- **P1** Populate CBSE Affiliation No. via Admin so the navbar badge renders
- **P1** Verify school domain at resend.com/domains to allow sending to any recipient (currently test mode only)
- **P2** Refactor monolithic `ContentEditor.jsx` (~2100 lines) into per-section sub-editors
- **P2** Allow direct PDF upload for brochure (currently URL-based)

## Key Files
- `/app/backend/server.py` — routes, `DEFAULT_CONTENT` seed, `_send_enquiry_notifications` helper
- `/app/backend/.env` — Resend key
- `/app/frontend/src/components/ContentEditor.jsx` — CMS panel + Email Alerts tab
- `/app/frontend/src/lib/api.js` — `sendTestEnquiryEmail`
- `/app/frontend/src/mock.js` — `navLinks`

## Notes for Next Agent
- Email flow uses `asyncio.create_task` (fire-and-forget) — parent form response is instant even if email is slow
- Fetching settings from `db.content.find_one({"section": "email_settings"})` — NOT `{"type": "site_content"}`
- Resend SDK is synchronous; always wrap with `asyncio.to_thread`
- Default recipient seeded to `juniordpsdarbhanga@gmail.com` (the Resend account owner) so it works out of the box
