> **v2 update (December 2026).** Presets are Fastest / Balanced / Safest. `depart_at` selects the traffic profile cell; crime scores are time-independent in version 1. Route responses return both the fastest and the selected route with a risk summary, flagged areas and written steps (see `backend_schema.md`).

# App Flow — ROUTIQ

**Platform:** web only (confirmed) — responsive, but not building a separate mobile app or native experience.

---

## 1. Screen Inventory

**Reconciled to one core screen with states**, not a multi-screen inventory — `ui_ux_design_brief.md`'s actual model is a floating search card + slide-up panels over a single persistent map, not separate Home/Search and About screens. Restating it that way here so the two docs don't describe different navigation structures:

| Screen/State | Purpose | Primary data source (TRD ref) |
|---|---|---|
| Map (default state) | The only real screen — search card floating top, α presets floating bottom/side, map underneath | `GET /api/v1/pois/search` for the search card |
| Map + Route Results (state) | Same screen, populated — both routes overlaid on the risk choropleth | 3.2 (route-scoring endpoint), 1.5 (risk scores) |
| Incident Detail (slide-up panel over the map) | Shows the specific reported incidents behind a flagged locality/segment | 1.5 output, 2.3 |
| Route Comparison (panel within the same screen) | Side-by-side fastest vs. safety-weighted stats **including the safety differential**, not just distance/time | 3.2, route `risk_summary` |
| Framing Disclaimer (slide-up panel, not a separate screen) | States what the risk score is and isn't (PRD Section 11 commitment) | — |

Most of the complexity is state within this one screen, not separate pages — no page transitions to design.

---

## 2. Primary User Flow

```
[Map — Search card, floating]
   User types origin + destination — each keystroke queries
   GET /api/v1/pois/search, shows a real-POI autocomplete dropdown
   OR drops a pin / uses one-time location (non-tracking) —
   both resolve to real graph-snapped coordinates, neither is
   free-text-to-coordinate guessing
        ↓
[Loading state]
   Calls POST /api/v1/route with resolved coordinates + depart_at
   (defaults to now) — show a loading indicator, this is a live
   spatial-join + scoring call, not instant
        ↓
[Map + Route Results]
   Two routes render via a one-time reveal animation (line draws
   origin→destination, ~400–600ms) — not instant appearance, and
   not live/turn-by-turn tracking (see PRD non-goals)
   Fastest (default) vs. Safety-weighted
   Choropleth risk layer shown on map (2.1), confidence-tier texture
   α control: presets (Fastest / Balanced / Safest), not a raw
   slider — re-query only on selection, not continuously
        ↓
   ┌─────────────────────┬──────────────────────────┐
   ↓                                                 ↓
User picks a different α preset            User taps a high-risk
   ↓                                        locality or route segment
Re-query backend with new preset                     ↓
(3.2, per Section 4 contract)             [Incident Detail panel]
   ↓                                       Shows specific reported
Routes re-render                          incidents behind that score
                                           (1.5 output — not just
                                           a bare number, per TRD)
                                                     ↓
                                           User closes panel,
                                           returns to Map
```

---

## 3. Key Interaction Requirements (pulled from TRD, stated as flow-level requirements)

- **α is preset-based (Fastest / Balanced / Safest), not a raw continuous slider.** Every preset selection triggers a fresh backend call — per TRD Section 4's shared contract — but only on selection, not on drag, since a continuous slider firing a network round-trip on every pixel of movement would be far too chatty. Design a subtle loading affordance for the re-query, not a full-page spinner.
- **Time-of-day context is a `depart_at` timestamp**, defaulting to now, with a time-of-travel control (it changes the traffic estimate only; crime scores do not vary by time of day in version 1)
- **Incident transparency is reachable in ≤1 interaction from a flagged area** — TRD 2.3 treats this as a stated requirement, not optional polish, so the flow shouldn't bury it behind a menu.
- **Framing disclaimer needs a visible, low-friction touchpoint** — not necessarily a full separate screen every session, but should be reachable (e.g. a persistent small link/icon near the risk legend) given PRD Section 11's explicit commitment to avoid stigmatizing framing. A one-time onboarding modal alone isn't sufficient if the disclaimer needs to be checkable later.

---

## 4. Edge Cases and Empty/Error States (not yet designed — flagging so they don't get skipped)

| Case | Why it matters |
|---|---|
| No route found (disconnected graph, both points outside Chennai) | Road graph (TRD 1.7) coverage is Chennai-only per current scope — origin/destination outside that boundary needs explicit handling, not a silent failure |
| Locality with no crime data / insufficient data for a risk score | TRD's own risk list (Risk 5, official data undercounting) means some areas will have thin data — the UI needs a distinct state for "insufficient data," not silently rendering as "low risk," since those aren't the same claim |
| Backend/scoring latency or failure | The route-scoring call chains through NLP-derived data, spatial joins, and a model — more failure-prone than a typical map API call; needs a real error state, not just an infinite spinner |
| Extraction/geocoding gate not yet passed (development-time case) | If Lane 1's validation gate (TRD 1.3) hasn't cleared, the app may be running on synthetic/mocked risk data per TRD Section 5 — worth a dev-only banner or flag so nobody mistakes placeholder data for real scores during demos |
| Safest route identical to fastest route | Common at low α, or when a locality has no meaningful risk signal along the whole path — this should read as a confirmation ("this route is already the safer option"), not look like a bug or a missing second route |
| Origin equals destination | Reject before calling `/route` at all — no valid path to compute, and a same-point query would otherwise return a degenerate zero-length result |
| No POI search results for a typed query | Distinct empty-state message ("no matches — try a dropped pin instead") pointing the user at the fallback, not a blank dropdown |
| One-time "use my location" | A single location read at request time, not continuous tracking — needs its own permission prompt copy that's explicit this is one-time, so it doesn't read like the live-navigation feature the PRD explicitly excludes |

---

## 5. Explicitly Out of Scope for This Flow

Per PRD Section 4 (non-goals): no live SOS/alerts flow, no community rating submission flow. Don't design screens for these — they'd imply commitments the product doesn't currently make.
