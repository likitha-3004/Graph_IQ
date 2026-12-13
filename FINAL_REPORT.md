# GraphIQ — Final Project Report

**B2B Influencer Intelligence and Budget-Constrained Influence Optimization**

| | |
|---|---|
| Repository | https://github.com/likitha-3004/GraphIQ |
| Report date | 10 December 2026 |
| API version | 6.3.0 |
| Dataset version | `2.0.0+8695079e134d` (synthetic, 4,500 creators, 18,009 directed edges) |
| Baseline | Git commit `27f048c` (17 November 2026) and the GraphIQ Codebase Audit of 8 December 2026 |
| Evidence | `backend/benchmarks/results/*.json`, `backend/docs/TEST_REPORT.md`, `b2b-influencer-dashboard/docs/FRONTEND_REPORT.md` |

> **Read this first.** GraphIQ runs on a **synthetic** dataset. Every spread, ranking and
> optimization result in this report is a property of the Independent Cascade (IC) model on
> generated data. None of it is a measurement of real creators or real campaigns. There is no
> ground truth for influence outcomes, so **prediction accuracy is not reported anywhere in this
> document**. Section 14 sets out what was measured instead.

---

## Contents

1. Project overview
2. Problem statement
3. Previous implementation and its limitations
4. Changes made to the previous implementation
5. Final system architecture
6. Dataset description and preprocessing
7. Mathematical and algorithmic methodology
8. Proposed problem-solving approach
9. Proposed optimization formulation
10. Backend implementation
11. Frontend implementation
12. Difference from existing approaches and previous research
13. Experimental results and performance evaluation
14. Accuracy and improvement analysis
15. Testing and validation
16. Limitations and future scope
17. Conclusion
18. References

Appendix A lists the final status of every project objective and every original audit issue.

---

## 1. Project overview

| | |
|---|---|
| **Title** | GraphIQ — B2B Influencer Intelligence and Optimization Platform |
| **Category** | Applied network science and combinatorial optimization; full-stack decision-support system |
| **Problem domain** | B2B influencer (creator) marketing: choosing which industry creators to fund for a campaign |

**Motivation.** B2B buyers rely on trusted, expert voices inside professional networks, such as
LinkedIn creators, newsletter authors and podcast hosts in SaaS, FinTech, AI or cybersecurity.
Marketing teams usually shortlist those creators by follower count or engagement rate. These
numbers describe one account in isolation. They say nothing about how creators are connected,
whose audiences overlap, or how far a message travels once it leaves the first creator.

**Problem statement.** Given a directed network of B2B creators, a cost for each creator and a
campaign budget, select the set of creators whose combined campaign reaches the largest expected
number of distinct creators in the network, without exceeding the budget.

**Primary objective.** Maximize expected unique influence spread σ(S) under a budget constraint,
using one mathematically sound spread estimator for every algorithm.

**Secondary objectives**

- Build a valid, reproducible B2B interaction graph.
- Compute centrality metrics and community structure.
- Compare several optimization strategies fairly.
- Validate portfolios by Monte Carlo simulation.
- Score campaign relevance from the B2B taxonomy.
- Provide multi-user campaign management and an interactive dashboard.

**Scope.** Synthetic data generation and validation, graph analytics, IC propagation, seven
optimizers, Monte Carlo evaluation, keyword and taxonomy relevance, a FastAPI backend with
authentication and SQLite persistence, a Next.js dashboard, and Docker Compose configuration.
**Out of scope:** real creator data, trained machine-learning models, and live campaign
measurement (see Section 16).

**Target users.** B2B marketing and partnerships teams, agencies, and researchers or students
studying influence maximization.

**Practical applications.** Shortlisting creators under a budget. Comparing selection strategies
before committing spend. Seeing which communities a portfolio covers. Testing the sensitivity of
a plan with Monte Carlo simulation.

**Why this is a graph optimization problem.** The value of funding a creator depends on who else
is funded. Two creators whose followers overlap reach many of the same people, so their combined
reach is less than the sum of their individual reaches. A creator with modest followers who sits
between two industry clusters can carry a message further than a larger but isolated account.
Expected reach is therefore a **set function** σ(S) on the network, not a sum of per-creator
scores. Choosing S under a budget is the budgeted influence maximization problem, which is NP-hard
[1].

---

## 2. Problem statement

Ranking creators by conventional metrics fails in predictable ways:

| Conventional approach | Why it falls short |
|---|---|
| **Follower-count ranking** | Ignores whether followers are in the target industry, whether they act on content, and whether the creator's audience overlaps with others already selected. On this dataset the follower count's rank correlation with model-based single-seed spread is only 0.70, and it shares 35 of the top 50 creators (Section 13.5). |
| **Engagement-only ranking** | High engagement rates are typical of small accounts. Here engagement correlates **negatively** with single-seed spread (ρ = −0.27), and none of the 50 highest-engagement creators are among the top 50 by spread. |
| **Audience overlap** | Overlap makes reach sub-additive. Summing per-creator reach double-counts shared audiences; only a portfolio-level estimate counts each reached creator once. |
| **Network structure** | Influence travels along relationships. Bridges between communities and creators followed by other influential creators matter, and local counts do not capture either. |
| **Propagation** | A campaign's effect includes second- and third-hop activations, and these are probabilistic. |
| **Budget constraint** | Creators cost different amounts, so the best portfolio is not the top-k list. It trades marginal reach against cost. |
| **Community structure** | Concentrating spend in one cluster saturates it. Spreading spend across communities may or may not increase reach; this has to be measured rather than assumed. |
| **Cost efficiency** | Reach per rupee, not reach alone, is what a budget-bound team needs. |

Graph-based intelligence addresses each of these. Centrality describes structural position,
community detection describes clusters, and an IC model with Monte Carlo estimation gives
portfolio-level expected reach. A budgeted submodular optimizer then selects creators by marginal
reach per rupee.

---

## 3. Previous implementation and its limitations

The baseline is commit `27f048c` and the GraphIQ Codebase Audit (8 December 2026). The original
data and code are preserved unchanged in `backend/data/legacy/` (checksums in `SHA256SUMS`;
default credentials in `main_v1.py` are redacted). Measured values below come from
`python dataset.py compare-legacy --calibration` and `benchmarks/evaluate_final.py`.

### 3.1 Dataset and graph

| Defect | Evidence (original dataset) |
|---|---|
| **Incorrect graph direction.** Every edge ran from a lower to a higher user id, so the graph was a DAG. | 100% of 17,984 edges low → high id; `is_dag = True`; 4,500 strongly connected components of size 1. |
| **Degree artifact** | 4,495 of 4,500 nodes had in-degree exactly 4 (standard deviation 0.107). Out-degree reached 261 for `user_0`. |
| **No reciprocal relationships** | Reciprocity 0.0. |
| **Unrealistic edge probabilities.** The `weight` column was random and independent of the interaction attributes. | `weight` uniform on 0.1–0.9 (mean 0.50). Spearman correlation with interaction frequency 0.0117, last interaction 0.0005, audience overlap 0.0020, sentiment 0.0032. |
| **Runaway cascades.** A consequence of the DAG plus p ≈ 0.5. | One seed (`user_0`) activated on average 4,052.5 of 4,500 creators (90.1%) in 200 IC runs. Ten random seeds activated 17.3. |
| **Inadequate cost variation.** A ₹5,000 floor made the budget constraint nearly meaningless. | 83.7% of creators cost exactly ₹5,000 (median and both quartiles ₹5,000). |
| **Overwritten B2B niche attributes.** B2B niches had been replaced by consumer-platform labels. | 5 niche values: "General Social Media Influencer" (1,822), "TikTok Influencer" (909), "Instagram Creator" (878), "YouTube Content Creator" (462), "Cross-Platform Creator" (429). |
| **Random sentiment column** | The original generator filled `sentiment` with random values. |

### 3.2 Algorithms

| Defect | Evidence |
|---|---|
| **Incorrect influence-spread objective.** `_eval_spread(S)` summed `weight × (1 − 0.5·overlap)` over every edge whose **target is not a seed**. This is not IC spread. Adding a seed can only remove terms, so every marginal gain is ≤ 0. | `backend/data/legacy/main_v1.py`, lines 347–365. |
| **Double overlap discount** | Every edge was multiplied by (1 − 0.5·overlap), although overlap redundancy is already handled when the cascade counts each node once. |
| **"CELF++" was partial CELF** | A lazy-greedy loop over the incorrect objective, with no CELF++ previous-best cache and no best-singleton correction. |
| **BLII used one-hop out-weight, not marginal spread** | F(u) = Σ weight·(1 − 0.5·overlap) over out-edges, updated locally. |
| **"GraphSAGE + CELF++" had no neural network** | Score = 0.35·PageRank + 0.30·followers + 0.20·engagement + 0.15·in-degree, followed by the same incorrect CELF loop. |
| **"Temporal GNN-LSTM" had no model** | followers × engagement × growth × recency factor, no snapshots, recurrence or message passing. |
| **Community allocation defect** | Each community budget was raised to its cheapest member's cost, which defeated proportional allocation. Members were ranked by followers × engagement per cost. |
| **Algorithm comparison by follower totals** | `/optimize/compare` reported `total_estimated_audience_reach` = the sum of seed followers. The dashboard ranked algorithms by it. |
| **PageRank on the stored direction** | Rank flowed to followers rather than to the creators they follow. Spearman ρ with single-seed spread was 0.384. |
| **Unreproducible community detection** | `community_louvain.best_partition` was called without a seed, so partitions could change between runs. |
| **Misleading Monte Carlo output** | The unseeded global `random` module made repeated identical calls differ. The "95% CI" was actually the 2.5th–97.5th percentile of individual trials, and `spread_multiplier` (mean spread ÷ seed count) was meaningless. |
| **Slow evaluation** | The CELF first pass took about 22.7 s in the audit (re-measured at 18.8–20.6 s), because thousands of full-graph Python edge sums were run. |

### 3.3 Backend, persistence, security and frontend

| Defect | Evidence |
|---|---|
| **Incomplete API contracts** | 16 routes in a single 1,111-line `main.py`, untyped dict responses and inconsistent field names. Unknown seed ids were silently dropped. |
| **Authentication and persistence** | Users were kept in a process-local dictionary and `users.json`. With several Uvicorn workers, each worker saw different users. A default admin was seeded from hard-coded defaults. |
| **Secrets in the repository** | Default JWT secret and admin password defaults in `main.py`, a Neo4j password in `docker-compose.yml`, and a committed `users.json` containing a password hash. |
| **Database synchronization** | Docker Compose started Neo4j and `import_neo4j.py` loaded it, but the API never queried Neo4j. The CSV files were the real source of truth. |
| **Hard-coded frontend values** | Hard-coded seed ids and influencer rankings. Monte Carlo results drawn at random from 3,800–4,400. Random NLP scores. Fixed ₹84/USD conversion. Hard-coded admin login in the topology view (a 2,251-line component). The dashboard claimed "99.4% mathematically optimal reach". |
| **Documentation mismatch** | Earlier documents described 70,258 profiles and 458,513 interactions, DBLP data, Celery/Kafka pipelines, GraphSAGE and an LSTM. None of these existed in the code. |

---

## 4. Changes made to the previous implementation

Only changes that exist in the final repository are listed.

| Component | Previous implementation | Final implementation | Improvement |
|---|---|---|---|
| **Dataset** | Three generator scripts in one file; B2B niches overwritten; random `weight`; no validation | `graphiq_data` package: deterministic generator (seed 42), schema 2.0, 40 validation checks and statistics, SHA-256 fingerprint, `python dataset.py generate / validate / stats / compare-legacy` | Reproducible, validated at startup and versioned; every cache keyed by fingerprint |
| **Graph** | DAG, all edges low → high id, in-degree 4 for 4,495 nodes, no reciprocity | Attention model with homophily (industry, niche, platform), documented direction (target follows source), reciprocity 26.2%, 70 isolated creators kept | Realistic directed structure: 49.2% of edges low → high id, largest SCC 3,446 nodes |
| **Probability** | Random 0.1–0.9, unrelated to interactions (ρ ≈ 0.01) | p(u,v) = 0.01 + 0.09·sigmoid(z), z a weighted sum of frequency, response rate, collaborations, duration and recency; recomputed and checked at validation | Probability is a pure, documented function of interaction attributes; range 0.0156–0.0950 |
| **Cost** | 83.7% at ₹5,000 | Platform base rate × followers^0.75 × engagement^0.5 × industry multiplier × noise; ₹500 safety floor (1.07% of creators) | Budget constraint is meaningful: median ₹5,783, IQR ₹2,903–₹11,356 |
| **Influence spread** | `_eval_spread` edge sum (not IC; non-positive gains) | One engine (`graphiq_engine`): IC with live-edge worlds, common random numbers, exact enumeration for tests, 95% CIs | Single source of truth for every optimizer and evaluator; monotone and submodular on fixed worlds |
| **BLII** | One-hop out-weight per cost | Cost-benefit greedy on unified IC marginal gains with exact local updates; labelled **heuristic** | Uses true marginal gain; on small graphs mean optimality gap 3.1% vs 8.7% (Section 14.3) |
| **Greedy** | Not present | Budgeted best-of greedy: cost-benefit, unit-cost and best singleton; reference implementation | Carries the ½(1 − 1/e) guarantee for the budgeted problem |
| **CELF** | Lazy loop on the wrong objective | CELF on the IC objective, priority queue of stale upper bounds, best-of rule | Identical selections to greedy with 26× fewer gain evaluations |
| **CELF++** | Mislabelled partial CELF | Goyal et al. previous-best cache (mg1, prev_best, mg2, flag), budget-aware | Real CELF++; identical selections to greedy (tested) |
| **Community** | Budget raised to cheapest member; follower-based ranking; unseeded Louvain | Seeded Louvain (seed 42) shared with the dashboard, feasible proportional allocation, CELF inside each community on one global coverage state, global IC evaluation | No double counting across communities; reproducible |
| **"GraphSAGE"** | Hand-weighted score labelled as a neural network | Renamed **Heuristic Pre-filter + CELF** (top 30% shortlist by a documented score, then CELF) | No false ML claim |
| **"Temporal GNN-LSTM"** | Hand-weighted score labelled as a temporal model | Renamed **Growth and Recency Heuristic** | No false ML claim |
| **Analytics** | PageRank on the stored direction; unseeded Louvain; placeholder costs in the topology | `graphiq_analytics`: degree, reversed weighted PageRank, weighted (−ln p) and hop betweenness (k = 200, seeded), Wasserman–Faust out-closeness, seeded Louvain with modularity, normalized heuristic influence score with contributions; on-disk metrics cache | ρ with single-seed spread: PageRank 0.384 → 0.955; startup 10.5–12.9 s → 2.05–2.22 s on later starts |
| **Monte Carlo** | Unseeded, capped at 500, percentile interval labelled as CI, `spread_multiplier` | Seeded, reproducible, standard error and 95% CI of the mean, separate trial-percentile interval, dataset hash and model in every response | CI coverage 93.7% of 600 checks against an independent reference (Section 14.2) |
| **NLP** | Substring keyword match + random sentiment + engagement boost | Taxonomy and keyword relevance with phrase matching, generic-term guards and an explanation per score; semantic and sentiment scores reported as **unavailable** | No invented scores; traceable arithmetic |
| **Backend** | One `main.py`, 16 routes, untyped responses | Layered FastAPI (config → Pydantic v2 models → services → routes); 57 operations on 53 paths; JSON error contract; committed OpenAPI; background jobs with retries and cancellation | Typed, documented, contract-tested |
| **Frontend** | Hard-coded and random values; follower-based leaderboard; 2,251-line topology component | Next.js 16 / React 19 dashboard with 13 routed pages; typed client generated from OpenAPI; runtime response validation; "Not available" panels instead of fake data | Every number on screen comes from the API |
| **Database** | In-memory dict + `users.json`; Neo4j started but never queried | SQLite (WAL, schema migrations v1–v3): users, revoked tokens, jobs, campaigns, campaign runs; Neo4j removed | Consistent across workers; persistent per-user campaigns |
| **Security** | Default secrets; default admin; secrets committed | Mandatory validated `SECRET_KEY`; bcrypt (cost 12); JWT claim validation and revocation; no default admin; owner-scoped campaigns (404 for other users); security headers | Hardened in code. Git **history** still contains the old credentials (Section 16) |
| **Deployment** | Compose with an unused Neo4j | Compose with backend, frontend and an optional Redis profile; non-root images; health and readiness probes; data volume | Simpler; `docker compose up` not yet executed end to end (Section 16) |

---

## 5. Final system architecture

```mermaid
flowchart LR
    U["Browser"] --> FE["Next.js 16 / React 19 dashboard<br/>(port 3000)"]
    FE -- "same-origin proxy<br/>/api/*, /health, /ready" --> API

    subgraph API["FastAPI backend (Uvicorn, N workers, port 8000)"]
        R["Routes<br/>auth · admin · dataset · graph · analytics ·<br/>optimize · evaluate · nlp · campaigns · jobs"]
        S["Services"]
        R --> S
        S --> DS["graphiq_data<br/>CSV → validation → fingerprint → NetworkX DiGraph"]
        S --> EN["graphiq_engine<br/>Independent Cascade, live-edge worlds,<br/>Monte Carlo, marginal gain"]
        S --> AN["graphiq_analytics<br/>degree · PageRank · betweenness ·<br/>closeness · Louvain · influence score"]
        S --> OP["graphiq_opt<br/>greedy · CELF · CELF++ · BLII ·<br/>community · pre-filter+CELF · growth/recency"]
        S --> NLP["graphiq_nlp<br/>taxonomy + keyword relevance"]
        S --> JOB["Background job pool<br/>(per worker)"]
        AN --> EN
        OP --> EN
        OP --> AN
    end

    DS --- CSV[("b2b_nodes.csv<br/>b2b_edges.csv<br/>dataset_metadata.json")]
    S --- DB[("SQLite (WAL)<br/>users · revoked tokens · jobs ·<br/>campaigns · campaign runs")]
    AN --- MC[("Metrics cache<br/>(on disk, keyed by fingerprint)")]
    EN -. "optional" .- RD[("Redis<br/>spread cache")]
```

**Data flow**

1. **Startup.** Each worker reads the CSVs, validates them (40 checks and statistics) and verifies the
   fingerprint. It then builds one read-only NetworkX `DiGraph` and compiles it into CSR arrays
   for the spread engine. Graph metrics are loaded from the on-disk cache or computed once under
   a cross-process lock. `/ready` turns true when this is done.
2. **Request path.** The browser calls only the Next.js server. The server forwards `/api/*`,
   `/health` and `/ready` to FastAPI. Every `/api/v1/*` route requires a bearer JWT. Routes
   validate input with Pydantic models and call services.
3. **Analytics and topology** read the shared `AnalyticsStore`.
4. **Optimization** builds an `OptContext` (eligibility, filters, locked seeds), selects seeds
   on 200 fixed optimizer worlds (seed 101), and re-evaluates the portfolio on 1,000 independent
   evaluation worlds (seed 2026). The response carries the audit trail and the 95% CI.
5. **Monte Carlo and marginal gain** call the same engine. Results can be cached in Redis under
   keys that include the engine version, dataset fingerprint, model hash, trial count, random
   seed and sorted seed ids.
6. **Campaigns, runs and jobs** are stored in SQLite and scoped to their owner. A seven-way
   comparison can run as a background job that any worker can report on.

**Components that are not part of the final architecture:** Neo4j (removed), Celery, Kafka or any
message broker, distributed processing, trained neural networks.

---

## 6. Dataset description and preprocessing

| Property | Value |
|---|---|
| Source | Generated by `backend/graphiq_data` from the distributions in `graphiq_data/config.py` |
| Status | **Synthetic.** Names are placeholders ("Synthetic Creator 0042"). Not real people, companies or relationships. |
| Nodes | 4,500 creators (4,271 active, 229 inactive) |
| Edges | 18,009 directed relationships |
| Industries | 7: SaaS & Cloud Computing; FinTech; Artificial Intelligence & Data; Cybersecurity; Digital Marketing & MarTech; HR Tech & Future of Work; Supply Chain & Logistics Tech |
| Niches | 19 B2B niches, each inside one industry (for example Payments, Generative AI, Cloud Security, Demand Generation) |
| Platforms | LinkedIn, X (Twitter), YouTube, Newsletter, Podcast (separate from niche) |
| Cost | `cost_quote` in INR, the authoritative selection cost: mean ₹9,292, median ₹5,783, max ₹158,483 |
| Reciprocity / isolated | 26.2% / 70 creators |
| Communities | 108 Louvain communities, modularity 0.464 (70 are the isolated creators) |
| `dblp_v14.json` | A 20 GB DBLP paper dump in the project folder. **Not used**: nothing in it links to a creator. |

**Node attributes:** `influencer_id`, `influencer_name`, `industry`, `niche`, `platform`,
`followers`, `engagement_rate`, `growth_percentage` (negative values kept), `activity_reach`,
`post_count`, `years_active`, `cost_quote` and `account_active`. There is no sentiment column,
because no text exists to support one.

**Edge attributes:** `source`, `target`, `interaction_frequency`, `interaction_count`,
`collaboration_count`, `response_rate`, `relationship_duration`, `relationship_type`,
`last_interaction`, `audience_overlap` and `influence_probability`.

**Edge direction.** `source → target` means the target follows and engages with the source.
Influence and IC activation travel from source to target.

**Generation and preprocessing**

- **Graph construction.** Each creator follows k ~ Poisson(3.6) others (scaled down if
  inactive). Sources are chosen with probability ∝ followers^0.9 × homophily multipliers.
  Reverse edges are added with a probability that grows with industry match and audience-size
  similarity. A latent tie strength generates all interaction attributes, so they are mutually
  consistent.
- **Edge weight (probability).** Five features are computed from interaction attributes:
  f_freq, f_resp, f_collab, f_dur and f_rec. The score is
  z = −3.0 + 2.0·f_freq + 1.5·f_resp + 1.0·f_collab + 0.5·f_dur + 1.5·f_rec, and
  p = 0.01 + 0.09·sigmoid(z). **The 0.01–0.10 range is a modelling assumption.** It is not
  calibrated against observed cascades, because none exist.
- **Cleaning and validation** (`graphiq_data.validate_dataset`, run at generation, at API
  startup and on demand). The checks cover:
  - schemas and missing values;
  - duplicate nodes and edges;
  - unknown edge endpoints and self-loops;
  - numeric ranges, boolean flags and positive costs;
  - a cost-floor share of at most 5%;
  - taxonomy consistency (each niche inside its industry; platform never used as a niche);
  - probabilities in [0, 1] and equal to the model;
  - no id-order artifact (10–90% of edges low → high);
  - not an artificial DAG.

  The API refuses to start on a failure unless `STRICT_DATA_VALIDATION=false`.
- **Missing values** are a validation failure, not imputed. Duplicates and invalid ids fail
  validation instead of being silently dropped.
- **Versioning.** `fingerprint = sha256(schema, canonical config, node CSV, edge CSV)`, with CRLF
  normalized to LF. `dataset_version = 2.0.0+<first 12 hex characters>`. The fingerprint versions
  every cache.
- **Reproducibility.** The same configuration and pinned NumPy/pandas versions give
  byte-identical CSVs (tested). The original schema-1 data is kept in `backend/data/legacy/`
  for comparison, and the API refuses it.

---

## 7. Mathematical and algorithmic methodology

Notation: G = (V, E) is directed with n = |V| and m = |E|. p(u,v) is the activation probability
of edge u → v, and S ⊆ V is a seed set. All implementations are in `backend/graphiq_*` and are
tested against NetworkX, hand-calculated values or the independent reference in
`backend/tests/reference_ic.py`.

### A. Degree centrality
- **Purpose:** local connectivity.
- **Definition:** in-degree, out-degree and C_D(v) = (deg_in + deg_out)/(n − 1), plus weighted
  in- and out-strength Σ p.
- **Complexity:** O(n + m).
- **Use:** rankings and influence-score input. Out-degree (number of followers inside the
  network) is the best single structural predictor of model spread here (ρ = 0.958).
- **Limitation:** ignores everything beyond one hop.

### B. PageRank [6]
- **Definition:** PR(v) = (1 − α)/n + α Σ_u PR(u)·w(u,v)/Σ_x w(u,x), with α = 0.85,
  tol = 1e-10 and at most 500 iterations.
- **Direction:** computed on the **reversed** graph weighted by p, so rank flows from a follower
  to the creator it follows (endorsement direction). Dangling nodes redistribute uniformly.
- **Complexity:** O(m) per iteration.
- **Use:** rankings, influence score and the pre-filter score.
- **Limitation:** a stationary-walk measure, not a cascade model.

### C. Betweenness centrality [7]
- **Definition:** C_B(v) = Σ_{s≠v≠t} σ_st(v)/σ_st, normalized by (n − 1)(n − 2).
- **Variants:** weighted (distance −ln p, so the most probable path is the shortest) and
  unweighted (hops). Computed with Brandes' algorithm, O(nm + n² log n) weighted.
- **Sampling:** on the full graph, k = 200 sampled sources with seed 42, so values are estimates.
  Exact values are verified on fixtures.
- **Use:** rankings and influence score (weight 0.3).
- **Limitation:** sampled at full scale; assumes shortest-path routing.

### D. Closeness centrality [8]
- **Definition:** out-closeness with the Wasserman–Faust correction,
  C(v) = (r/s)·(r/(n − 1)), where r is the number of creators reachable from v and s is the sum
  of their distances.
- **Variants:** hops and −ln p distance. Equal to `nx.closeness_centrality(G.reverse(), wf_improved=True)`.
- **Complexity:** O(n·(n + m)) for hops.
- **Limitation:** distances say nothing about probabilities of the whole cascade.

### E. Louvain community detection [9]
- **Purpose:** greedy multilevel modularity maximization,
  Q = (1/2m) Σ_ij [A_ij − k_i k_j/2m] δ(c_i, c_j).
- **Implementation:** python-louvain on the undirected projection with weight p(u,v) + p(v,u),
  **seed 42** and resolution 1.0. Ids are relabelled by size.
- **Result:** 108 communities, Q = 0.464.
- **Use:** community view and the community-aware optimizer (the same partition object).
- **Limitation:** a heuristic with a known resolution limit; communities are structural, not
  semantic.

### F. Influence score (heuristic)
- **Definition:** score(v) = Σ_m w_m · minmax(metric_m(v)). Default: 0.5·PageRank +
  0.3·betweenness + 0.2·out-degree.
- **Configuration:** weights must be non-negative and sum to 1 (422 otherwise). Each node returns
  the raw values, normalized values and contributions.
- **Labelled** "heuristic centrality score (not propagation spread)".
- **Validation:** ρ with single-seed IC spread is 0.950. This is internal model consistency; no
  outcome data exists to validate it against.

### G. Independent Cascade [1, 10]
- **Model:** seeds are active at t = 0. Each node activated at step t gets one chance to activate
  each inactive out-neighbour v, succeeding with p_eff(u,v). The process stops when no new node
  activates.
- **Objective:** σ(S) = E[number of distinct active nodes at the end], **seeds included**.
- **Effective probability:** p_eff(u,v) = clip(p(u,v) × overlap_factor, 0, 1). The default
  overlap factor is 1 (no discount), because redundancy between seeds is already handled when
  each node is counted once. An opt-in linear overlap model exists for experiments.
- **Properties [1]:** IC is equivalent to the live-edge model, and σ is monotone and submodular.
  Exact σ is #P-hard, so it is estimated.
- **Implementation:** a literal frontier simulator (for reference) and exact enumeration of all
  live-edge outcomes for small test graphs.

### H. Monte Carlo simulation
- **Estimator:** sample R live-edge worlds (each edge live with probability p_eff) and average
  |Reach_w(S)| over the worlds.
- **Reported:** mean, sample standard deviation, standard error, 95% CI = mean ± 1.96·sd/√R
  (clipped to [|S|, n]), trial percentiles, min, max, trial count, random seed, dataset hash and
  probability model.
- **Common random numbers:** all seed sets evaluated with the same (R, seed) see the same worlds.
  On fixed worlds σ̂ is an average of coverage functions, so it is **exactly** monotone and
  submodular. Marginal gains are therefore never negative and lazy evaluation is exact.
- **Speed:** worlds are propagated through a source-indexed CSR, frontier by frontier.
- **API:** 10–500 simulations per request (default 500).
- **Limitation:** sampling error ∝ 1/√R (measured in Section 14.2).

### I. BLII — Budget-aware Local Iterative Influence
- **Rule:** cost-benefit greedy. Repeatedly pick the eligible, affordable creator with the
  largest Δ(v | S)/cost(v), where Δ(v | S) = σ̂(S ∪ {v}) − σ̂(S).
- **Local update:** after each pick, only candidates whose live-edge reach touches newly covered
  nodes are recomputed. This update is exact.
- **Classification: heuristic.** Cost-benefit greedy alone has no constant-factor guarantee: it
  can miss a single expensive high-value creator (shown by a test fixture).
- **Use:** default `POST /api/v1/optimize`.

### J. Greedy optimization [1, 2, 3]
- **Procedure (budgeted best-of greedy):** run (a) cost-benefit greedy, (b) unit-cost greedy and
  (c) the best affordable single creator, then keep the best of the three.
- **Guarantee:** for a monotone submodular objective under a knapsack constraint this carries a
  ½(1 − 1/e) ≈ 0.316 guarantee [2, 3]. Unit-cost greedy under a cardinality constraint carries
  1 − 1/e [2].
- **Cost:** re-evaluates every candidate at every step, O(k·n) gain evaluations.
- **Use:** reference implementation that CELF and CELF++ must match.

### K. CELF [3]
- **Idea:** lazy forward selection. Cached gains are upper bounds because of submodularity, so
  only the top of a max-heap is re-evaluated until it is fresh. Applied inside the same best-of
  procedure.
- **Guarantee:** identical selections to greedy, so the same guarantee.
- **Measured:** 12,722 gain evaluations vs 336,909 for plain greedy at ₹50,000 (26× fewer).

### L. CELF++ [4]
- **Idea:** CELF plus a previous-best cache. Each candidate stores mg1 = Δ(u | S),
  prev_best, mg2 = Δ(u | S ∪ {prev_best}) and a flag. If prev_best becomes the next seed,
  mg1 = mg2 without re-simulation.
- **Budget-aware:** ranked by gain per INR or by gain.
- **Guarantee:** identical selections to greedy (tested).
- **Measured:** slower than CELF here (0.95 s vs 0.34 s). Cascades are short, so the extra mg2
  evaluation costs more than it saves. This is consistent with benchmarking findings that CELF++
  is often not faster than CELF [12] (see the response by Lu et al. [13]).

### M. Community-aware optimization
- **Partition:** the seeded Louvain partition (E).
- **Budget allocation:** B_k = B·w_k/Σw, with w_k the community size or the sum of its members'
  singleton gains. A community whose share is below its cheapest eligible member's cost gets 0
  and its share is redistributed, until every funded community is feasible.
- **Selection:** CELF runs inside each community on **one shared global coverage state**, so a
  creator reachable from two communities is counted once. Optional caps limit seeds or budget
  share per community, and leftover budget can be reallocated. The final portfolio is evaluated
  globally.
- **Classification: heuristic** (no guarantee).
- **Related to:** community-based greedy [11].

### N. Heuristic Pre-filter + CELF (replaces "GraphSAGE + CELF++")
- **Score:** 0.40·one-hop reach (Σ p_eff out) + 0.30·reverse PageRank + 0.15·log followers +
  0.15·engagement, each min-max normalized.
- **Selection:** keep the top 30% of candidates (at least 10), then run best-of CELF.
- **Classification: heuristic.** The CELF bound holds only within the shortlist.
- **Not GraphSAGE.** GraphSAGE [14] is an inductive neural model trained on labelled data. No
  model, no PyTorch and no labels exist, so the deprecated route `/optimize/graphsage-celf` runs
  this heuristic and says so.

### O. Growth and Recency Heuristic (replaces "Temporal GNN-LSTM")
- **Score:** 0.40·growth % (negatives kept) + 0.30·outgoing recency (mean exp(−days/30)) +
  0.30·one-hop reach. The budget is filled by score per INR.
- **Classification: heuristic.** It predicts nothing: the data has one `last_interaction` value
  per edge and no time-stamped snapshots, so no temporal model can be trained or validated.

### P. NLP relevance scoring
- **Normalization:** NFKC, lower case, "&" → "and", tokenization, plural folding and stop-word
  removal.
- **Matching:** longest-phrase matching against `graphiq_nlp/vocabulary.json`, whole tokens only.
  Match strengths: niche name or alias 1.00, niche synonym 0.85, industry 0.70, partial overlap
  0.40 × overlap, sibling niche 0.50.
- **Guards:** 56 generic terms (creator, influencer, campaign, b2b, …) are ignored.
- **Score:** keyword_relevance = Σ_c w_c·component_c, with components keywords 0.35, niche filter
  0.35, industry filter 0.15 and campaign text 0.15, renormalized over the components supplied.
- **Unavailable components:** semantic similarity and sentiment are always `null`, because the
  dataset contains no creator or interaction text.
- **Ties:** creators in the same niche score the same; ties are broken by the configured
  `tie_break` (default: single-seed expected spread), which never changes a score.

---

## 8. Proposed problem-solving approach

| Step | GraphIQ implementation | Mathematical link to the next step |
|---|---|---|
| 1. Collect creator and interaction information | Synthetic generator; schema 2.0 CSVs | Interaction attributes → features f_* |
| 2. Construct the B2B interaction network | Validated directed graph; target follows source | Edges carry p(u,v) = g(f_*) |
| 3. Calculate structural influence metrics | Degree, PageRank (reversed), betweenness, closeness, influence score | Descriptive context and the pre-filter score; not the objective |
| 4. Detect communities | Seeded Louvain, modularity | Partition {C_k} for allocation and coverage diagnostics |
| 5. Model probabilistic propagation | IC with p_eff | Defines the random reachable set of S |
| 6. Estimate expected spread | Monte Carlo on live-edge worlds (common random numbers) | σ̂(S), monotone and submodular on fixed worlds |
| 7. Evaluate marginal gain | Δ(v \| S) = σ̂(S ∪ {v}) − σ̂(S) ≥ 0 | Input to greedy selection; ratio Δ/cost(v) |
| 8. Select creators under a budget | Greedy, CELF, CELF++ (guaranteed); BLII, community, pre-filter, growth/recency (heuristic) | Feasible S with Σ cost ≤ B |
| 9. Compare strategies | One methodology: same worlds, seed, budget, filters and model; ranked by σ̂ | Comparable spreads with CIs |
| 10. Evaluate the portfolio | 1,000 independent evaluation worlds; Monte Carlo endpoint | Unbiased estimate, not inflated by selection |
| 11. Present results | Dashboard pages read only API responses | Audit trail: spread before/after, gain, ratio, budget |

Selecting on one set of worlds and reporting on independent worlds avoids the optimistic bias
of reporting the maximum of noisy estimates.

---

## 9. Proposed optimization formulation

**Budgeted influence maximization**

```
maximize    σ(S)
subject to  Σ_{v∈S} cost(v) ≤ B
            S ⊆ Eligible(filters)        (active, valid positive cost ≤ B, niche/industry filters)
            optionally |S| ≤ k,  L ⊆ S   (locked seeds, paid from the budget)
            optionally per-community caps (community-aware optimizer only)
```

Here S is the selected creator set, and σ(S) is the expected number of distinct activated
creators, seeds included (Section 7G). cost(v) is `cost_quote` in INR, never rescaled, and B is
the campaign budget.

- **Seed selection.** Optimizers maximize σ̂ on 200 optimizer worlds (seed 101). The reported
  σ comes from 1,000 evaluation worlds (seed 2026) with a 95% CI.
- **Marginal gain.** Δ(v | S) = σ̂(S ∪ {v}) − σ̂(S). It is non-negative and diminishing on fixed
  worlds.
- **Cost-benefit ratio.** Δ(v | S)/cost(v), in expected activations per INR.
- **Audience overlap.** Handled by the portfolio objective: a creator already reached by S adds
  nothing again. No separate discount is applied, so overlap is not double counted.
- **Community representation.** Not part of the objective. The community-aware optimizer adds
  feasible budget allocation and optional caps as constraints, and is evaluated on the same
  global σ.
- **Budget feasibility.** Every optimizer checks Σ cost ≤ B (tested for all 7 optimizers at
  ₹5k–₹100k). Locked seeds that exceed the budget are rejected with 422.

**Exact vs approximation vs heuristic**

| Class | Methods | Statement |
|---|---|---|
| Exact | Exhaustive search with exact σ (enumeration of all live-edge outcomes) | Used **only in tests and benchmarks** on graphs of about 7 nodes. Infeasible at scale (NP-hard, #P-hard σ). |
| Approximation (w.r.t. the optimum of σ̂) | Greedy, CELF, CELF++ | ≥ ½(1 − 1/e)·OPT for the budgeted problem; with respect to the true σ, up to Monte Carlo error [1–3] |
| Heuristic | BLII, community-aware, pre-filter + CELF, growth & recency | No guarantee; optimality gaps are measured, not bounded (Section 14.3) |

**Important property of this objective on this data.** Edge probabilities lie in
0.016–0.095, with about 4 out-edges per creator, so cascades are short: σ(S) ≈ |S| plus a few
extra activations. Under a seed-inclusive objective each seed contributes about 1, so the
optimizers prefer **many low-cost creators**. At ₹50,000, CELF selects 91 creators with
σ = 97.14, which is about 6.1 expected activations beyond the seeds themselves. Sections 13 and
16 discuss what this means.

---

## 10. Backend implementation

| Aspect | Implementation |
|---|---|
| Framework | FastAPI 0.115.5 on Uvicorn 0.32.1; Pydantic 2.10.1; Python 3.10–3.13 (Docker image: 3.11) |
| Graph / numerics | NetworkX 3.4.2, NumPy 2.1.3, SciPy 1.14.1, pandas 2.2.3, python-louvain 0.16 |
| Auth | python-jose (HS256 JWT), bcrypt 5.0.0 (cost 12), OAuth2 password form login |
| Structure | `config.py` (settings, validated at startup) → `models/` (requests, responses) → `services/` (business logic) → `routes/` (HTTP) |
| Packages | `graphiq_data` (dataset), `graphiq_engine` (IC engine), `graphiq_analytics` (metrics), `graphiq_opt` (optimizers), `graphiq_nlp` (relevance), `database/` (SQLite repositories), `utils/` (cache, logging, JSON safety) |
| Error contract | JSON `{"detail": …}`. Status codes: 401 not authenticated (with `WWW-Authenticate`); 403 disabled account or admin-only; 404 unknown or not owned; 409 duplicate; 422 invalid input (input is never echoed); 500 generic (traceback only in the log); 503 graph not loaded, store unavailable or optimizer saturated |
| Validation | Pydantic models with `extra="forbid"`, bounds on budgets, seed lists, simulation counts and query sizes; filters and locked seeds are validated before queuing jobs |
| Persistence | SQLite in WAL mode, `PRAGMA user_version` migrations (v3); one connection per operation; `BEGIN IMMEDIATE` for writes |
| Redis | Optional spread cache: bounded TTL, versioned keys, 1 s timeouts. Failures are logged and ignored; results never depend on Redis. |
| Background jobs | Thread pool per worker, state in SQLite; owner-only; cancellable; idempotent retries; a restarting worker fails only jobs whose owning process is gone |
| Concurrency | `MAX_CONCURRENT_OPTIMIZATIONS` per worker; requests wait up to `OPTIMIZATION_QUEUE_TIMEOUT_S`, then get 503 |
| Logging | Structured application logging; secrets never logged |
| OpenAPI | `backend/openapi.json` (exported by `scripts/export_openapi.py`), live at `/docs`. A test fails if the committed spec differs from the app. |

### 10.1 API reference

All `/api/v1/*` routes and `/api/auth/me|logout` require `Authorization: Bearer <token>`.
Common errors on protected routes: 401, 403 and 503; routes with input add 422; routes with an
id add 404. Full schemas are in `backend/openapi.json` and `backend/docs/API.md`.

**System**

| Method | Path | Purpose | Notes |
|---|---|---|---|
| GET | `/health` | Liveness, version, graph loaded, uptime | Public |
| GET | `/ready` | Readiness: dataset, validation, metrics cache, database; 503 until ready | Public |
| GET | `/api/v1/engine/info` | Engine version, probability model and hash, worlds, cache statistics | |
| GET | `/api/v1/dataset/metadata` | Version, fingerprint, seed, generation time, calibration | |
| GET | `/api/v1/dataset/validation` | Full validation report | |
| GET | `/api/v1/graph/stats` | Nodes, edges, density, reciprocity, degrees, components, probability and cost distributions | |
| GET | `/api/v1/niches` | Industry → niche taxonomy | |

**Authentication and administration**

| Method | Path | Request | Response |
|---|---|---|---|
| POST | `/api/auth/register` (alias `/signup`) | `{username 3–50, email, password 8–72 bytes, a letter and a digit, not containing the username}` | 201 `RegisterResponse`; 409 duplicate |
| POST | `/api/auth/login` | form `username`, `password` | `{access_token, token_type, username, expires_in_minutes}` |
| GET | `/api/auth/me` | — | `{username, email, role, …}` |
| POST | `/api/auth/logout` | — | Revokes the token |
| GET | `/api/admin/users` | — (admin) | User list |
| POST | `/api/admin/users/{username}/disable` · `/enable` | — (admin) | Updated user |

**Analytics and topology**

| Method | Path | Query / purpose |
|---|---|---|
| GET | `/api/v1/analytics/summary` | Methods, configuration, timings, modularity |
| GET | `/api/v1/analytics/rankings` | `rank_by` (influence_score, pagerank, betweenness[_unweighted], closeness[_weighted], degree, out/in_degree, weighted_degree, in_strength, expected_spread), `order`, `page`, `page_size ≤ 200`, `active_only`, `industry`, `niche`, `community_id`, `score_weights`, `search`, `min_cost`, `max_cost`, `min_influence_score` |
| GET | `/api/v1/analytics/nodes/{node_id}` | Full metrics, contributions and σ({v}); optional `score_weights` |
| GET | `/api/v1/analytics/communities` · `/{community_id}` | Grounded community metadata (size, edges, top industries/niches/platforms) |
| GET | `/api/v1/graph/sample` | `max_nodes`, `hubs`, `rank_by`, `community_id`, `industry`, `niche`: subgraph of real edges grown from top hubs |
| GET | `/api/v1/graph/ego/{node_id}` | `radius 1–3`, `direction`, `max_nodes` |
| GET | `/api/v1/graph/community/{community_id}` | `max_nodes` |
| GET | `/api/v1/graph/neighbors/{node_id}` | `direction`, `page`, `page_size`; sorted by activation probability |
| GET | `/api/v1/graph/edges/{source}/{target}` | Edge attributes and p_eff |
| GET | `/api/v1/dashboard/summary` | `top`; network, community and analytics overview |

**Optimization and evaluation**

| Method | Path | Body | Response |
|---|---|---|---|
| POST | `/api/v1/optimize` (BLII) · `/greedy` · `/celf` · `/celf-plus-plus` · `/community` · `/prefilter-celf` · `/growth-recency` | `CampaignRequest`: `budget` (0 < B ≤ 1e8, default 50,000), `niche_filter`, `industry_filter`, `max_seeds`, `candidate_fraction` (0–1, default 0.3), `community_allocation` (size \| influence), `max_seeds_per_community`, `max_budget_share_per_community`, `reallocate_leftover`, `locked_seed_ids` (≤ 50), `active_only` | `OptimizationResponse`: algorithm, classification, guarantee, `selected_influencers` (audit rows), `seed_ids`, `total_cost`, `remaining_budget`, `expected_ic_spread`, `spread_percentage`, `cost_per_activated_node`, `marginal_gain_history`, `execution_time_ms`, `gain_evaluations`, `evaluation` (CI), `seed_followers_total` |
| POST | `/api/v1/optimize/graphsage-celf`, `/temporal-gnn` | Same | **Deprecated aliases** that run the renamed heuristics |
| POST | `/api/v1/optimize/compare` | `CampaignRequest` + `algorithms[]` | `ranking_by_expected_spread`, `methodology`, `results`, `failures` |
| POST | `/api/v1/optimize/compare/jobs` | Same | 202 `{job_id, status, status_url}` |
| GET / DELETE | `/api/v1/jobs/{job_id}` | — | Status with result, or cancel |
| GET | `/api/v1/jobs` | — | The caller's jobs |
| POST | `/api/v1/jobs/{job_id}/retry` | — | 202, new attempt |
| POST | `/api/v1/evaluate/monte-carlo` | `{seed_ids (≤ 1,000), num_simulations 10–500 (default 500), random_seed}` | `expected_spread`, `standard_deviation`, `standard_error`, `confidence_interval`, `trial_percentile_interval`, `min/max_spread`, `spread_percentage`, `simulation_count`, `random_seed`, `dataset_hash`, `probability_model`, `cascade_distribution`; 422 for unknown seed ids |
| POST | `/api/v1/evaluate/marginal-gain` | `{seed_ids, candidate_id, num_simulations, random_seed}` | `spread_without`, `spread_with`, `marginal_gain` |

**NLP**

| Method | Path | Body / response |
|---|---|---|
| GET | `/api/v1/nlp/capabilities` | Text audit: which text sources exist (none) and which scores are available |
| POST | `/api/v1/nlp/score-relevance` | `CampaignRelevanceRequest`: `campaign_name`, `campaign_description`, `target_audience`, `industries[]`, `niches[]`, `keywords[]`, `min_score`, `top_n ≤ 100`, `active_only`, `tie_break` → ranked `items` with `score_breakdown`, matched and unmatched keywords, explanation |
| POST | `/api/v1/nlp/campaign-ranking` | Same body; ranks by relevance × σ({v})/max σ |

**Campaigns** (owner-scoped; another user's id returns 404)

| Method | Path | Body |
|---|---|---|
| GET / POST | `/api/v1/campaigns` | Create: `name`, `budget`, `description`, filters, `max_seeds`, `active_only`, `locked_seed_ids`, `keywords ≤ 20`, `algorithm` |
| GET / PATCH / DELETE | `/api/v1/campaigns/{id}` | Partial update; delete cascades to runs |
| POST | `/api/v1/campaigns/{id}/optimize` · `/simulate` · `/relevance` | Saved runs (optional `algorithm`; `seed_ids`, `num_simulations`, `random_seed`) |
| POST | `/api/v1/campaigns/{id}/compare/jobs` | `algorithms[]` → 202 job linked to the campaign |
| PUT | `/api/v1/campaigns/{id}/portfolio` | `run_id` or `seed_ids` |
| GET | `/api/v1/campaigns/{id}/runs[?kind=]` · `/runs/{run_id}` | Run history |

In total there are 57 operations on 53 paths (counted from `openapi.json`).

---

## 11. Frontend implementation

| Aspect | Implementation |
|---|---|
| Framework | Next.js 16.4.5 (App Router, one page with hash routes such as `#/explorer?q=…`), React 19.3, TypeScript 5 (strict) |
| Styling | Tailwind CSS 4 with design tokens in `app/globals.source.css`, compiled by `scripts/build-css.js` |
| Palette | Background #0B1220, sidebar #111C2F, cards #172338, elevated #1C2B42, borders #263449. Accents teal #14B8A6, sky #38BDF8, violet #A78BFA. Text #F1F5F9 / #CBD5E1 / #94A3B8. Success #22C55E, warning #F59E0B, error #EF4444 |
| Visualization | recharts (lazy-loaded bar, scatter, donut and line charts), react-force-graph-2d (network canvas), lucide-react icons; Inter and JetBrains Mono fonts |
| API layer | `app/lib/http.ts` (one fetch wrapper, token handling, global 401 → sign-in); `app/lib/api.ts` (typed endpoint functions); types and runtime JSON schemas generated from `backend/openapi.json` by `npm run sync:api`; every response validated at runtime (`validate.ts`) |
| State | `useApi`/`useAction` hooks and a workspace context (last optimization, comparison, Monte Carlo, relevance, seed sets) |
| Components | Shell (`DashboardView`), page components in `components/pages/`, `ui/kit.tsx` (cards, buttons, badges, tooltips, skeletons, tabs, drawer, "Not available" panel), `ui/Dialog`, `ui/Toast`, `charts/`, `NetworkTopology/`, `optimization/` |

**Navigation (13 pages in 4 groups):**

| Group | Pages |
|---|---|
| General | Overview, Network Topology, Influencer Explorer |
| Intelligence | Network Analytics, Community Detection, Influence Propagation, Campaign Relevance |
| Optimization | Budget Optimizer, Algorithm Comparison, Monte Carlo Simulation |
| Management | Campaigns, Reports, Settings |

The sidebar collapses (state remembered) and shows tooltips when collapsed. Mobile uses a drawer.
The top bar has a breadcrumb, creator search and an account menu.

**Pages**

- **Authentication.** Sign-in and registration forms that call the real API. Client-side password
  rules match the server's. Errors are announced with `role=alert`.
- **Overview.** Creators, active creators, edges, communities, top influencers, industry and
  community charts, the latest optimization and recent campaigns.
- **Network Topology.** Force-directed canvas of real edges, with labels, highlight modes, an
  industry filter, a minimum-score filter, a hover card and fullscreen.
- **Influencer Explorer.** Search, filters (industry, niche, community, cost, score), sorting,
  multi-select, CSV export, and a profile drawer with neighbours. "Simulate as seed" opens
  Influence Propagation.
- **Network Analytics.** Statistics, degree histograms, centrality rankings and methodology
  notes.
- **Community Detection.** Community list and detail, with highlight in the topology view.
- **Influence Propagation.** Seed selection, Monte Carlo run, marginal gain of a candidate and
  the reach graph.
- **Budget Optimizer.** Algorithm selection with honest labels, summary metrics, allocation and
  progress charts, the audit-trail roster and save to campaign.
- **Algorithm Comparison.** Two or more algorithms, a comparison chart, an overlap matrix and a
  ranking **by expected spread**.
- **Monte Carlo Simulation.** Result with CI, a convergence chart and comparison of seed sets.
- **Campaign Relevance.** Labelled form, capabilities panel and result chart.
- **Campaigns.** List, edit (PATCH) and delete with confirmation.
- **Reports.** Six CSV exports of API data.
- **Settings.** Account, display, dataset and engine information, and admin user management with
  confirmation.

**Responsive and accessible.** No horizontal overflow at 390 px. Labelled icon buttons, visible
focus outlines, table captions with `aria-sort`, dialogs with focus restore, and
`prefers-reduced-motion` support.

**Removed:** demo presets, random Monte Carlo and NLP values, hard-coded seeds and rankings,
the fixed USD rate, the hard-coded admin login, the follower-based leaderboard, the "99.4%
optimal" claim, unused 3D scene components, and the monolithic topology view.

Where the backend has no data, a page shows a "Not available" panel rather than a value. This
applies to growth over time, period-on-period changes, the score distribution, clustering
coefficient and diameter, propagation timeline and stages, configurable propagation
probability, GraphSAGE and temporal models, PDF export, notifications, dataset switching and
profile editing.

---

## 12. Difference from existing approaches and previous research

### 12.1 Related work

| Approach | Original work | Problem | Method | Strengths | Limitations | How GraphIQ relates |
|---|---|---|---|---|---|---|
| **Diffusion models: IC and LT** | Goldenberg, Libai & Muller 2001 [10]; Granovetter 1978 [15]; formalized for optimization by Kempe, Kleinberg & Tardos 2003 [1] | How influence propagates in a network | Probabilistic edge activation (IC) or node thresholds (LT) | Simple; σ monotone and submodular under both | Parameters rarely observed; model, not ground truth | **Adopted** IC only. LT is not implemented. |
| **Greedy influence maximization** | Kempe et al. 2003 [1]; Nemhauser, Wolsey & Fisher 1978 [2] | Choose k seeds maximizing σ | Hill-climbing on Monte Carlo estimates | (1 − 1/e − ε) guarantee | Many simulations; slow | **Adopted** as the reference optimizer (budgeted best-of variant) |
| **Budgeted maximum coverage / CELF** | Khuller, Moss & Naor 1999 [5]; Leskovec et al. 2007 [3] | Non-uniform costs under a budget | Best of cost-benefit and unit-cost greedy (½(1 − 1/e)); lazy evaluation | Handles costs; large speed-ups | Constant is weaker than 1 − 1/e | **Adopted** (CELF with best-of rule plus the best-singleton candidate) |
| **CELF++** | Goyal, Lu & Lakshmanan 2011 [4] | Fewer evaluations than CELF | Previous-best gain caching | Reported 35–55% speed-up in its paper | Benefit disputed [12, 13] | **Adopted.** Here it is slower than CELF because cascades are short; this is reported rather than hidden. |
| **Budgeted IM with improved bounds** | Nguyen & Zheng 2013 [16] | Budgeted IM | Greedy variants with a (1 − 1/√e) ratio and fast heuristics | Better constant | More complex | **Not implemented**; noted as future work |
| **Scalable estimators (RIS, TIM/IMM)** | Tang, Shi & Xiao 2015 [17]; Chen, Wang & Yang 2009 [18] (degree discount) | Million-node graphs | Reverse-reachable sampling; martingale bounds; fast heuristics | Near-linear time with guarantees | Different estimator | **Not adopted.** At 4,500 nodes the CELF first pass takes 0.10 s. RIS was considered and rejected so that one estimator serves every method. |
| **Community-aware IM** | Wang, Cong, Song & Xie 2010 [11] (CGA) | Speed-up via communities | Detect communities, then dynamic programming over them | Order-of-magnitude speed-up | Approximation depends on the partition | **Adapted**: budget allocation across Louvain communities with a shared global coverage state, evaluated globally. Labelled heuristic; gaps are reported. |
| **Learning-based IM (GNNs, RL)** | Hamilton et al. 2017 [14] (GraphSAGE); Manchanda et al. 2020 [19] (GCOMB); Ling et al. 2023 [20] (DeepIM) | Generalize across graphs; scale | Learned node scores, RL or generative seed-set models | Fast inference on large or unseen graphs | Need training data and labels; no guarantee | **Not implemented.** No labels or snapshot data exist. The earlier "GraphSAGE" and "Temporal GNN" labels were removed. |
| **Benchmarking practice** | Arora, Galhotra & Ranu 2017 [12]; Lu et al. 2017 [13] | Fair IM comparisons | Common platform, datasets and parameters | Exposes inconsistent comparisons | Its own methodology was disputed [13] | **Informed** GraphIQ's single comparison methodology |
| **Surveys** | Li, Fan, Wang & Tan 2018 [21] | Overview of IM | — | — | — | Background |
| **B2B influencer marketing** | Cartwright, Liu & Davies 2022 [22]; Mero, Vanninen & Keränen 2023 [23] | How B2B firms use influencers | Qualitative interview studies | Shows B2B influence rests on expertise and trust within industry networks | No optimization or network model | Motivates a network- and industry-aware view; GraphIQ does **not** validate any of their findings |

### 12.2 Classification of GraphIQ's elements

**A. Established algorithms adopted unchanged in substance.**
Independent Cascade, the live-edge equivalence and Monte Carlo estimation [1]; greedy and the
budgeted best-of rule [2, 3, 5]; CELF [3]; CELF++ [4]; PageRank [6]; Brandes betweenness [7];
Wasserman–Faust closeness [8]; Louvain [9]. **GraphIQ did not invent any of these.**

**B. Existing techniques adapted or combined.**
- Budget-aware CELF++, ranking by gain per INR inside the best-of procedure.
- Community-aware budget allocation with one shared global coverage state, inspired by
  community-based greedy [11].
- Common random numbers so that σ̂ is exactly monotone and submodular on fixed worlds, which
  makes lazy evaluation exact, with separate evaluation worlds for reporting.
- Probability-weighted distances (−ln p) for betweenness and closeness.
- PageRank on the reversed (endorsement) graph.

**C. Implementation and integration choices** (engineering contributions, verified in this
repository):
1. **One propagation estimator for every method.** All seven optimizers, Monte Carlo, marginal
   gain, rankings by σ({v}) and the comparison endpoint use one engine, one probability model
   and one set of evaluation worlds. Every comparison is therefore like-for-like.
2. **Integration of B2B network analytics with budget-constrained portfolio optimization.**
   Industry and niche taxonomy, centrality, communities, relevance and optimization share one
   validated graph and one dataset fingerprint.
3. **Portfolio-level evaluation with audit trails.** Each selected creator records spread
   before and after, marginal gain, gain per INR and the running budget.
4. **Measured, not assumed, quality.** Exhaustive-optimum gaps, CI coverage against an
   independent simulator, and the original code executed verbatim as a baseline.
5. **An end-to-end, multi-user platform:** API, persistence, background jobs and an
   interactive dashboard with no simulated values.

**D. Genuinely novel methods.** **None are claimed.** No new algorithm, approximation bound or
learning model was developed. This report did not review the literature exhaustively enough to
claim that no earlier platform combines graph analytics with influencer optimization, and makes
no such claim. Whether the integration in (C) constitutes research novelty would require a
systematic comparison with published systems; that comparison has not been done.

---

## 13. Experimental results and performance evaluation

**Environment.** Linux container, 2 vCPU, Python 3.13.18, NumPy 2.5.3, NetworkX 3.4.2, Redis
disabled. These are the same versions as the test runs, except that NumPy was newer than the
pinned 2.1.3. Raw outputs:

- `backend/benchmarks/results/final_evaluation.json` (`python benchmarks/evaluate_final.py`, 254 s)
- `backend/benchmarks/results/optimality_gap.json` (`python benchmarks/optimality_gap.py`, 40 s)
- `backend/benchmarks/results/phase10_*.json` (performance work, 9 December 2026)

### 13.1 Graph statistics (original vs final)

| Statistic | Original (schema 1) | Final (schema 2) |
|---|---:|---:|
| Nodes / edges | 4,500 / 17,984 | 4,500 / 18,009 |
| Edges low → high id | 100% | 49.2% |
| DAG | yes | no |
| Reciprocity | 0.0 | 0.262 |
| Strongly connected components (largest) | 4,500 (1 node) | 1,027 (3,446 nodes, 76.6%) |
| Weakly connected components (largest share) | 1 (100%) | 71 (98.4%) |
| Isolated creators | 0 | 70 |
| In-degree mean / std / max | 4.00 / 0.11 / 4 | 4.00 / 2.20 / 16 |
| Out-degree max / zero-out creators | 261 / 1,492 | 92 / 805 |
| Edge probability mean (range) | 0.500 (0.10–0.90), random | 0.052 (0.016–0.095), derived |
| Cost: share at minimum / median / std | 83.7% at ₹5,000 / ₹5,000 / ₹1,757 | 1.07% at ₹500 / ₹5,783 / ₹11,184 |
| Niches | 5 consumer-platform labels | 19 B2B niches in 7 industries |
| IC, top hub alone (200 runs) | 4,052.5 creators (90.1%) | 7.37 (0.16%) |
| IC, top 10 by out-degree | 4,131.7 (91.8%) | 47.41 (1.05%) |
| IC, 10 random seeds | 17.3 | 11.4 |

### 13.2 Centrality and communities

- **Top creators.** `user_3153` ranks first on influence score, PageRank, weighted betweenness,
  closeness and σ({v}) = 6.97. It is followed by `user_618` and `user_4120`.
- **Communities.** 108 Louvain communities with modularity 0.464. 70 of them are the 70
  isolated creators.
- **Sample view.** The default topology sample has 120 nodes, 223 real edges and 1 component.

### 13.3 Influence spread and optimization (final, ₹50,000)

Evaluation used 1,000 independent worlds (seed 2026). Seeds, costs and σ were reproduced by
`final_evaluation.json`. Runtimes and gain evaluations are the Phase 10 in-process measurements
(`phase10_engine_after.json`).

| Algorithm | Class | Seeds | Cost (₹) | σ (95% CI) | ₹ per activated creator | Time | Gain evaluations |
|---|---|---:|---:|---|---:|---:|---:|
| BLII | heuristic | 91 | 49,712 | 97.14 (96.89–97.39) | 512 | 0.34 s | 5,677 |
| CELF | approximation | 91 | 49,712 | 97.14 (96.89–97.39) | 512 | 0.34 s | 12,722 |
| CELF++ | approximation | 91 | 49,712 | 97.14 (96.89–97.39) | 512 | 0.95 s | 21,141 |
| Greedy | approximation | 91 | 49,712 | 97.14 (96.89–97.39) | 512 | 7.26 s | 336,909 |
| Community-aware | heuristic | 90 | 49,773 | 95.91 (95.66–96.15) | 519 | 0.69 s | 40,654 |
| Growth & recency | heuristic | 76 | 49,997 | 85.37 (85.07–85.68) | 586 | 0.01 s | — |
| Pre-filter + CELF | heuristic | 20 | 48,651 | 30.58 (30.27–30.89) | 1,591 | 0.22 s | 3,809 |

**Budget utilization** is 97.3–99.99% for all methods at ₹50,000. The pre-filter's top-30%
shortlist favours large, expensive creators, so it buys far fewer seeds.

### 13.4 Original vs final optimizers on the same graph

**Setup:**
- Corrected 4,500-creator graph for both.
- The original selection code is executed **verbatim** from `data/legacy/main_v1.py` (its
  Louvain call is seeded for reproducibility).
- Every portfolio is scored by the same evaluator: 1,000 IC worlds, cross-checked against
  20,000 trials of the independent reference simulator (agreement within about 0.3).

| Budget | Pair (original → final) | Seeds | σ original → final | Non-seed activations (σ − \|S\|) | Original's own reported metric (follower sum) | Runtime |
|---|---|---|---|---|---:|---|
| ₹10,000 | BLII → BLII | 11 → 19 | 14.97 → 21.83 | 3.97 → 2.83 | 21,623 | 0.03 s → 0.30 s |
| ₹10,000 | "CELF++" → CELF | 3 → 19 | 3.05 → 21.83 | 0.05 → 2.83 | 4,477 | 17.7 s → 0.18 s |
| ₹10,000 | Community → Community | 19 → 19 | 20.17 → 21.83 | 1.17 → 2.83 | 13,814 | 0.01 s → 0.63 s |
| ₹50,000 | BLII → BLII | 40 → 91 | 54.31 → 97.14 | **14.30 → 6.14** | 112,180 | 0.12 s → 0.42 s |
| ₹50,000 | "CELF++" → CELF | 12 → 91 | 13.10 → 97.14 | 1.10 → 6.14 | 33,681 | 24.6 s → 0.41 s |
| ₹50,000 | "GraphSAGE + CELF++" → Pre-filter + CELF | 3 → 20 | 3.70 → 30.58 | 0.70 → 10.58 | 14,773 | 7.2 s → 0.23 s |
| ₹50,000 | Community → Community | 46 → 90 | 49.81 → 95.91 | 3.81 → 5.91 | 95,982 | 0.01 s → 0.81 s |
| ₹50,000 | "Temporal GNN-LSTM" → Growth & recency | 6 → 76 | 9.56 → 85.37 | 3.56 → 9.37 | 100,575 | 0.02 s → 0.01 s |
| ₹100,000 | BLII → BLII | 58 → 154 | 83.25 → 166.61 | **25.25 → 12.61** | 374,802 | 0.19 s → 0.68 s |
| ₹100,000 | "CELF++" → CELF | 22 → 154 | 23.94 → 166.61 | 1.94 → 12.61 | 79,264 | 25.1 s → 0.39 s |
| ₹100,000 | Community → Community | 60 → 153 | 69.57 → 164.60 | 9.57 → 11.60 | 265,822 | 0.01 s → 0.97 s |

All 15 pairs (5 algorithms × 3 budgets) are in `final_evaluation.json`. What the table shows:

- **On the objective GraphIQ optimizes (σ, seeds included), every final optimizer beats its
  original counterpart at every budget.** At ₹50,000 the improvement is +79% for BLII, +92%
  for community, and +641% to +793% for the methods that previously ranked creators by
  non-spread scores.
- **Much of that gain comes from buying more, cheaper seeds.** With short cascades (Section 9),
  each seed contributes about 1 to σ.
- **The original BLII produces more non-seed activations than the final optimizers** at ₹50,000
  and ₹100,000. It ranked creators by one-hop out-weight per rupee, which favours creators with
  many followers inside the network. If "earned" reach beyond the paid creators is what matters,
  the seed-inclusive objective is not the right one (Section 16).
- **The original "reported metric" was a follower sum.** It ranked portfolios by audience size,
  not by spread. Follower sum and σ disagree strongly (Section 13.5).
- **Runtime.** CELF fell from 17.7–25.1 s to 0.18–0.41 s. The heuristics (BLII, community) are
  slower than their originals, because they now compute real IC marginal gains instead of
  closed-form scores.

### 13.5 Simple baselines and conventional metrics

At ₹50,000 under the same evaluator:

| Portfolio | Seeds | Follower sum | σ |
|---|---:|---:|---:|
| Top creators by followers until the budget is spent | 2 | 339,443 | 10.80 |
| Top creators by followers per rupee | 9 | 355,017 | 19.26 |
| Random feasible portfolios (30 runs) | — | — | 10.54 ± 3.19 (max 16.92) |
| CELF (final) | 91 | 56,991 | 97.14 |

The follower-based portfolios hold 6× the followers of the CELF portfolio but reach 5–9×
fewer creators in the model.

**Agreement of conventional metrics with model-based single-seed spread σ({v})** (1,000 worlds;
a model reference, **not ground truth**):

| Metric | Spearman ρ | Top-50 overlap |
|---|---:|---:|
| Followers | 0.702 | 70% |
| Engagement rate | −0.270 | 0% |
| Followers × engagement (original community and temporal score) | 0.619 | 36% |
| Out-degree | 0.958 | 88% |
| PageRank, stored direction (original) | 0.384 | 14% |
| PageRank, reversed (final) | 0.955 | 80% |

### 13.6 Runtime, Monte Carlo, API and frontend performance

Phase 10 measurements, 2 vCPU, 4,500 nodes, ₹50,000; raw data in `benchmarks/results/phase10_*`.

| Operation | Before | After |
|---|---:|---:|
| CELF first pass: original `_eval_spread` (edge sum, not IC) | 18.8–20.6 s (audit: 22.7 s) | — |
| CELF first pass: IC by naive frontier simulation | 1.17–1.26 s | — |
| CELF first pass: live-edge batch (final) | — | 0.10 s |
| CELF++ (identical portfolio) | 2.12 s | 0.95 s |
| All seven optimizers compared | 12.4 s | 9.9 s |
| Monte Carlo, 500 worlds, 91 seeds, warm | 79.6 ms | 2.0 ms |
| API startup, 2 workers, later starts | 10.5–12.9 s | 2.05–2.22 s |
| `POST /evaluate/monte-carlo` p50 / p95 | 87.2 / 116.4 ms | 7.0 / 60.4 ms |
| `POST /optimize/celf` p50 | 442 ms | 345 ms |
| `POST /optimize/compare` (all 7) p50 | 12,182 ms | 10,351 ms |
| `GET /api/v1/analytics/rankings` (50) p50 | 5.8 ms | 7.0 ms (noise) |
| Landing page DOMContentLoaded (Phase 10 UI) | 271 ms | 258 ms |
| Sign-in to dashboard ready (Phase 10 UI) | 832 ms | 819 ms |
| 20,000-node graph: Monte Carlo 500 worlds | 266 ms | 5.5 ms |

**Monte Carlo runtime by trial count** (engine, warm, median of 30 calls) was 8–9 ms for 100
trials, 43–46 ms for 500, 93–94 ms for 1,000 and 0.53–0.55 s for 5,000. These times include
building the worlds for each new seed.

**Frontend.** Page-load timings were last measured on the Phase 10 interface. The redesigned
13-page interface was verified functionally (Section 15) but its load times were not
re-measured.

---

## 14. Accuracy and improvement analysis

### 14.1 What can and cannot be measured

| Measurement | Ground truth available? | Status |
|---|---|---|
| Prediction accuracy (whether a creator actually influences others; campaign outcomes) | **No.** No observed cascades, campaign results or labelled influencer rankings. | **Not measured** |
| Probability calibration | **No.** No observed activations. | **Not measured**; 0.01–0.10 is a documented assumption |
| Ranking quality against labelled rankings (Precision@K, Recall@K, NDCG@K) | **No** independent labels for creators | **Not measured** for creator influence |
| NLP retrieval quality | Partial: 18 briefs labelled by the **same author** who wrote the vocabulary | Measured with a caveat (14.5) |
| Spread-estimation error | Yes: an independent high-trial simulator | **Measured** (14.2) |
| Optimality gap | Yes: exhaustive exact optimum on small graphs | **Measured** (14.3) |
| Runtime improvement | Yes: same machine, same inputs | **Measured** (13.6) |
| Budget utilization | Yes | **Measured** (13.3) |

> **Accuracy improvement could not be quantified because an independently labelled
> ground-truth dataset was not available.**

No statement of the form "GraphIQ is X% more accurate" appears in this report. What was
verified instead is set out in 14.2–14.5.

### 14.2 Monte Carlo estimation quality

**Setup**

- **Reference:** `tests/reference_ic.py`, a literal IC simulator that imports no engine code,
  run for 100,000 trials per seed set. Its standard errors are 0.011–0.025.
- **Seed sets:** the CELF portfolio at ₹50,000 (91 seeds; reference 97.291), the top 10 by
  out-degree (47.413), the top creator alone (7.092) and 50 random creators (65.057).
- **Replicates:** 30 independent engine estimates per simulation count, using seeds disjoint
  from the reference.

| Simulations | Relative RMSE: 91-seed portfolio | Top 10 | Top 1 | Random 50 | 95% CI coverage of the reference (pooled over 4 sets) |
|---:|---:|---:|---:|---:|---:|
| 100 | 0.43% | 1.68% | 4.19% | 0.94% | 96.7% (116/120) |
| 200 | 0.37% | 1.00% | 3.90% | 0.61% | 92.5% (111/120) |
| 500 | 0.19% | 0.90% | 2.44% | 0.46% | 93.3% (112/120) |
| 1,000 | 0.16% | 0.62% | 1.66% | 0.33% | 92.5% (111/120) |
| 5,000 | 0.05% | 0.25% | 0.63% | 0.12% | 93.3% (112/120) |

- **Bias:** the mean error is within ±0.1 activations in every configuration, so no bias is
  detectable.
- **Convergence:** error shrinks roughly as 1/√R.
- **Coverage:** pooled coverage is **93.7% (562 of 600)** against the nominal 95%. With 600
  checks the binomial standard error is about 0.9 points, so the CIs are close to nominal and
  slightly narrow.
- **Original endpoint, for comparison (500 trials):**
  - The point estimates were equally accurate (MAE 0.12–0.26, statistically indistinguishable
    from the final engine at 500 trials). It was a correct IC simulator, just unseeded.
  - Its "95% CI" was the trial-percentile interval, 13–31 activations wide, against 0.4–1.0 for
    the final CI of the mean at 1,000 trials. It covered the reference 100% of the time, because
    it is not a confidence interval for the mean.
  - Repeated identical calls varied with SD 0.15–0.30.

**Conclusion.** Point-estimate accuracy at equal trial counts did **not** change. What improved
is reproducibility (identical results for identical inputs), correct uncertainty reporting and
speed: 2.0 ms vs 15 ms for the literal simulator at 500 worlds and 91 seeds.

### 14.3 Optimization quality: optimality gap against the exact optimum

**Setup**

- 60 random graphs (`reference_ic.random_instance`): 7 creators, 10 edges, p ∈ [0.05, 0.9], one
  inactive creator, and a budget of 25–40% of total cost. The first 16 are the instances
  asserted in the test suite.
- Every feasible portfolio was scored with the **exact** IC spread (enumeration of all live-edge
  outcomes), giving the true optimum of the model objective.
- gap = 1 − σ(S_alg)/σ(S_opt). Means are reported with 95% bootstrap CIs.

| Method | Exactly optimal | Mean gap (95% CI) | Max gap |
|---|---:|---|---:|
| **Final** greedy / CELF / CELF++ | 54/60 | **0.34%** (0.04–0.79%) | 10.0% |
| **Final** pre-filter + CELF (keeps all 7 candidates here) | 54/60 | 0.34% (0.04–0.79%) | 10.0% |
| **Final** BLII | 34/60 | 3.09% (1.83–4.47%) | 23.2% |
| **Final** community-aware | 17/60 | 10.37% (7.46–13.46%) | 44.7% |
| **Final** growth & recency | 15/60 | 12.02% (8.76–15.21%) | 50.4% |
| **Original** BLII | 19/60 | 8.71% (6.44–11.00%) | 29.8% |
| **Original** "CELF++" (and "GraphSAGE + CELF++", identical here) | 17/60 | 16.74% (11.89–22.08%) | 76.3% |
| **Original** community partitioning | 10/60 | 15.93% (12.59–19.35%) | 60.8% |
| **Original** "Temporal GNN-LSTM" | 8/60 | 18.05% (14.06–22.39%) | 76.3% |

**Improvement in the gap** (lower is better, so the reduction is reported):

| Pair | Mean gap original → final | Absolute reduction | Relative reduction |
|---|---|---:|---:|
| CELF ("CELF++" → CELF) | 16.74% → 0.34% | −16.40 points | 98.0% |
| BLII | 8.71% → 3.09% | −5.62 points | 64.6% |
| Community | 15.93% → 10.37% | −5.55 points | 34.9% |
| Temporal → growth & recency | 18.05% → 12.02% | −6.03 points | 33.4% |

Relative reduction = (gap_original − gap_final)/gap_original × 100.

The greedy family never fell below its ½(1 − 1/e) guarantee, and no optimizer exceeded the exact
optimum (a test asserts both). These are **small, dense, high-probability graphs**. They test
whether each algorithm optimizes the model objective correctly, not how it behaves at 4,500
nodes with p ≤ 0.1.

### 14.4 Objective value on the full graph

Under the same evaluator, final optimizers improve σ over their original counterparts by
+8% to +946% (all 15 pairs in 13.4). This is an **improvement in the optimized model objective**,
computed as (σ_final − σ_original)/σ_original × 100. It is **not** an accuracy improvement, and
it partly reflects the seed-inclusive objective (13.4).

### 14.5 NLP relevance (self-labelled)

- **Setup:** `python benchmarks/evaluate_nlp.py` on the 14 graded briefs (two known-gap briefs
  excluded).
- **Niche level:** P@1 1.00, R@3 0.96, NDCG@3 0.92, NDCG@5 0.92.
- **Creator level:** P@10 1.00, NDCG@10 1.00, R@100 0.36.
- **Caveat:** the labels and the vocabulary were written by the same author, so these numbers
  show that the rules behave as designed. They are **not** evidence of real-world retrieval
  quality. Two paraphrased briefs outside the vocabulary return no creators.

---

## 15. Testing and validation

| Suite | Scope | Total | Passed | Failed | Skipped |
|---|---|---:|---:|---:|---:|
| Backend pytest | Dataset 62, graph analytics 35, propagation 62, optimization 87, backend API 225, multi-user and jobs 24, performance 8, NLP 37, regression 10, security 45 | 595 | 595 | 0 | 0 |
| Frontend Vitest + Testing Library | 7 files (components, pages, client, failure sweep) | 115 | 115 | 0 | 0 |
| E2E journey (real browser, real stack) | Register → … → Monte Carlo on the exact CELF portfolio → NLP | 17 steps | 17 | 0 | — |
| E2E delivery walkthrough | Persistence, user isolation, campaigns, comparison job | 15 steps | 15 | 0 | — |
| E2E redesigned pages | Explorer filters, Propagation, marginal gain, Analytics, community deep link, Reports CSV, sidebar persistence, sign-out | 10 | 10 | 0 | — |
| E2E responsive and accessibility | 390 px overflow, labels, focus, dialogs | 21 | 21 | 0 | — |
| TypeScript (`tsc --noEmit`) | | | 0 errors | | |
| ESLint | | | 0 errors | | 1 warning (custom font) |
| Production build (`next build`) | | | clean | | |

The final re-run of these suites after the repository cleanup is recorded in Section 15.2.

### 15.1 How correctness is established

- **Independent references.** `tests/reference_ic.py` reimplements exact IC by enumeration, a
  literal simulator, brute-force optimal portfolios, PageRank by power iteration and modularity
  from its definition. It imports no production code.
- **Closed forms beside the asserts.** Examples: chain 1 + p + p², diamond 1 + 2p + 1 − (1 − p²)²,
  path betweenness 2/6, and two-clique modularity.
- **Exact monotonicity and submodularity.** Checked on every subset of 6-node graphs; statistical
  monotonicity and non-negative gains are checked on the full graph.
- **Statistical checks** pass within 4 standard errors, with fixed seeds.
- **Optimizers.** Exhaustive optimum on 16 instances, budgets ₹5k–₹100k on the full graph, and
  reproducibility.
- **Comparison fairness.** One methodology for all algorithms, ranking by expected spread, and
  identical filters.
- **API contracts.**
  - A route table fails if any route is missing.
  - Each route's response is re-parsed with its Pydantic model.
  - The committed OpenAPI must match the app.
  - Status codes are checked: 401/403 for auth, 404 isolation between owners, 422 limits, and a
    corrupted database gives 503.
- **Regression.** All 16 original routes are still served and documented, every field the
  original dashboard read still exists or has a documented replacement, and schema-1 CSVs are
  refused.
- **Security.**
  - No secret defaults, and production CORS rules are enforced.
  - The bcrypt 72-byte limit is enforced.
  - JWT claims are validated and revoked tokens are rejected.
  - Owner-scoped queries, security headers, and no input echo in errors.
- **Frontend.**
  - Fixtures are real backend captures and test the UI only.
  - A failure sweep checks that no section shows demo data when every call fails.
  - A test fails if the UI calls an undocumented route.

**Known issues.**
- `docker compose up` has not been executed: there is no container daemon or registry access in
  the build environment (Section 16).
- The Redis-password test needs a local `redis-server`; it is skipped on machines without one.
- The 1 ESLint warning concerns custom font loading.
- `src/shaders/fonts/fragment-mono.woff2` in the frontend is a 0-byte file. It is referenced by a
  CSS `@font-face`, so it was kept, and the font falls back silently.

### 15.2 Final verification after cleanup

The cleaned repository was verified as a fresh clone by following the README commands.

- **Backend, Python 3.13 with pinned dependencies:** 595/595 passed. Dataset regeneration is
  byte-identical.
- **Project machine, Python 3.10:** 594 passed, 1 skipped (Redis-password test, no local
  `redis-server`).
- **Frontend:** Vitest 115/115, TypeScript 0 errors, ESLint 0 errors (1 warning), production
  build clean.
- **End to end:** 17/17, 15/15, 10/10 and 21/21, with no console errors.

Details and the cleanup record are in `backend/docs/TEST_REPORT.md`, section "Final repository
verification".

---

## 16. Limitations and future scope

### Genuine limitations of the delivered system

1. **Synthetic data.** No result describes real creators or campaigns.
2. **No ground truth.** Influence predictions, rankings and probabilities cannot be validated.
3. **Probability calibration is assumed.** The p range 0.01–0.10 is a modelling choice. It makes
   cascades short (σ ≈ |S| + small), so the seed-inclusive objective favours many cheap seeds.
4. **Objective choice.** σ counts seeds. When earned reach beyond paid creators is what matters,
   σ(S) − |S| or a weighted objective should be offered. The original BLII produced more
   non-seed activations at ₹50k–₹100k (13.4).
5. **Heuristics carry no guarantee.** Measured mean gaps are 3–12%, with maxima of 23–50%.
6. **Scalability.** Every worker holds a graph copy (about 300 MB at 4,500 nodes). Metrics take
   about 105 s on first computation at 20,000 nodes. Full-graph betweenness is sampled (k = 200).
   SQLite limits deployment to one host.
7. **No temporal or learned models.** GraphSAGE, temporal GNN or LSTM models, semantic
   similarity and sentiment are not implemented, because there is no data to support them.
8. **Deployment not verified end to end.** `docker compose up` has never been run. Every process
   the images run was tested directly.
9. **Security residue.**
   - Git history (commit `27f048c` and earlier) contains the old default JWT secret and
     admin-password defaults, a Neo4j password and a `users.json` password hash. They must be
     rotated or treated as public, and the history rewritten (for example with `git
     filter-repo`) if the repository is to be public. This was **not** done automatically.
   - There is no login rate limiting.
   - The JWT is stored in `localStorage`.
10. **Frontend** load times were not re-measured after the redesign. Page fonts load from the
    font provider at runtime unless self-hosted.

### Future work (not implemented)

- Real B2B interaction data with observed engagements; probability calibration (for example,
  learning p from cascades) and held-out validation.
- An earned-reach objective option, and budget-aware variants with stronger guarantees [16].
- Reverse-influence sampling (IMM [17]) for graphs above about 50,000 nodes.
- Linear Threshold model support.
- A trained GraphSAGE-style candidate scorer with simulated-spread labels and a leakage-free
  split; temporal models once time-stamped snapshots exist.
- Embedding-based relevance once creator text exists; labelled briefs from real campaign
  managers.
- Rate limiting, an httpOnly cookie session, a shared database for multi-host deployment, and an
  executed Docker deployment.

---

## 17. Conclusion

GraphIQ is a working, tested, end-to-end platform for budget-constrained B2B creator selection
on a network model. Starting from a codebase whose graph was an artifact of id ordering, whose
probabilities were random, whose spread objective could only decrease, and whose
machine-learning labels described no models, the project:

- rebuilt the dataset pipeline with validation, versioning and documented semantics;
- put one IC engine at the centre of every algorithm;
- implemented greedy, CELF and CELF++ correctly, with their guarantees, and labelled every
  heuristic as such;
- replaced invented frontend values with typed, validated API data;
- moved persistence and authentication to a consistent, owner-scoped design.

Under exact evaluation on small graphs, the corrected greedy family is optimal in 54 of 60 cases
with a mean gap of 0.34%, against 16.7% for the original lazy-greedy code. The Monte Carlo CIs
cover an independent reference 93.7% of the time. The CELF first pass fell from about 20 s to
0.10 s. The value of the graph-based approach is visible within the model: follower-based
portfolios reach 5–9× fewer creators than CELF at the same budget.

The contribution is engineering and integration: one shared estimator, fair comparisons,
portfolio-level audit trails and an honest interface. The underlying algorithms are established
methods [1–9], and no novel algorithm is claimed. The principal limitations are synthetic data,
the absence of ground truth, an uncalibrated probability range, a seed-inclusive objective that
favours many cheap seeds, an unexecuted Docker deployment and credentials remaining in git
history.

---

## 18. References

[1] D. Kempe, J. Kleinberg, É. Tardos. *Maximizing the spread of influence through a social network.* Proc. 9th ACM SIGKDD (KDD '03), 137–146, 2003. https://doi.org/10.1145/956750.956769

[2] G. L. Nemhauser, L. A. Wolsey, M. L. Fisher. *An analysis of approximations for maximizing submodular set functions — I.* Mathematical Programming 14, 265–294, 1978. https://doi.org/10.1007/BF01588971

[3] J. Leskovec, A. Krause, C. Guestrin, C. Faloutsos, J. VanBriesen, N. Glance. *Cost-effective outbreak detection in networks.* Proc. 13th ACM SIGKDD (KDD '07), 420–429, 2007. https://doi.org/10.1145/1281192.1281239

[4] A. Goyal, W. Lu, L. V. S. Lakshmanan. *CELF++: optimizing the greedy algorithm for influence maximization in social networks.* Proc. 20th International Conference on World Wide Web (WWW 2011, companion volume), 47–48, 2011. https://doi.org/10.1145/1963192.1963217

[5] S. Khuller, A. Moss, J. Naor. *The budgeted maximum coverage problem.* Information Processing Letters 70(1), 39–45, 1999. https://doi.org/10.1016/S0020-0190(99)00031-9

[6] S. Brin, L. Page. *The anatomy of a large-scale hypertextual Web search engine.* Computer Networks and ISDN Systems 30(1–7), 107–117, 1998. https://doi.org/10.1016/S0169-7552(98)00110-X

[7] U. Brandes. *A faster algorithm for betweenness centrality.* Journal of Mathematical Sociology 25(2), 163–177, 2001. https://doi.org/10.1080/0022250X.2001.9990249

[8] S. Wasserman, K. Faust. *Social Network Analysis: Methods and Applications.* Cambridge University Press, 1994. (Closeness correction for disconnected graphs; as implemented by NetworkX `wf_improved=True`.)

[9] V. D. Blondel, J.-L. Guillaume, R. Lambiotte, E. Lefebvre. *Fast unfolding of communities in large networks.* Journal of Statistical Mechanics: Theory and Experiment, P10008, 2008. https://doi.org/10.1088/1742-5468/2008/10/P10008

[10] J. Goldenberg, B. Libai, E. Muller. *Talk of the network: a complex systems look at the underlying process of word-of-mouth.* Marketing Letters 12(3), 211–223, 2001. https://doi.org/10.1023/A:1011122126881

[11] Y. Wang, G. Cong, G. Song, K. Xie. *Community-based greedy algorithm for mining top-K influential nodes in mobile social networks.* Proc. 16th ACM SIGKDD (KDD '10), 1039–1048, 2010. https://doi.org/10.1145/1835804.1835935

[12] A. Arora, S. Galhotra, S. Ranu. *Debunking the myths of influence maximization: an in-depth benchmarking study.* Proc. ACM SIGMOD 2017. https://doi.org/10.1145/3035918.3035924

[13] W. Lu, X. Xiao, A. Goyal, K. Huang, L. V. S. Lakshmanan. *Refutations on "Debunking the myths of influence maximization: an in-depth benchmarking study".* arXiv:1705.05144, 2017. https://arxiv.org/abs/1705.05144

[14] W. L. Hamilton, R. Ying, J. Leskovec. *Inductive representation learning on large graphs.* Advances in Neural Information Processing Systems 30 (NIPS 2017). https://arxiv.org/abs/1706.02216

[15] M. Granovetter. *Threshold models of collective behavior.* American Journal of Sociology 83(6), 1420–1443, 1978. https://doi.org/10.1086/226707

[16] H. Nguyen, R. Zheng. *On budgeted influence maximization in social networks.* IEEE Journal on Selected Areas in Communications 31(6), 1084–1094, 2013. https://doi.org/10.1109/JSAC.2013.130610

[17] Y. Tang, Y. Shi, X. Xiao. *Influence maximization in near-linear time: a martingale approach.* Proc. ACM SIGMOD 2015, 1539–1554. https://doi.org/10.1145/2723372.2723734

[18] W. Chen, Y. Wang, S. Yang. *Efficient influence maximization in social networks.* Proc. 15th ACM SIGKDD (KDD '09), 199–208, 2009. https://doi.org/10.1145/1557019.1557047

[19] S. Manchanda, A. Mittal, A. Dhawan, S. Medya, S. Ranu, A. Singh. *GCOMB: learning budget-constrained combinatorial algorithms over billion-sized graphs.* Advances in Neural Information Processing Systems 33 (NeurIPS 2020). https://arxiv.org/abs/1903.03332

[20] C. Ling, J. Jiang, J. Wang, M. T. Thai, R. Xue, J. Song, M. Qiu, L. Zhao. *Deep graph representation learning and optimization for influence maximization.* Proc. 40th ICML, PMLR 202, 21350–21361, 2023. https://proceedings.mlr.press/v202/ling23b.html

[21] Y. Li, J. Fan, Y. Wang, K.-L. Tan. *Influence maximization on social graphs: a survey.* IEEE Transactions on Knowledge and Data Engineering 30(10), 1852–1872, 2018. https://doi.org/10.1109/TKDE.2018.2807843

[22] S. Cartwright, H. Liu, I. A. Davies. *Influencer marketing within business-to-business organisations.* Industrial Marketing Management 106, 338–350, 2022. https://doi.org/10.1016/j.indmarman.2022.09.007

[23] J. Mero, H. Vanninen, J. Keränen. *B2B influencer marketing: conceptualization and four managerial strategies.* Industrial Marketing Management 108, 79–93, 2023. https://doi.org/10.1016/j.indmarman.2022.10.017

**Software:** FastAPI, Pydantic, NetworkX, NumPy, SciPy, pandas, python-louvain, Next.js,
React, Tailwind CSS, recharts, react-force-graph-2d, Vitest, Playwright (versions in
`backend/requirements.txt` and `b2b-influencer-dashboard/package.json`).

---

## Appendix A — Final status

Statuses:
- **RESOLVED:** corrected and verified by tests.
- **PARTIALLY RESOLVED:** improved, but requirements remain.
- **UNRESOLVED:** the original issue remains.
- **NOT APPLICABLE:** deliberately removed or out of scope.
- **NOT VERIFIED:** insufficient evidence.

### A.1 Project objectives

| # | Objective | Original implementation | Final implementation | Files | Backend | Frontend | Validation | Status |
|---:|---|---|---|---|---|---|---|---|
| 1 | B2B influencer identification | Follower-based lists, hard-coded rows | Rankings by 12 metrics, filters, search, cost and score ranges, profiles | `graphiq_analytics/store.py`, `routes/analytics.py`, `pages/ExplorerPage.tsx` | `/analytics/rankings`, `/nodes/{id}` | Influencer Explorer | `test_api_analytics.py`, `test_ui_contracts.py`, E2E pages | **RESOLVED** (on synthetic data) |
| 2 | B2B network construction | DAG by id order, random p | Validated directed homophily graph, derived p | `graphiq_data/*`, `dataset.py` | `/dataset/*`, `/graph/stats` | Overview, Network Analytics | 62 dataset tests | **RESOLVED** |
| 3 | Graph centrality analysis | Forward PageRank only | Degree, reversed PageRank, betweenness (weighted and hops, sampled k = 200), closeness | `graphiq_analytics/centrality.py` | `/analytics/*` | Network Analytics | vs NetworkX and hand values (35 tests) | **RESOLVED** (full-graph betweenness is an estimate) |
| 4 | Influencer influence scoring | Ad-hoc weighted mix | Normalized, configurable heuristic score with contributions | `graphiq_analytics/store.py` | `score_weights` param | Explorer, profile | Formula tests; ρ = 0.95 with σ({v}) | **RESOLVED** as a labelled heuristic; predictive validity **NOT VERIFIED** (no ground truth) |
| 5 | Community detection | Unseeded Louvain | Seeded Louvain, modularity, grounded metadata | `graphiq_analytics/communities.py` | `/analytics/communities*`, `/graph/community/{id}` | Community Detection | Reproducibility, modularity vs definition | **RESOLVED** |
| 6 | Influence propagation | Edge-sum objective | Unified IC engine | `graphiq_engine/*` | All optimizers and evaluators | Influence Propagation | Exact enumeration, closed forms, independent simulator (62 tests) | **RESOLVED** |
| 7 | Monte Carlo simulation | Unseeded; mislabelled CI | Seeded; CI of the mean; reproducible | `graphiq_engine/engine.py` | `/evaluate/monte-carlo` | Monte Carlo page | Tests + 600-check CI coverage (93.7%) | **RESOLVED** |
| 8 | Budget-aware optimization | Budget mostly inert (₹5,000 floor) | 7 optimizers, Σ cost ≤ B, locked seeds, filters | `graphiq_opt/*` | `/optimize/*` | Budget Optimizer | 7 × 5 budgets on the full graph | **RESOLVED** |
| 9 | BLII | One-hop out-weight | Cost-benefit greedy on IC marginal gains (heuristic) | `graphiq_opt/algorithms.py` | `/optimize` | Optimizer | Equivalence to plain cost-benefit greedy; gap 3.1% | **RESOLVED** |
| 10 | Greedy | Absent | Budgeted best-of greedy | same | `/optimize/greedy` | Optimizer, comparison | Exhaustive optimum; bound asserted | **RESOLVED** |
| 11 | CELF | Partial, on the wrong objective | CELF on IC | same | `/optimize/celf` | Optimizer | Identical to greedy; gap 0.34% | **RESOLVED** |
| 12 | CELF++ | Mislabelled | Previous-best cache (Goyal et al.) | same | `/optimize/celf-plus-plus` | Optimizer | Identical to greedy; cached gain = fresh gain | **RESOLVED** |
| 13 | Community-aware optimization | Budget-floor defect | Feasible allocation, shared coverage, global evaluation | same | `/optimize/community` | Optimizer | Allocation and cap tests; gap 10.4% | **RESOLVED** (heuristic) |
| 14 | GraphSAGE candidate selection | Mislabelled heuristic | **Not implemented**; replaced by Heuristic Pre-filter + CELF | same | `/optimize/prefilter-celf` (+ deprecated alias) | Optimizer note | No GraphSAGE label in any result (tested) | **NOT APPLICABLE** |
| 15 | Temporal influence prediction | Mislabelled heuristic | **Not implemented**; replaced by Growth & Recency Heuristic | same | `/optimize/growth-recency` (+ deprecated alias) | Optimizer note | No GNN/LSTM label in any result (tested) | **NOT APPLICABLE** |
| 16 | NLP campaign relevance | Substring match + random sentiment | Taxonomy and keyword relevance with explanations; semantic and sentiment unavailable | `graphiq_nlp/*` | `/nlp/*` | Campaign Relevance | 37 tests; self-labelled evaluation | **PARTIALLY RESOLVED** (no text data for semantic or sentiment scoring; no independent labels) |
| 17 | Interactive network visualization | Fake layouts, hard-coded login | Force graph of real edges, ego and community views | `NetworkTopology/*`, `routes/graph.py` | `/graph/*` | Network Topology | Network tests, E2E | **RESOLVED** |
| 18 | Algorithm comparison | By follower totals | One methodology, ranked by σ, background jobs | `graphiq_opt/compare.py` | `/optimize/compare[/jobs]` | Algorithm Comparison | Fairness tests, E2E | **RESOLVED** |
| 19 | Campaign management | None | Owner-scoped CRUD, runs, portfolio, linked jobs | `services/campaign_service.py`, `routes/campaigns.py` | `/campaigns/*` | Campaigns | `test_p10_campaigns.py` (15 test functions, incl. owner isolation), E2E | **RESOLVED** |
| 20 | Analytical dashboard | Hard-coded and random values | 13 API-backed pages; unavailable panels where no data exists | `app/components/*` | `/dashboard/summary` + others | All pages | 115 Vitest, 4 E2E suites | **RESOLVED** |

**Totals over the 20 objectives:** 17 RESOLVED (objective 4's predictive validity separately
NOT VERIFIED), 1 PARTIALLY RESOLVED (16), 0 UNRESOLVED, 2 NOT APPLICABLE (14, 15).

### A.2 Original audit issues

| Issue | Status | Evidence |
|---|---|---|
| Edges low → high id; DAG | RESOLVED | 49.2% low → high; `not_artificial_dag`, `no_id_order_artifact` checks |
| Overwritten B2B niches | RESOLVED | 19 niches in 7 industries; taxonomy checks |
| Random probabilities | RESOLVED | Derived p, recomputed in validation |
| No reciprocal edges | RESOLVED | Reciprocity 0.262 |
| 83.7% of costs at ₹5,000 | RESOLVED | 1.07% at the ₹500 floor; `cost_not_floored` check |
| Incorrect spread objective (`_eval_spread`) | RESOLVED | Unified IC engine; legacy code only in `data/legacy` |
| Double overlap discount | RESOLVED | Default overlap factor 1; opt-in model hashed separately |
| Mislabelled CELF++ | RESOLVED | Real CELF++; equivalence tests |
| Community budget floor | RESOLVED | Feasible allocation tests |
| Misleading ML labels | RESOLVED | Renamed; test asserts no GraphSAGE/GNN/LSTM labels |
| Comparison by followers | RESOLVED | Ranking by σ; `seed_followers_total` reported separately |
| PageRank direction | RESOLVED | Reversed graph; ρ 0.384 → 0.955 |
| Unreproducible Louvain | RESOLVED | Seed 42; repeated-run test |
| Monte Carlo CI and reproducibility | RESOLVED | Seeded; CI of the mean; coverage 93.7% |
| CELF first pass about 22.7 s | RESOLVED | 0.10 s |
| Metrics recomputed in every worker | RESOLVED | On-disk metrics cache; 2.2 s restarts |
| 16 routes, inconsistent contracts | RESOLVED | Typed models, OpenAPI, contract tests |
| Process-local users / `users.json` | RESOLVED | SQLite with migrations |
| Hard-coded admin, default secrets in code | RESOLVED | Mandatory `SECRET_KEY`, no default admin |
| Credentials in git history | **UNRESOLVED** | Needs rotation and a history rewrite by the owner |
| Neo4j started but unused | NOT APPLICABLE | Removed from the architecture |
| Hard-coded and random frontend values | RESOLVED | Failure-sweep test; captured fixtures |
| Documentation mismatch | RESOLVED | README and this report describe the implemented system |
| No login rate limiting | **UNRESOLVED** | Must be provided by a reverse proxy |
| Docker Compose deployment | **NOT VERIFIED** | Configuration validated; never executed |
