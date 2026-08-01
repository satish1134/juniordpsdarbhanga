# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Create a pixel-perfect, modern clone with a multi-page setup and comprehensive Admin CMS so staff can manage all site content.

## Architecture
- **Frontend**: React (React Router DOM), TailwindCSS, shadcn/ui, ContentContext for global CMS state
- **Backend**: FastAPI + MongoDB (Motor), HTTPOnly cookie auth
- **CMS**: Single `content` collection stores `site_content` doc consumed by every page via `ContentContext`

## Completed
- Multi-page site: Home, About, Academics, Facilities, Gallery, Admissions, Fees, Calendar, Careers, Privacy, Terms
- Full Admin CMS (`ContentEditor.jsx`) editing all sections, colors, sizes, logo
- HTTPOnly cookie auth (`/api/auth/login`, `/logout`, `/me`)
- Navbar badges: UDISE (visible), CBSE No. (slot ready, awaits value)
- Careers page linked in **Navbar and Footer** (Feb 2026)

## Test Credentials
Admin: `admin` / `admin123` — see `/app/memory/test_credentials.md`

## Backlog (P1 → P2)
- **P1** Email alerts on `/api/enquiries` (blocked on user's email-provider choice — Resend / SendGrid / SMTP)
- **P1** Populate CBSE Affiliation No. in CMS so the navbar badge renders
- **P2** Refactor monolithic `ContentEditor.jsx` (800+ lines) into per-section sub-editors
- **P2** Refactor `AdminDashboard.jsx` (400+ lines)

## Key Files
- `/app/backend/server.py` — routes + CMS seed data
- `/app/frontend/src/components/ContentEditor.jsx` — CMS panel
- `/app/frontend/src/lib/ContentContext.jsx` — global content fetch
- `/app/frontend/src/mock.js` — `navLinks` (single source for navbar + footer explore)
- `/app/frontend/src/components/Navbar.jsx`, `Footer.jsx`
- `/app/frontend/src/pages/CareersPage.jsx`

## Notes for Next Agent
- To add a new nav item: edit `navLinks` in `/app/frontend/src/mock.js` (used by both Navbar and Footer's Explore).
- Any new section requires updates to: `ContentContext.jsx`, seed in `server.py`, and a tab in `ContentEditor.jsx`.
- Auth is cookie-based (`credentials: true`), no localStorage tokens.
