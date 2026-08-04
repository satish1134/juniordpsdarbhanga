# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Pixel-perfect, modern, multi-page setup with a comprehensive Admin CMS.

## Architecture
- **Frontend**: React + TailwindCSS + shadcn/ui + `ContentContext`. Runtime **ThemeVars** re-skins the site by overriding Tailwind arbitrary hex utilities and can auto-switch based on today's date.
- **Backend**: FastAPI + MongoDB (Motor), HTTPOnly cookie auth, Resend for email
- **CMS**: `content` collection stores `{section, data}` docs, falls back to `DEFAULT_CONTENT` seed

## Completed
- Multi-page site: Home, About, Academics, Facilities, Gallery, Admissions, Fees, Calendar, Careers, Transport, Privacy, Terms
- Full Admin CMS covering every section
- HTTPOnly cookie auth
- Editable Mission/Vision/Purpose, Awards, Transport, Brochure
- Admission enquiry email alerts via Resend with full editor
- Theme Colors editor — 7 presets + 8 custom slots
- **Feb 2026 (this iteration)** Seasonal Themes scheduler — auto palette swap on Diwali, Independence Day, Founder's Day (and any custom festival)

## Seasonal Themes Feature
- Admin → Site Content → Theme Colors → **Seasonal Themes** section
- Enable/disable master toggle
- Each festival card: name, enable toggle, priority, start month/day, end month/day, 8 color pickers
- Recurring yearly windows (MM/DD → MM/DD), supports year-wrap ranges like Dec 28 → Jan 3
- Higher priority wins on overlap
- Palette re-evaluates every hour so the site flips at midnight without a reload
- Base palette is used outside all seasonal windows
- Default festivals seeded: Independence Day (Aug 13-16), Diwali (Oct 25 – Nov 5), Founder's Day (Nov 14)
- Verified with unit-style tests: Feb 4 → base, Aug 15 → Independence Day, Oct 30/Nov 1/5 → Diwali, Nov 14 → Founder's Day (priority wins)

## Test Credentials
See `/app/memory/test_credentials.md`

## Backlog (P1 → P2)
- **P1** Populate CBSE Affiliation No. via Admin
- **P1** Verify domain at resend.com/domains
- **P2** Refactor ContentEditor.jsx (~2500 lines) into per-section sub-editors
- **P2** Direct PDF upload for brochure (currently URL-based)

## Key Files
- `/app/backend/server.py` — `DEFAULT_CONTENT` seeds (theme + seasonal_themes)
- `/app/frontend/src/components/ThemeVars.jsx` — theme injector + presets + `resolveActiveTheme`
- `/app/frontend/src/components/ContentEditor.jsx` — CMS panel including Seasonal Themes UI
- `/app/frontend/src/App.js` — mounts `<ThemeVars />`

## Notes for Next Agent
- Seasonal windows recur yearly. For lunar/moving festivals like Diwali, admin must update the range each year before the festival week.
- `window.__jdpsActiveSeasonalTheme` holds the active festival name (or is deleted) — future features (e.g., a festive banner) can read it.
