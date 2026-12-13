# GraphIQ graph analytics (`graphiq_analytics`)

One `AnalyticsStore` is built at startup from the validated graph (Phase 1) and the spread engine's
p_eff (Phase 2). It computes every metric once per dataset and configuration. Every analytics and
topology endpoint, and the community optimizer, reads from it, so no analytics logic is duplicated.
Build time on the 4,500-creator graph is about 7.3 s (betweenness ≈ 3.5 s for both variants, closeness ≈ 3.3 s), and about 105 s on a 20,000-node graph.

**Metrics cache (Phase 10).** These metrics are deterministic functions of the dataset and configuration, so they are computed once and stored in `METRICS_CACHE_DIR` (default `<USER_DB_PATH directory>/cache`, on the Docker volume). Every other worker and every restart loads them, and a two-worker API restart takes about 2.2 s instead of about 11 s. The cache key is a hash of the dataset fingerprint, this config's hash, the engine version, the probability-model hash and the optimizer world parameters, so any change creates a new key and a stale file is never read. One process computes under a lock file while the others wait; a corrupt or mismatched file is recomputed. `/ready` reports `graph_metrics: cache | computed`. Loaded and computed stores are identical (`tests/test_p10_performance.py`).

## Direction and distances

Stored edge **u → v means v follows and engages with u**: influence flows from u to v, and the
edge weight p(u,v) is the activation probability (engine p_eff).

| Metric | Graph used | Why |
| --- | --- | --- |
| PageRank | **Reversed** (v → u, the endorsement direction), weighted by p | A follower passes rank to whoever it follows, so rank collects on creators followed by well-followed creators |
| Betweenness, closeness | Stored direction | Paths are the routes influence actually takes |
| Weighted paths | distance **d = −ln p** | The most probable influence path (largest product of p) becomes the shortest path (smallest sum of d). Probabilities are never used as distances. p = 1 maps to 1e−12, and p = 0 edges are dropped |

**Empirical check of the direction**: the rank correlation (Spearman) between each metric and the
engine's single-seed expected spread σ({v}) on the full graph is:

| Metric | Spearman ρ with σ({v}) |
| --- | --- |
| Out-strength (Σ p out) | 0.966 |
| Combined influence score | 0.950 |
| **PageRank, reversed (used)** | **0.939** |
| Out-degree | 0.937 |
| Closeness (weighted / hops) | 0.910 / 0.898 |
| Betweenness (weighted / hops) | 0.857 / 0.847 |
| PageRank on the stored direction (old) | 0.381 |

## Metrics (every node in the graph)

- **Degree**: in-degree, out-degree, total degree, degree centrality = (in + out)/(n − 1) (as
  `nx.degree_centrality`), weighted in-strength Σ p(u,v) over incoming edges, and out-strength
  Σ p(v,w) over outgoing edges.
- **PageRank**: α = 0.85, tol = 1e−10, max 500 iterations, weight p, on the reversed graph.
  Dangling nodes (creators who follow no one) redistribute rank uniformly. Values sum to 1.
- **Betweenness**: weighted (−ln p) and unweighted (hops), directed, normalised by (n−1)(n−2).
  Sampled with k = 200 sources and seed 42 (deterministic) when k < n, exact otherwise.
- **Closeness**: out-closeness (distances from the creator), with the Wasserman–Faust correction
  for unreachable nodes: C(v) = (r/s)·(r/(n−1)), where r is the number of creators reachable from
  v and s is the sum of their distances; C(v) = 0 if nothing is reachable. Given in hops and in
  −ln p distance. Computed with SciPy's C shortest paths; equal to
  `nx.closeness_centrality(G.reverse(), wf_improved=True)`.
- **Louvain communities**: python-louvain on the undirected projection with weight
  p(u,v) + p(v,u), seed 42, resolution 1.0 (`LOUVAIN_SEED`, `LOUVAIN_RESOLUTION`). Ids are
  relabelled so that 0 is the largest community. Modularity is returned with every result. The
  current graph has 108 communities and modularity 0.464; 70 of the communities are the 70
  isolated creators.

Each community carries grounded metadata only: size, active members, internal edges, edges in and
out of the community, and its top industries, niches and platforms with counts and shares. No names
are invented.

## Influence score (heuristic)

```
score = Σ_m w_m · normalised_m      default: 0.5·pagerank + 0.3·betweenness + 0.2·out_degree
```

- Inputs are min-max normalised over all nodes, so scores do not change with a request's filters.
- Weights must name scorable metrics: pagerank, betweenness, betweenness_unweighted, closeness,
  closeness_weighted, out_degree, in_degree, total_degree, out_strength or in_strength.
- Weights must be ≥ 0 and sum to 1; anything else returns HTTP 422.
- Any request can pass `score_weights=pagerank:0.4,closeness:0.3,out_strength:0.3`.
- Every node object returns the weights, the raw inputs, the normalised inputs and each metric's
  contribution separately.
- The score is labelled "heuristic centrality score (not propagation spread)". Expected
  propagation is reported separately as `expected_spread_singleton` = σ({v}) from the IC engine
  (200 worlds, seed 101).

## Rankings

`GET /api/v1/analytics/rankings`:

- `rank_by`: influence_score, pagerank, betweenness, betweenness_unweighted, closeness,
  closeness_weighted, degree, out_degree, in_degree, weighted_degree (= out_strength),
  in_strength, or expected_spread.
- Sorting and paging: `order` (asc/desc), `page`, `page_size` (≤ 200).
- Filters: `active_only` (default true), `industry`, `niche` (case-insensitive substring) and
  `community_id`.
- Each item has its position in the filtered list and its global rank (1224-style ties).

Top creators in the current dataset:

| Ranking | 1st | 2nd | 3rd |
| --- | --- | --- | --- |
| Influence score | user_3153 (1.000) | user_618 (0.764) | user_4120 (0.742) |
| PageRank | user_3153 | user_4120 | user_618 |
| Betweenness (weighted) | user_3153 | user_618 | user_4062 |
| Closeness | user_3153 | user_618 | user_4120 |
| Expected spread σ({v}) | user_3153 (6.97) | user_618 (5.98) | user_4120 (5.14) |

## Topology endpoints (real edges only)

| Endpoint | Returns |
| --- | --- |
| `GET /api/v1/graph/sample?max_nodes=120&hubs=5&rank_by=influence_score` | The top hubs (after filters), grown best-first along their most probable real edges. Every node is attached by a real edge. The current default sample has 120 nodes, 223 edges and 1 connected component |
| `GET /api/v1/graph/ego/{id}?radius=1..3&direction=both\|out\|in&max_nodes=60` | Ego graph, all incoming and outgoing relationships of the centre with their attributes, and the centre's full analytics object |
| `GET /api/v1/graph/community/{id}?max_nodes=150` | The community's top members by score, their induced edges, and the community metadata |
| `GET /api/v1/graph/neighbors/{id}?direction=&page=&page_size=` | Paginated incoming and outgoing neighbours, sorted by activation probability |

Each edge carries `source`, `target`, `activation_probability` (p_eff), `influence_probability`,
`reciprocal`, and the interaction attributes. Each node carries the stored `cost_quote`, real
degrees, PageRank, betweenness, closeness, community, influence score and σ({v}). Legacy keys
(`id`, `niche`, `followers`, `pagerank`, `engagement`, `community`, `cost`, `influence`, `weight`)
keep the current topology view working. The old placeholder formulas
(5000 + followers/1000 × 180 and 10 + PageRank × 80000) are gone.

Other endpoints: `GET /api/v1/analytics/nodes/{id}`, `GET /api/v1/analytics/communities`,
`GET /api/v1/analytics/communities/{id}`, and `GET /api/v1/analytics/summary` (dataset version,
config and hash, methods, timings, modularity).

## Validation (tests/test_analytics.py, tests/test_api_analytics.py)

- **Fixtures (star, chain, bridge, complete, disconnected, reciprocal)**: degree, strength,
  PageRank, exact weighted and unweighted betweenness, and hop and weighted closeness all equal
  NetworkX's values.
- **Closed forms**: star betweenness is 0 and hub closeness is 1; chain betweenness is
  3/12, 4/12, 3/12; the bridge node has the top betweenness; the complete graph is symmetric.
- **PageRank direction**: in a hub → leaves star, the hub ranks first on the reversed graph and
  last on the stored direction.
- **Weighted paths**: the probable two-hop path beats the improbable direct edge under −ln p,
  but not by hop count.
- **Louvain**: identical partitions on repeated runs; modularity equals
  `community.modularity`; the two bridged clusters are separated.
- **Full graph**: every node has finite, non-negative metrics; degrees and strengths equal the
  graph; sampled betweenness is reproducible; topology responses contain only real, induced
  edges; ego values match the graph; rankings are sorted, filtered and paginated; and the
  optimizers use the same partition object as the analytics endpoints.
