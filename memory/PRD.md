# Junior DPS Darbhanga — Product Requirements

## Original Problem Statement
Build a revised and advanced website for https://www.juniordpsdarbhanga.com. Pixel-perfect, modern, multi-page setup with a comprehensive Admin CMS.

## Architecture
- **Frontend**: React (React Router DOM), TailwindCSS, shadcn/ui, `ContentContext` for global CMS state
- **Backend**: FastAPI + MongoDB (Motor), HTTPOnly cookie auth
- **CMS**: `content` collection stores per-section docs; falls back to `DEFAULT_CONTENT` seed in `server.py`

## Completed
- Multi-page site: Home, About, Academics, Facilities, Gallery, Admissions, Fees, Calendar, Careers, **Transport**, Privacy, Terms
- Full Admin CMS (`ContentEditor.jsx`) editing every section
- HTTPOnly cookie auth (`/api/auth/login`, `/logout`, `/me`)
- Navbar shows Careers + Transport + UDISE badge (CBSE slot ready)
- **Feb 2026**: Added editable sections — Mission/Vision/Purpose, Awards, Transport Policies (page), Download Brochure

## Test Credentials
See `/app/memory/test_credentials.md` — admin / admin123

## Home Page Section Order
Hero → Marquee → About → **Mission/Vision/Purpose** → Academics → Facilities → Gallery → **Awards** → News+Testimonials → Mobile App → **Brochure** → Admissions → Contact

## New CMS Sections (this iteration)
| Section key | Where it renders | Editable via |
|---|---|---|
| `mission_vision_purpose` | Home (below About) | Admin CMS → "Mission / Vision / Purpose" tab |
| `awards` | Home (below Gallery) | Admin CMS → "Awards" tab |
| `transport_policies` | `/transport` page (linked from navbar + footer) | Admin CMS → "Transport" tab |
| `brochure` | Home (below Mobile App) | Admin CMS → "Brochure" tab |

Each section has enable/disable toggle (where applicable) + intro fields + array of items with reorder/remove.

## Backlog (P1 → P2)
- **P1** Email alerts on `/api/enquiries` (blocked on user's email-provider choice)
- **P1** Populate CBSE Affiliation No. via Admin so the navbar badge renders
- **P2** Refactor monolithic `ContentEditor.jsx` (~2000 lines) into per-section sub-editors
- **P2** Allow direct PDF upload for brochure (currently URL-based)

## Key Files
- `/app/backend/server.py` — routes + `DEFAULT_CONTENT` seed
- `/app/frontend/src/components/ContentEditor.jsx` — CMS panel
- `/app/frontend/src/lib/ContentContext.jsx` — global content fetch
- `/app/frontend/src/mock.js` — `navLinks` (single source for Navbar + Footer Explore)
- New: `MissionVisionPurpose.jsx`, `AwardsSection.jsx`, `BrochureBand.jsx`, `pages/TransportPage.jsx`

## Notes for Next Agent
- To add a section: extend `DEFAULT_CONTENT` in `server.py`, render a component consuming `useContent()`, add a tab block in `ContentEditor.jsx`, add key to `SECTIONS` array
- Reorderable arrays inside object sections must be added to the `withIds` block near `load()` in `ContentEditor.jsx`
- Icons on Transport page come from Lucide (`lucide-react`); users can type any Lucide icon name in the editor
