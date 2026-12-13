# Legacy dataset (schema 1)

Unmodified copies of the dataset and scripts as they were before the Phase 1 dataset
reconstruction (8 December 2026). `SHA256SUMS` lists their checksums.

Phase 8 removed `import_neo4j_v1.py` (Neo4j is no longer part of the stack) and
redacted the default credentials that `main_v1.py` carried (they are marked
`<redacted in Phase 8>`), so its checksum in `SHA256SUMS` was updated. The
originals remain in git history only.

| File | Was |
| --- | --- |
| `b2b_nodes_v1.csv` | `backend/b2b_nodes.csv` (4,500 nodes) |
| `b2b_edges_v1.csv` | `backend/b2b_edges.csv` (17,984 edges) |
| `dataset_v1.py` | `backend/dataset.py` (three generation scripts in one file) |
| `run_b2b_v1.py`, `main_v1.py` | the scripts before they moved to the shared graph builder |

Why it was replaced (see the codebase audit, issues D-01 to D-07):

- every edge ran from a lower to a higher id, so the graph was a DAG with in-degree 4 for 4,495 nodes;
- the B2B niches were overwritten with consumer-platform labels;
- `weight` (the influence probability) was random and unrelated to the interaction columns (correlation ≈ 0.01);
- 83.7% of creators cost exactly ₹5,000;
- no reciprocal relationships existed.

To compare it with the current dataset: `python dataset.py compare-legacy --calibration`.

To restore it (for reference only; the API now expects schema 2 and will refuse it):

```bash
cp data/legacy/b2b_nodes_v1.csv b2b_nodes.csv
cp data/legacy/b2b_edges_v1.csv b2b_edges.csv
```
