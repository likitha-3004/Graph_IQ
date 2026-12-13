# GraphIQ frontend

Every analytical number on screen comes from a backend response. When a request fails, the
view says so (loading, empty, unavailable, invalid request, session expired, computation
failure); there is no demo or fallback data anywhere in the dashboard.

## Run

```bash
npm install            # adds the test tooling listed in package.json
npm run sync:api       # regenerate API types + runtime schemas from ../backend/openapi.json
npm run dev            # http://localhost:3000 (backend on 127.0.0.1:8000)
npm test               # vitest
npm run typecheck && npm run lint
```

Environment (`.env.local`, template in `.env.example`):

| Variable | Meaning |
|---|---|
| `NEXT_PUBLIC_API_URL` | Backend base URL. If empty, requests go to the same origin and `next.config.ts` rewrites `/api/*`, `/health` and `/ready` to the backend. |
| `BACKEND_INTERNAL_URL` | Build-time proxy target for those rewrites. Default `http://127.0.0.1:8000`; the Docker image is built with `http://backend:8000`. |
| `NEXT_OUTPUT` | `standalone` produces the self-contained server used by the Dockerfile. Leave unset for `next start`. |
| `NEXT_PUBLIC_INR_PER_USD` | Optional INR per 1 USD. Without it every amount is in INR and the currency toggle is not shown; there is no built-in rate. |

Docker: `docker compose up -d --build` from the repository root builds this app with the `Dockerfile` here (Next.js standalone, non-root, port 3000). See `backend/docs/DEPLOYMENT.md`.

Auth (API 6.3.0): sign-up asks for an email; the password rules (8–72 bytes, a letter and a digit, no username) are checked in `AuthScreen.passwordProblem()` before submitting and again by the API. A 403 maps to the `forbidden` error kind ("Not allowed"), for example a disabled account.

Tests: `npm test` runs the Vitest + Testing Library suite (counts in `docs/FRONTEND_REPORT.md`). Their fixtures are real backend captures, so they test the UI only, not backend correctness.

End-to-end scripts, run against a running backend and a production build (`npm run build && npm start`), each cross-checking every number the UI shows against a direct API call:
- `BASE_URL=http://127.0.0.1:3000 CHROME_PATH=<chrome> npm run e2e`: the 17-step journey in `e2e/journey.mjs`.
- `node e2e/pages.mjs`: the redesigned pages (Explorer filters, Propagation, marginal gain, Analytics bins, community deep link, Reports CSV, sidebar persistence, sign-out).
- `node e2e/a11y.mjs`: responsive (390 px) and accessibility checks.
- `node e2e/walkthrough.mjs`: the 15-step delivery walkthrough (dashboard statistics, rankings with search and sorting, communities, campaigns, persistence, per-user isolation, save-as-campaign and confirmed delete).
- `node e2e/load-timing.mjs <url>`: measures initial load.

Results are in `backend/docs/TEST_REPORT.md` and `FINAL_REPORT.md` at the repository root.

Navigation: thirteen pages in four groups (General, Intelligence, Optimization, Management), each with its own hash route (`#/overview`, `#/explorer?q=…`, `#/topology?community=3`, `#/propagation?seeds=a,b`). The full page list, what each one calls, and what the backend cannot provide are in `docs/FRONTEND_REPORT.md`.

Design system: colour tokens in `app/globals.source.css` (`bg`, `sidebar`, `card`, `elevated`, `line`, `accent`, `sky`, `violet`, `fg`, `fg-2`, `muted`, `success`, `warning`, `danger`), Inter and JetBrains Mono, the component kit in `app/components/ui/kit.tsx`, lazily loaded recharts wrappers in `app/components/charts/`, and lucide icons (no icon font).

Feedback and accessibility: toasts (`ui/Toast.tsx`) and dialogs (`ui/Dialog.tsx`), no `alert()`; visible `:focus-visible` outlines, labelled icon buttons, explanatory tooltips on technical metrics, table captions and `aria-sort`, and `prefers-reduced-motion` support.

Session fix: clicking "Launch Studio" while a stored token is still being verified now waits for the check and goes to the dashboard. Before, it landed on the sign-in screen despite a valid token.

## Structure

```
app/
  page.tsx                     session (stored token → /api/auth/me), deep links, global 401 → sign-in
  lib/
    http.ts, validate.ts       one fetch wrapper; every response validated against the OpenAPI schemas
    api-schema.ts, api-schemas.json   generated (npm run sync:api)
    api.ts                     typed endpoint functions
    router.ts                  hash routes
    csv.ts                     CSV export of API data
    useApi.ts, useCompareJob.ts, workspace.tsx, campaign.ts, format.ts
  components/
    DashboardView.tsx          shell: grouped collapsible sidebar, top bar, routes
    pages/                     Overview, Topology, Explorer, NetworkAnalytics, Communities, Propagation, Reports, Settings
    OptimizerEngineView.tsx    Budget Optimizer
    OverviewLedger.tsx         Algorithm Comparison
    MonteCarloPanel.tsx        Monte Carlo Simulation
    NLPScorerView.tsx          Campaign Relevance
    CampaignsView.tsx          Campaigns
    CreatorProfile.tsx         influencer profile (Explorer drawer)
    NetworkTopology/           graph canvas, controls, panels, data hook
    optimization/              campaign form, comparison table
    charts/                    recharts wrappers (lazy)
    ui/                        kit, Dialog, Toast, StatePanel
tests/                         Vitest + Testing Library; fixtures are captured backend responses
e2e/                           journey, walkthrough, pages, a11y, load-timing (playwright-core)
```

## Decisions worth knowing

- **Lock** is a real constraint. Locked creators are sent as `locked_seed_ids`; the backend adds
  them first, charges them to the budget and optimizes the rest (all seven algorithms).
- **Winner rule.** The ledger names a leader only if every algorithm was evaluated with the same
  simulations, seed, dataset and probability model. Equal spreads are reported as a tie, and a
  leader whose 95% interval overlaps another algorithm's says so.
- **Roles** by row index are gone; the table shows niche, community, PageRank, influence score,
  marginal gain, selection ratio, order and the optimizer's own selection reason.
- **Graph sampling** uses the backend's best-first expansion from the top hubs along the most
  probable edges, so the view contains connected relationships. Ego expansion merges real
  neighbourhoods; edges are never drawn by the layout.
- **Monte Carlo** shows an empty state until an optimization exists. The histogram uses the
  backend's sample of the first 50 trial sizes and is labelled that way.
- **Landing page** claims that were not true (99.4% optimal, 5.84× reach, GNN forecasting,
  SOC2, sub-20 ms) were replaced with accurate statements in the same layout.
