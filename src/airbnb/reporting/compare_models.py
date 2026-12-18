"""Comparer deux modèles sur les mêmes annonces jamais vues (snapshots de décembre 2026).

Usage : python -m airbnb.reporting.compare_models AUTRE_MODELE.joblib [--label NOM]
Écrit reports/model_comparison.json. Le modèle de référence est models/model.joblib
(198 snapshots) ; l'autre, par exemple celui entraîné sur les 16 CSV de dataset/
(`git show 3556e6b:models/model.joblib > autre.joblib`).
"""
from __future__ import annotations

import argparse
import json

import joblib
import numpy as np
import pandas as pd

from airbnb.config import ROOT, load_config
from airbnb.features.engineering import filter_outliers
from airbnb.models.metrics import regression_report


def evaluate(model, events: pd.DataFrame) -> dict:
    y = events.price.to_numpy()
    pred = model.predict(events.copy())
    out = {k: round(float(v), 3) for k, v in regression_report(y, pred).items()}
    out["by_city"] = {
        city: {"mae": round(float(np.mean(np.abs(pred[m] - y[m]))), 2),
               "mdape": round(float(np.median(np.abs(pred[m] - y[m]) / y[m] * 100)), 2)}
        for city in sorted(events.city.unique()) for m in [(events.city == city).to_numpy()]}
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("other")
    ap.add_argument("--label", default="16 relevés (dataset/)")
    args = ap.parse_args(argv)
    cfg = load_config()
    ref = joblib.load(ROOT / cfg["serving"]["model_path"])
    other = joblib.load(args.other)
    events = pd.read_parquet(ROOT / cfg["data"]["gold_dir"] / "stream_events.parquet")
    events, _ = filter_outliers(events, cfg, ref.price_bounds)  # mêmes annonces pour les deux
    report = {
        "test": {"source": "stream_events.parquet (snapshots de décembre 2026)",
                 "n": len(events), "jamais_vu_par": "les deux modèles"},
        "198 snapshots (models/model.joblib)": evaluate(ref, events),
        args.label: evaluate(other, events),
    }
    out = ROOT / "reports" / "model_comparison.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
