# STOCKSENTRY landing page

The landing page (`/`) explains the problem and the product. The dashboard (`/overview` and the other app pages) does the actual work. `/demo` shows the interactive demonstration on its own.

## Routes

| Route | What it is |
|---|---|
| `/` | Landing page |
| `/demo` | Interactive demonstration only |
| `/overview`, `/inventory`, `/detection`, `/alerts`, `/reports`, `/settings` | The application dashboard (loaded on demand) |

## Sections

1. **Navigation**: sticky; Platform, How it works, Capabilities, Technology, and Open Dashboard. On phones, a menu button opens a full-width panel that closes on selection or Escape.
2. **Hero**: "Your inventory says it's there. Is it really?" with a live product preview built from the real dashboard components and the running app's data (marked "Synthetic demo data").
3. **The problem**: a 25 vs 0 comparison (system's full shelf vs the real, empty shelf), then the backroom branch: replenishment gap vs suspected phantom stock-out.
4. **How it works**: four steps, horizontal on desktop and vertical on phones, with a progress rail that fills on scroll.
5. **Capabilities**: seven real functions, each with its own visual (ledger, stock bar, findings list, live score breakdown, alert states, report columns). No identical card grid.
6. **Interactive demo**: four scenarios (Coffee 200g by default) plus editable counts and transactions. Every change calls `POST /api/analyse`, which runs the real engine and stores nothing.
7. **Technology**: the actual stack with one sentence each, plus honest limits (rules not ML, synthetic data, CSV only, no POS integration).
8. **Final call to action**: "Make inventory discrepancies visible." with Explore STOCKSENTRY and Open the demo.
9. **Footer**: product links, source code, project attribution (ZENITH 2K26, RT-01) and a synthetic-data notice.

## Design system

| Token | Value | Use |
|---|---|---|
| Charcoal | `#202923` | Dark sections, product frame, navigation rail |
| Warm background | `#F5F4F0` | Page background |
| Forest green | `#28634E` | Primary buttons, links, healthy stock |
| Muted sage | `#DDE8DF` | Tints, recommended-action panels, brand-mark rails |
| Amber | `#B77928` fill / `#93591A` text | Warnings (text uses the darker shade for 4.5:1 contrast) |
| Muted red | `#A94740` | Phantom stock-outs, unlocated units, critical counts |
| Neutral text | `#626860` | Secondary copy |

- **Display type:** Archivo (variable, set slightly wide at 108% with -0.02em tracking), used for headlines and key numbers. Its wide, sturdy shapes echo retail shelf labels.
- **Body type:** IBM Plex Sans; tabular figures for every quantity.
- **Signature motif:** the dashed outline for stock that is on record but not located. It appears in the brand mark, the shelf illustration, the stock bar and the demo.
- **Structure:** dividers and rules group content instead of a card around everything. Radii are kept to 4–6px.
- **Contrast:** every text and background pair was measured at 4.5:1 or higher.

## Interactions

| Interaction | Behaviour |
|---|---|
| Hero entrance | One GSAP timeline: copy, then the product preview, then its rows |
| Shelf emptying | Scrubbed to scroll: the shelf's products vanish and the count runs 25 → 0 while the system stays at 25 |
| Workflow rail | Fills left to right (desktop) or top to bottom (phones) as the steps scroll past |
| Section reveals | Short fade and rise on first view (adapted React Bits AnimatedContent) |
| Smooth scrolling | Lenis, including in-page anchor links |
| Demo | Scenario selector, ± steppers (44px targets), editable transactions, live engine result, animated score, "Why this result" disclosure, reset |
| Mobile menu | Opens and closes with button or Escape; closes after choosing a link |

With **reduced motion** turned on in the operating system, Lenis is not started, no element animates, and the shelf shows its final empty state.

## Libraries actually used

| Library | Used for | Notes |
|---|---|---|
| GSAP 3.15 + ScrollTrigger | All landing motion | Registered once in `src/landing/motion.ts` |
| @gsap/react 2.1 (`useGSAP`) | Lifecycle | Every timeline and ScrollTrigger is reverted on unmount |
| Lenis 1.3 | Smooth scrolling | Driven by GSAP's ticker (one clock); destroyed when you leave the landing page |
| React Bits | `AnimatedContent`, adapted as `src/landing/Reveal.tsx` | MIT + Commons Clause, attribution in the file. No other components used; most are decorative effects (cursors, glitch text, particles) the brief rules out |
| Vanta | Not used | Needs three.js (about 600 KB) for a decorative background behind text; the page does not need it |

## Performance

- Dashboard pages are lazy-loaded, so visitors to `/` do not download the charting library (about 106 KB gzipped).
- GSAP and Lenis are in their own cached chunk (about 34 KB gzipped).
- No images, video or WebGL. Fonts are self-hosted WOFF2.

## Tested

In a real browser (Chrome) at 1440, 1024 and 390px:

- No horizontal overflow and no console errors or warnings.
- All nav anchors land just below the sticky bar, with and without Lenis.
- No content is left hidden after scrolling.
- Every call-to-action and footer link reaches the right page.
- The demo returns the engine's result for each scenario and for edited values.
- Tab order follows the visual order, with visible focus.
- The dashboard's own end-to-end test still passes, and all 65 backend tests pass.
