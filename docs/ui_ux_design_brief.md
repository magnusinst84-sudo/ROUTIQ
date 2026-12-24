> **v2 update (December 2026).** Tiers are now `well_supported`, `limited`, `insufficient_data` (derived from confidence; the official-statistics tier is deferred). Presets are Fastest / Balanced / Safest. The time-of-travel control changes the traffic estimate only; crime scores do not vary by time of day in version 1. Style constants live in one shared file used by both map and legend. See `planning/ROUTIQ_Master_Build_Order.md`.

# UI/UX Design Brief — ROUTIQ

## 0. Direction Statement

ROUTIQ is not a lifestyle map app and not a crime-alert app — it's a wayfinding utility that happens to carry sensitive data. The design should borrow from municipal signage and transit wayfinding (clear, legible, built to be scanned quickly, not lingered on) rather than from consumer map apps' softer, decorative style. This is a deliberate choice against the more common AI-default directions (warm cream + serif editorial look; near-black + neon accent; broadsheet/newspaper layout) — none of those fit a tool whose core promise is calm, non-alarmist clarity under PRD Section 11's explicit framing commitment. Signage language also gives natural justification for restraint: real wayfinding systems don't over-decorate, because decoration competes with legibility, which is exactly the discipline this app needs.

---

## 1. Color Palette

| Token | Hex | Role |
|---|---|---|
| `ink` | `#1C232E` | Primary text, map chrome, UI base — a soft near-navy, not pure black, so it reads as considered rather than stark |
| `paper` | `#EDEFEC` | Background — cool, muted stone-grey-green, deliberately not warm cream (avoids the templated editorial look) |
| `route-blue` | `#2F6FA7` | Primary route line (fastest path), neutral wayfinding blue — signage-standard, no safety connotation attached |
| `caution-amber` | `#C98A3B` | Higher-risk locality/segment indicator — **verified contrast issue: `caution-amber` on `paper` measures ~2.5:1, below the 3:1 non-text contrast guideline. Add a darker border/stroke around amber-filled areas rather than relying on the fill color alone to read against the background.** | Chosen over red specifically — amber reads as "pay attention" without the alarm-siren connotation red carries; ties directly to the non-stigmatizing framing requirement |
| `calm-teal` | `#3E7C74` | Lower-risk indicator, safety-weighted route line — **verified: `route-blue` and `calm-teal` have very close luminance, hard to distinguish for colorblind users. Since teal also doubles as the "low risk" color, this risks visually implying the safety-weighted route is guaranteed safe. Distinguish the two route lines with solid-vs-dashed styling plus text labels, not color alone.** | Muted, not a bright "all-clear green" — avoids implying false certainty |
| `data-grey` | `#6B7280` | Secondary text, captions, timestamps, incident metadata |

Explicitly avoided: saturated red for high-risk (reads as alarm/danger-siren, works against the "inform not stigmatize" commitment), and `#D97757`-family terracotta (a recognizable AI-generated-design tell, not a deliberate choice for this brief).

---

## 2. Typography

| Role | Typeface | Why |
|---|---|---|
| Display / headings | **General Sans** (geometric, confident, slightly architectural) | Reads like signage lettering — authoritative without being decorative |
| Body / UI text | **Inter** | High legibility at small sizes, which matters more here than personality — this is a utility read quickly, not a personality showcase. **Add Noto Sans Tamil as a fallback** — OSM place names and user-typed search queries will include Tamil script, and Inter alone won't render it. |
| Data / numeric (route distance, ETA, confidence %, timestamps) | **IBM Plex Mono** | Monospacing keeps numbers scannable and visually distinct from prose — a person should be able to glance at a stat without parsing a sentence around it |

**Font hosting note:** General Sans is distributed via Fontshare, not Google Fonts — self-host the font files rather than assuming a Google Fonts CDN link will work for it.

Type scale should stay restrained: 3–4 sizes total for most screens (display heading, body, caption/data). This is a low-decoration interface — the type system's job is hierarchy and speed of scanning, not personality display.

---

## 3. Layout Concept

**"The map is the interface"** — not a separate app shell with a map embedded in it. UI elements (search, route toggle, preset control (Fastest / Balanced / Safest), incident panel) behave as overlays on the map itself, card-based and floating, rather than fixed chrome around a map viewport. This mirrors how physical wayfinding signage sits *in* the environment it describes, not beside it.

```
┌─────────────────────────────────────┐
│  [Search card, floating top —        │
│   autocomplete dropdown of real      │
│   POIs on keystroke, per             │
│   map-rendering-guide.md; no blank   │
│   coordinate entry]                  │
│                                       │
│         ░░░░  MAP  ░░░░              │
│      (choropleth risk layer          │
│       + route lines rendered         │
│       directly on the map)           │
│                                       │
│  [Route toggle + preset control (Fastest / Balanced / Safest),           │
│   floating bottom or side]           │
└─────────────────────────────────────┘
```

Incident detail and the framing disclaimer open as slide-up panels over the map, not full-screen navigations — keeps the user oriented to the map at all times rather than losing spatial context on a page transition (consistent with the App Flow doc's note that this product's complexity lives in state, not pages).

---

## 4. Signature Element — Confidence-Tier Texture

The one deliberately distinctive visual device: **risk-area fill uses texture, not just color, to encode confidence.**

- **Solid fill** (`caution-amber` / `calm-teal`) — tier `well_supported`: enough precisely located reported incidents behind the score.
- **Hatched/diagonal-line fill** — tier `limited`: some evidence, but few events or coarse (neighbourhood-level) locations.
- **Outlined only, no fill** — tier `insufficient_data`: not enough evidence for a score. A test asserts this tier can never render with a fill.

This isn't decoration — it's the direct visual expression of a real distinction this project has repeatedly flagged as easy to collapse by accident: an area with *no data* must never look identical to an area confirmed *low-risk*, because those are different claims and conflating them was already identified as a design risk in the App Flow doc (Section 4, "insufficient data" vs. "low risk"). The texture system makes that distinction impossible to accidentally erase in implementation, because it's structural to the design system, not a color choice someone can quietly simplify away under deadline pressure.

---

## 5. Interaction & Motion

- **Route reveal (on query results loading):** the route line draws itself from origin to destination (progressive stroke reveal, ~400–600ms, ease-out) rather than appearing instantly. This is the one deliberate "moment" in the interaction design — one-time per query result, not a persistent animation. **Explicitly not live/turn-by-turn navigation** — no moving position marker, no GPS tracking, no continuous recalculation. That's a different feature with its own scope (location permissions, live recalculation against the routing engine) and isn't part of this build; if it's ever wanted, it needs its own PRD entry and risk section, not a quiet addition here.
- Route re-render (on α change) should use a brief, subtle transition (150–200ms ease) on the route line — communicates "this updated" without a jarring redraw, since α adjustment is expected to be a frequent interaction per the App Flow doc.
- No decorative animation elsewhere — a wayfinding tool earns trust through restraint. Avoid page-load flourishes, parallax, or ambient motion; every animation should communicate a state change, not personality.
- Respect `prefers-reduced-motion` throughout.

---

## 6. Content Voice (brief notes, full copy is a separate task)

- Active voice, plain terms: "3 incidents reported here in the last 30 days," not "This area has elevated risk indicators."
- No apologetic or alarmed tone in empty/error states — state what happened and what to do, per the App Flow doc's error-state requirements (backend failure, no route found, insufficient data).
- The framing disclaimer (PRD Section 11) should be written in plain language, not legal/hedging language — it needs to be actually read, not skipped as boilerplate.

---

## 7. What This Explicitly Is Not

- Not a consumer lifestyle map app (no playful illustration, no rounded-friendly mascot-style UI) — the subject matter doesn't support a friendly tone without undermining its own credibility.
- Not an alarm/crime-tracker aesthetic (no red-heavy, siren-style visual language) — directly contradicts the product's stated non-stigmatizing framing commitment.
- Not maximalist or trend-driven — every visual choice above is justified by a real product requirement already established in the PRD/TRD/App Flow docs, not by current design trends.
