"""Shared contract models and stdlib utilities for Data Storage Optimization."""
from pathlib import Path

from .utils import (
    SAFE_DERIVED_REL_PATH_RE,
    WHISPER_DEVICES,
    WHISPER_MODEL_LABELS,
    WHISPER_MODEL_REPOS,
    WHISPER_MODELS,
    is_safe_rel_path,
    load_thresholds,
    normalise_text,
    phash_distance,
    text_sha256,
    write_json_atomic,
)

CONTRACT_VERSION = "1.0"
SAVINGS_FORMULA = "Savings % = (O − A) / O × 100"
THRESHOLDS_PATH = Path(__file__).resolve().parents[2] / "thresholds.json"

__all__ = [
    "CONTRACT_VERSION",
    "SAVINGS_FORMULA",
    "THRESHOLDS_PATH",
    "SAFE_DERIVED_REL_PATH_RE",
    "WHISPER_DEVICES",
    "WHISPER_MODEL_LABELS",
    "WHISPER_MODEL_REPOS",
    "WHISPER_MODELS",
    "is_safe_rel_path",
    "load_thresholds",
    "normalise_text",
    "phash_distance",
    "text_sha256",
    "write_json_atomic",
]
