# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Pixel-perfect, modern, multi-page setup with a comprehensive Admin CMS.

## Architecture
- **Frontend**: React + TailwindCSS + shadcn/ui + `ContentContext`. Runtime **ThemeVars** injector re-skins the site by overriding Tailwind arbitrary hex utilities.
- **Backend**: FastAPI + MongoDB (Motor), HTTPOnly cookie auth, Resend for transactional email
- **CMS**: `content` collection stores `{section, data}` docs, falls back to `DEFAULT_CONTENT` seed

## Completed
- Multi-page site: Home, About, Academics, Facilities, Gallery, Admissions, Fees, Calendar, Careers, Transport, Privacy, Terms
- Full Admin CMS editing every section + logo + fonts + font sizes + display sizes
- HTTPOnly cookie auth
- Navbar shows Careers + Transport + UDISE badge, logo shifted left with single-line school name
- **Feb 2026** Editable sections: Mission/Vision/Purpose, Awards, Transport Policies, Download Brochure
- **Feb 2026** Admission enquiry email alerts via Resend with full editor
- **Feb 2026 (this iteration)** Theme Colors editor — 6 presets + 8 custom color slots, live site-wide swap

## Theme Colors Feature
- Admin → Site Content → **Theme Colors** tab
- 6 presets: Emerald & Gold (default), Royal Sapphire, Regal Maroon, Modern Teal, Midnight Purple, Ocean Navy, Forest & Terracotta
- 8 custom color pickers: primary, primary_dark, primary_darker, accent, accent_dark, cream_light, cream_bg, cream_neutral
- Live palette bar preview at the bottom of the tab
- Implementation: `/app/frontend/src/components/ThemeVars.jsx` reads `content.theme`, injects a `<style>` with high-specificity Tailwind arbitrary utility overrides for all bg/text/border/ring/fill/stroke/from/via/to utilities, including hover variants and opacity variants /5–/95 via `color-mix()`

## Test Credentials
See `/app/memory/test_credentials.md`

## Backlog (P1 → P2)
- **P1** Populate CBSE Affiliation No. via Admin so the navbar badge renders
- **P1** Verify school domain at resend.com/domains to allow sending to any recipient
- **P2** Refactor monolithic `ContentEditor.jsx` (~2400 lines) into per-section sub-editors
- **P2** Allow direct PDF upload for brochure

## Key Files
- `/app/backend/server.py` — routes, `DEFAULT_CONTENT` seed (includes `theme`)
- `/app/frontend/src/components/ThemeVars.jsx` — theme override injector + `THEME_PRESETS` + `DEFAULT_THEME`
- `/app/frontend/src/App.js` — mounts `<ThemeVars />`
- `/app/frontend/src/components/ContentEditor.jsx` — CMS panel with Theme Colors tab

## Notes for Next Agent
- Theme override CSS uses attribute selectors like `.bg-\[\#0a5f3d\]` with `!important`. Rules are generated at runtime for 10 source hex values × 10 utilities × 18 opacity variants × 2 states = large but well within browser capacity.
- Adding a new preset: append to `THEME_PRESETS` in `ThemeVars.jsx`. Adding a new theme slot: extend `DEFAULT_THEME`, add to the `map` array in `buildOverrides`, add the source hex the app currently uses.
