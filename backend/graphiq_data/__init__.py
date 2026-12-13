"""
graphiq_data: synthetic dataset generation, validation and graph construction
for GraphIQ. The dataset it produces is synthetic and must not be presented as
real-world B2B data.
"""
from .config import SCHEMA_VERSION, GenerationConfig
from .generator import generate_dataset
from .graph_builder import (
    DatasetBundle,
    DataValidationError,
    build_graph,
    default_data_dir,
    load_validated_graph,
)
from .io import fingerprint_bytes, frames_to_csv_bytes, read_frames, write_dataset
from .probability import influence_probability
from .stats import calibration_report, compute_graph_stats, ic_spread
from .validation import ValidationReport, validate_dataset

__all__ = [
    "SCHEMA_VERSION",
    "GenerationConfig",
    "generate_dataset",
    "DatasetBundle",
    "DataValidationError",
    "build_graph",
    "default_data_dir",
    "load_validated_graph",
    "fingerprint_bytes",
    "frames_to_csv_bytes",
    "read_frames",
    "write_dataset",
    "influence_probability",
    "calibration_report",
    "compute_graph_stats",
    "ic_spread",
    "ValidationReport",
    "validate_dataset",
]
