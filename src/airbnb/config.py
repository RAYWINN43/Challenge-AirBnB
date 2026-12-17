"""Chargement de la configuration et chemins du projet."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


@lru_cache
def load_config(path: str | Path | None = None) -> dict:
    path = Path(path) if path else ROOT / "configs" / "config.yaml"
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # Surcharges par variables d'environnement (Docker / CI)
    if os.getenv("KAFKA_BOOTSTRAP"):
        cfg["serving"]["kafka_bootstrap"] = os.environ["KAFKA_BOOTSTRAP"]
    if os.getenv("MLFLOW_TRACKING_URI"):
        cfg["mlflow"]["tracking_uri"] = os.environ["MLFLOW_TRACKING_URI"]
    return cfg
