# Lane 2: frontend, map and interface (v2)

**Owner:** frontend teammate. **Updated:** December 2026. Requirements: `core/TRD.md` section 2; design: `core/ui_ux_design_brief.md`, `core/app_flow.md`; rendering rules: `data_layer_specs/ROUTIQ_Map_Layer_Build_Spec.pdf` section 10.

## 1. What this lane owns
Everything the user sees: the map, risk shading and textures, search, presets, routes and steps, the incident panel, states, the legend, disclaimer and attribution.

## 2. Tasks

| ID | Task | Depends on | Gate |
|---|---|---|---|
| 2.1 | One shared constants file: tier names (`well_supported`, `limited`, `insufficient_data`), score bands, colours (amber higher, teal lower, never red), textures, preset names; the map style and the legend both read it | Handoff packet (Day 3) | Changing a constant changes both map and legend |
| 2.2 | Load `/localities` polygons (fixture file first) and join scores from `/risk-layer` by `locality_code` | Gazetteer GeoJSON | Polygons render from the real gazetteer |
| 2.3 | Textures: solid, hatched (one pattern per colour class), outline only; darker border on amber | 2.1 | All three textures render with test scores |
| 2.4 | Test: `insufficient_data` can never render with a fill | 2.1 | Test passes in CI or locally |
| 2.5 | Search with autocomplete from `/pois/search`, dropped pin, one-time location | Backend POI endpoint or fixture | Origin and destination set by search or pin |
| 2.6 | Preset control (Fastest, Balanced, Safest) re-querying on selection; time-of-travel control that changes `depart_at` (traffic only) | `/route` contract | Both controls change the request |
| 2.7 | Route display: fastest solid, selected dashed, text labels as well as colour; reveal animation; comparison panel (detour, exposure difference, share on low-confidence edges) | Route response sample | Both routes draw and the panel matches the response |
| 2.8 | Written steps list from `steps` | Route response | Steps display in order |
| 2.9 | Incident panel keyed by `locality_code` from `/incidents/{code}` (excerpts with source links) | Endpoint or fixture | Opening a polygon shows incidents or an empty state |
| 2.10 | States: no route, outside coverage, insufficient data, loading, backend error | All of the above | Each state reachable and readable |
| 2.11 | Persistent disclaimer link and OSM attribution; no OSM public tiles in production | Basemap choice | Visible on every screen |
| 2.12 | Accessibility: contrast checks (amber against its background), keyboard focus, text alternatives to colour | 2.3 | Checked and recorded |
| 2.13 | Basemap and library decision, confirmed with Tanmay | none | Written in `decisions.md` |

## 3. Notes
- Crime scores do not vary by time of day in v1; do not present the time control as a risk toggle.
- Never send or request the road graph; the browser only receives polygons, scores and route geometry.
- Coordinates are `{lat, lng}` objects in requests; GeoJSON geometry is `[lng, lat]`.
- Build against fixture files first; switch to the live API when Lane 3's endpoints exist.

## 4. Not owned
Scoring, routing, data collection, the backend and database.
