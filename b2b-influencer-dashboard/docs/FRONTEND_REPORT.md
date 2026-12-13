# GraphIQ frontend — redesign report

**Date:** 10 December 2026. **Stack:** Next.js 16 (single page, hash routes), React 19, Tailwind CSS 4 tokens, recharts and lucide-react (both already dependencies, previously unused). **API:** 6.3.0, with additive changes only (section 3).

Every figure on screen comes from an API response. Where the backend has no data for something the brief asks for, the page says so in a "Not available" panel; nothing is simulated or estimated in the browser.

## 1. Pages and features

| Group | Page (route) | What it does | Backend |
|---|---|---|---|
| General | **Overview** (`#/overview`) | Eight KPI cards with explanatory tooltips; quick actions; top influencers (chart and table); industry mix; community size distribution; connectivity; latest optimization; recent campaign activity | `/dashboard/summary`, `/graph/stats`, `/campaigns`, session workspace |
| | **Network Topology** (`#/topology`) | Force-directed graph: zoom, pan, drag, select, hover card, incoming/outgoing/both highlighting, filters by community, industry and minimum influence score, node size and colour selectors, labels toggle, search, reset view, fullscreen, edge CSV. `?community=` and `?node=` deep links | `/graph/sample`, `/graph/community/{id}`, `/graph/ego/{id}`, `/graph/neighbors`, `/graph/edges`, `/analytics/nodes/{id}` |
| | **Influencer Explorer** (`#/explorer`) | Search, sort by column, order toggle, filters by industry, niche, community, minimum influence score, cost range and inactive accounts; paging; row selection across pages; export of the page or the selection; "simulate as seed set"; profile drawer with metrics, ranks and connected influencers | `/analytics/rankings` (all filters run on the backend), `/analytics/nodes/{id}`, `/graph/neighbors/{id}` |
| Intelligence | **Network Analytics** (`#/analytics`) | Nodes, edges, density, mean degree, reciprocity, components, edge probability; in- and out-degree histograms (the backend's own bins); top 200 by PageRank, betweenness, closeness, degree centrality or out-strength (rank curve and table); how each metric was computed; creators per niche | `/graph/stats`, `/analytics/summary`, `/analytics/rankings` |
| | **Community Detection** (`#/communities`) | Count, modularity, largest community, algorithm (Louvain with its resolution, weighting and seed, read from the backend); size chart; size bands; filterable statistics table; per-community composition, edges and top influencers; links to the topology and the Explorer | `/analytics/communities[/{id}]`, `/analytics/summary`, `/analytics/rankings?community_id=` |
| | **Influence Propagation** (`#/propagation`) | Seed-set builder: search, top N by any metric, latest optimizer result, or rows passed in from the Explorer (`?seeds=`). Monte Carlo spread on exactly those seeds; marginal gain of one more creator; a one-hop exposure graph labelled as network structure, not a simulated trace; read-only propagation model | `/evaluate/monte-carlo`, `/evaluate/marginal-gain`, `/graph/ego/{id}?direction=out`, `/engine/info`, `/analytics/rankings` |
| | **Campaign Relevance** (`#/relevance`) | Brief (name, description, audience, industries, niche, keywords); server-side top-N, threshold and inactive filters; relevance chart; per-creator explanation; capability status for keyword, semantic and sentiment scoring; CSV | `/nlp/capabilities`, `/nlp/score-relevance` |
| Optimization | **Budget Optimizer** (`#/optimizer`) | Budget, industry, niche, maximum influencers, inactive accounts, algorithm (grouped by "approximation guarantee" and "heuristic", each with an accurate note), per-algorithm options, locked creators. Results: eight KPIs, budget-allocation donut, marginal gain per selection and its running total, selected-influencer table with the backend's selection reason; CSV; save as campaign; Monte Carlo | `/optimize/{algorithm}`, `/campaigns` |
| | **Algorithm Comparison** (`#/comparison`) | Choose two or more algorithms; one comparison job; charts for spread with 95% interval, cost against spread, execution time and selected-influencer overlap; ranked table; failed optimizers listed separately | `/optimize/compare/jobs`, `/jobs/{id}` |
| | **Monte Carlo Simulation** (`#/monte-carlo`) | Any seed set from this session; number of simulations; random seed; mean, standard deviation, interval, minimum, maximum, share of the network; spread histogram and convergence of the returned trials; side-by-side comparison of up to eight seed sets with identical settings | `/evaluate/monte-carlo` |
| Management | **Campaigns** (`#/campaigns`) | Create, list, view, edit (new dialog), change budget and algorithm, optimize, simulate, score relevance, background comparison, choose the portfolio run, delete with confirmation | `/campaigns…` |
| | **Reports** (`#/reports`) | CSV downloads built from API responses: network analytics, all influencers (every page), communities, latest optimization, latest comparison, campaigns. Reports with no data yet are disabled with the reason | as listed per report |
| | **Settings** (`#/settings`) | Account, display currency (only when a USD rate is configured), dataset and fingerprint, simulation engine; for administrators, enabling and disabling accounts after a confirmation | `/auth/me`, `/dataset/metadata`, `/engine/info`, `/health`, `/admin/users…` |

**Application shell:**
- Sidebar: grouped and collapsible (the choice is remembered). When collapsed it shows icons with tooltips.
- Mobile: the sidebar becomes a drawer.
- Top bar: breadcrumb, influencer search (opens the Explorer), dataset badge with live status, and an account menu with Settings and Sign out.
- Notifications: none, because there is nothing behind them.
- Dataset selector: none, because the server loads one dataset.

**Routing:** every page has a URL. Reloading inside the app or opening a shared link returns to that page once the session is verified (before, it went to the landing page).

**Authentication:** separate sign-in and registration views, each linking to the other. Both have show/hide password, validation and loading states. Sign-in is by username, because the API does not accept e-mail logins. Registration asks for a username where the brief asks for a name, since the API has no name field. All requests go to the real `/api/auth/*` endpoints. Expired sessions and 401 responses return to sign-in.

**Design system:**
- Colour tokens in `app/globals.source.css`, taken from the brief's palette (`bg`, `sidebar`, `card`, `elevated`, `line`, `accent`, `sky`, `violet`, `fg`, `fg-2`, `muted`, `success`, `warning`, `danger`). The older token names map onto the same palette, so the landing page follows the theme too.
- Fonts: Inter and JetBrains Mono.
- Component kit: `ui/kit.tsx`.
- Charts: lazily loaded, so recharts downloads only when a chart is on screen.

## 2. Components created or modified

**Created:**
- `components/pages/` (8 pages)
- `CreatorProfile.tsx`
- `ui/kit.tsx` (Card, PageHeader, Button, IconButton, Badge, InfoTip, Kpi, Skeleton, Unavailable, Field, Tabs, Drawer, MetricList, metric explanations)
- `charts/Charts.tsx`, `charts/index.tsx`, `charts/palette.ts`
- `lib/router.ts`, `lib/csv.ts`
- tests: `tests/frontend.test.tsx`, `tests/stubs/ChartsStub.tsx`
- E2E: `e2e/pages.mjs`

**Rewritten:**
- `DashboardView.tsx` (shell)
- `AuthScreen.tsx` (view)
- `MonteCarloPanel.tsx`
- `OverviewLedger.tsx` (Algorithm Comparison)
- the main view of `OptimizerEngineView.tsx`
- the view of `NLPScorerView.tsx`
- `ui/StatePanel.tsx`

**Modified:**
- `CampaignsView.tsx` (edit dialog, styles)
- `NetworkTopology/*` (controls, canvas frame, hover card, filters, fullscreen, lucide icons)
- `optimization/*`
- `ui/Dialog.tsx`, `ui/Toast.tsx` (lucide icons)
- `LandingPage.tsx` (icons, tint)
- `page.tsx` (deep links)
- `layout.tsx` (fonts; the icon font is removed)
- `lib/api.ts` (marginal gain, analytics summary, admin, new filters, ego direction)
- `globals.source.css` (tokens)
- the WarpField background (no longer animates under reduced motion)

**Removed:** `DashboardHome.tsx`, `InfluencerAnalyticsView.tsx`, `CommunitiesView.tsx`. Their pages replace them.

## 3. APIs integrated

Newly used by the UI:
- `/api/v1/analytics/summary`
- `/api/v1/engine/info`
- `/api/v1/evaluate/marginal-gain`
- `/api/v1/graph/ego/{id}?direction=out`
- `/api/v1/graph/neighbors/{id}` (profile drawer)
- `/api/admin/users`, `/api/admin/users/{u}/disable|enable`
- `PATCH /api/v1/campaigns/{id}` for details
- `algorithms` on the comparison job

Already in use: everything listed in section 1.

Backend changes (additive; no calculation changed), each covered by `backend/tests/test_ui_contracts.py`:
1. **Rankings filters.** `min_cost`, `max_cost` (stored `cost_quote`, INR) and `min_influence_score` (stored score) are applied before paging and echoed in `filters`. 422 if `min_cost` is greater than `max_cost` or the score is outside 0–1.
2. **Typed models with unchanged JSON**, so the frontend reads them without casts:
   - `DegreeStats` for `GraphStatsResponse.in_degree` and `out_degree`
   - `PagerankMethod`, `BetweennessInfo`, `ClosenessMethod` and `LouvainMethod` for `AnalyticsSummaryResponse`
   - `ProbabilityModelInfo` for the probability model in engine, Monte Carlo and evaluation responses

## 4. Features not implemented because the backend does not support them

| Brief item | State in the UI |
|---|---|
| Network growth chart, comparison with a previous period | Omitted: the dataset has no history. The Overview says so |
| Average influence score KPI, influence-score distribution | Omitted: the backend returns neither. The Explorer filters by score, and the Overview shows the top scores |
| Average clustering coefficient, diameter | "Not available" panels on Network Analytics |
| Propagation timeline, activation stages, list of activated influencers | "Not available": the simulation returns aggregate statistics only. The one-hop graph shows structure and edge probabilities, and is labelled that way |
| Configurable propagation probability and maximum steps | Shown read-only: probabilities are stored per edge; cascades run until no new activation |
| GraphSAGE and Temporal GNN-LSTM optimizers | Not offered. The legacy endpoints run the heuristic pre-filter and growth-and-recency heuristic, which are listed under their real names, with a note |
| Sentiment and semantic similarity | Shown with the backend's capability status and its reason (unavailable for this dataset) |
| PDF reports | "Not available"; CSV only |
| Notifications, dataset selector, profile or password editing, layout choices other than force-directed | Not shown (no endpoint, or one dataset per server). Settings explains this |
| Login by e-mail, a "name" field | Username is used, as the API requires |

## 5. Interactions tested

**Component tests** (Vitest, backend fixtures; `tests/frontend.test.tsx`, 32 tests, plus 83 in the other files):
- **Shell:** navigation groups and order, the active item, breadcrumb, collapse and persistence, hash deep links and hash changes, the reload deep link, global search, user menu (Escape, Sign out), no inert controls.
- **Overview:** KPIs, top influencers, quick actions.
- **Explorer:** cost and score filters with range validation, row selection, export, simulate, profile drawer with neighbours, URL parameters.
- **Network Analytics:** backend bins, centrality tabs, unavailable panels, methodology.
- **Communities:** algorithm name, topology and Explorer links, size filter.
- **Propagation:** URL seeds, the exact seeds sent, validation, marginal gain, structure label.
- **Comparison:** algorithm subset, at least two required, charts, overlap, failures.
- **Optimizer:** heuristic labelling, no GNN models, charts.
- **Reports:** CSV content, disabled states, escaping.
- **Settings:** admin confirm and cancel, hidden for non-admins.
- **Campaigns:** edit validation and PATCH body, delete confirmation.
- **Primitives:** Dialog (focus trap, Escape, backdrop, busy) and toasts.
- **Source rules:** no `alert`/`confirm`/`prompt`, no API casts, no `Math.random`, no legacy palette, no fabricated claims.

**End to end** (real backend and production build, each value checked against a direct API call):
- **Journey (17 steps):** register, log in, Overview KPIs, topology (zoom, wheel, pan), search, details, BLII, CELF, comparison, Monte Carlo on the exact seeds, interval, NLP, the Overview updating.
- **Walkthrough (15 steps):** Overview statistics, Explorer search and degree sort, communities, campaign create, budget, optimize, compare, simulate, relevance, persistence after a fresh sign-in, per-user isolation, save-as-campaign, Escape keeps it, confirmed delete removes it.
- **Pages (10 steps):** Explorer cost and score filters, selection to Propagation (the exact seeds sent; the result equals a direct call), marginal gain, Analytics histogram bars equal the backend bins, community to topology deep link, Reports CSV equals the API, sidebar persistence across a reload, Sign out revokes the token, no console errors.
- **Responsive and accessibility (21 checks):**
  - no horizontal overflow at 390 px on the landing page and all 13 pages
  - the mobile drawer lists all 13 destinations
  - no running animation under reduced motion
  - no console errors
  - a visible focus outline on every tabbed control
  - Enter opens a focused section
  - every button on every page has an accessible name

## 6. Results

| Check | Result |
|---|---|
| TypeScript (`tsc --noEmit`) | 0 errors |
| ESLint | 0 errors, 1 warning (Next's app-router false positive about the Google Fonts `<link>`) |
| Production build | Compiled; routes `/` and `/_not-found` |
| Vitest | 115 / 115 passed in 7 files |
| Backend pytest | 595 / 595 passed (Backend API 225, Dataset 62, Graph analytics 35, Multi-user and jobs 24, NLP 37, Optimization 87, Performance 8, Propagation 62, Regression 10, Security 45); `test_ui_contracts.py` now 15 tests |
| E2E journey / walkthrough / pages / responsive-a11y | 17/17 · 15/15 · 10/10 · 21/21 |

## 7. Remaining limitations

- Two casts remain, neither on API data: the force-graph library's link objects in `ForceGraphCanvas.tsx`, and the generated JSON-schema import in `validate.ts`.
- The "Download all influencers" report makes about 23 sequential requests (page size 200). It shows progress and can be cancelled. A bulk export endpoint would make it a single request.
- Monte Carlo seed-set comparison runs the sets one after another, about 1–3 s each.
- Chart axes use the browser's number formatting. Long niche names are shortened to 24 characters on horizontal bar charts; the tooltip shows the full name.
- Fonts load from Google Fonts. Offline, the system sans-serif and monospace fonts are used. Icons are bundled SVGs, so they render offline.
