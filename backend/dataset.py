"""
GraphIQ dataset CLI (schema 2.x).

    python dataset.py generate [--seed 42] [--nodes 4500] [--config cfg.json] [--out DIR]
    python dataset.py validate [--data-dir DIR]
    python dataset.py stats    [--data-dir DIR] [--calibration]
    python dataset.py compare-legacy [--data-dir DIR]

`generate` never overwrites silently: existing CSVs that differ from the new
ones are copied to data/backups/<UTC timestamp>/ first. The original schema-1
dataset and its generator are kept in data/legacy/ (see data/legacy/README.md).

The generated network is SYNTHETIC. It is not real-world B2B data.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import networkx as nx  # noqa: E402
import pandas as pd  # noqa: E402

from graphiq_data import (  # noqa: E402
    GenerationConfig,
    build_graph,
    calibration_report,
    compute_graph_stats,
    generate_dataset,
    load_validated_graph,
    validate_dataset,
    write_dataset,
)


def cmd_generate(args) -> int:
    base = {}
    if args.config:
        with open(args.config, "r", encoding="utf-8") as f:
            base = json.load(f)
    cfg = GenerationConfig.from_dict(base)
    overrides = {}
    if args.seed is not None:
        overrides["seed"] = args.seed
    if args.nodes is not None:
        overrides["n_nodes"] = args.nodes
    if overrides:
        cfg = cfg.replace(**overrides)

    print(f"Generating synthetic dataset: seed={cfg.seed}, nodes={cfg.n_nodes}")
    nodes, edges = generate_dataset(cfg)
    G = build_graph(nodes, edges)
    report = validate_dataset(nodes, edges, cfg, G)
    print(report.summary())
    if not report.ok and not args.allow_invalid:
        print("Refusing to write a dataset that fails validation (use --allow-invalid to override).")
        return 1
    out = os.path.abspath(args.out)
    calibration = calibration_report(G, runs=200, rng_seed=cfg.seed)
    print("Calibration (Independent Cascade, 200 runs):", json.dumps(calibration))
    meta, backup = write_dataset(out, nodes, edges, cfg, report.status,
                                 backup_root=os.path.join(out, "data", "backups"),
                                 extra={"validation_summary": {"failed": [c.name for c in report.failures],
                                                               "warnings": [c.name for c in report.warnings]},
                                        "calibration": calibration})
    if backup:
        print(f"Previous CSVs differed and were backed up to: {backup}")
    print(f"Wrote {meta.num_nodes} nodes, {meta.num_edges} edges to {out}")
    print(f"dataset_version={meta.dataset_version}  fingerprint={meta.fingerprint}")
    return 0


def cmd_validate(args) -> int:
    bundle = load_validated_graph(args.data_dir, strict=False)
    print(bundle.validation.summary())
    print(json.dumps(bundle.metadata(), indent=2))
    return 0 if bundle.validation.ok else 1


def cmd_stats(args) -> int:
    bundle = load_validated_graph(args.data_dir, strict=False)
    out = {"metadata": bundle.metadata(), "stats": bundle.stats}
    if args.calibration:
        out["calibration"] = calibration_report(bundle.graph, runs=args.runs)
    print(json.dumps(out, indent=2, default=str))
    return 0


def legacy_graph(legacy_dir: str) -> nx.DiGraph:
    """Schema-1 dataset (node_id, weight, ...) built as the old main.py did."""
    n = pd.read_csv(os.path.join(legacy_dir, "b2b_nodes_v1.csv"))
    e = pd.read_csv(os.path.join(legacy_dir, "b2b_edges_v1.csv"))
    G = nx.DiGraph()
    G.add_nodes_from((r["node_id"], r) for r in n.astype(object).to_dict("records"))
    G.add_edges_from(zip(e["source"], e["target"], e.drop(columns=["source", "target"]).astype(object).to_dict("records")))
    return G


def cmd_compare_legacy(args) -> int:
    legacy = legacy_graph(os.path.join(HERE, "data", "legacy"))
    new = load_validated_graph(args.data_dir, strict=False).graph
    before = compute_graph_stats(legacy, prob_attr="weight", cost_attr="cost_quote", group_attrs=("niche",))
    after = compute_graph_stats(new)
    result = {"before": before, "after": after}
    if args.calibration:
        result["before_calibration"] = calibration_report(legacy, prob_attr="weight", runs=args.runs)
        result["after_calibration"] = calibration_report(new, runs=args.runs)
    print(json.dumps(result, indent=2, default=str))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="generate, validate and write the dataset")
    g.add_argument("--seed", type=int)
    g.add_argument("--nodes", type=int)
    g.add_argument("--config", help="JSON file with GenerationConfig overrides")
    g.add_argument("--out", default=HERE)
    g.add_argument("--allow-invalid", action="store_true")
    g.set_defaults(func=cmd_generate)

    for name, fn in (("validate", cmd_validate), ("stats", cmd_stats), ("compare-legacy", cmd_compare_legacy)):
        s = sub.add_parser(name)
        s.add_argument("--data-dir", default=HERE)
        if name != "validate":
            s.add_argument("--calibration", action="store_true", help="add Independent Cascade calibration")
            s.add_argument("--runs", type=int, default=200)
        s.set_defaults(func=fn)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
