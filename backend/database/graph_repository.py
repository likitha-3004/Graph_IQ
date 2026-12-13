"""Read access to the validated graph dataset (the CSVs are the source of truth)."""
from __future__ import annotations

from graphiq_data import DatasetBundle, load_validated_graph


def load_dataset(data_dir: str, strict: bool = True) -> DatasetBundle:
    """Read, validate and build the graph once (raises DataValidationError in strict mode)."""
    return load_validated_graph(data_dir, strict=strict)
