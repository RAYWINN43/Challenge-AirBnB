"""Détection de dérive (data drift + performance) entre les données de référence
(test à l'entraînement) et les données récentes (flux streaming / nouveau snapshot).

- PSI (Population Stability Index) par feature numérique : < 0.1 stable,
  0.1–0.25 dérive modérée, > 0.25 dérive forte
- Dérive de performance : MAE récente vs MAE de test
- Décision : `retrain = True` si dérive forte sur une feature clé ou MAE +20 %

Usage : python -m airbnb.monitoring.drift  (écrit reports/drift_report.json)
"""
from __future__ import annotations

import json
import sqlite3

import joblib
import numpy as np
import pandas as pd

from airbnb.config import ROOT, load_config
from airbnb.features.engineering import add_features, filter_outliers

KEY_FEATURES = ["price", "accommodates", "bedrooms", "dist_center_km",
                "number_of_reviews", "availability_365", "minimum_nights", "n_amenities"]


def psi(ref: pd.Series, cur: pd.Series, bins: int = 10) -> float:
    ref, cur = ref.dropna().astype(float), cur.dropna().astype(float)
    if len(ref) < 50 or len(cur) < 50:
        return float("nan")
    edges = np.unique(np.quantile(ref, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    r = np.histogram(ref, edges)[0] / len(ref)
    c = np.histogram(cur, edges)[0] / len(cur)
    r, c = np.clip(r, 1e-4, None), np.clip(c, 1e-4, None)
    return float(np.sum((c - r) * np.log(c / r)))


def drift_report(ref: pd.DataFrame, cur: pd.DataFrame, test_mae: float | None = None,
                 cur_mae: float | None = None) -> dict:
    feats = {f: psi(ref[f], cur[f]) for f in KEY_FEATURES if f in ref and f in cur}
    # Dérive de composition : part de chaque ville (le PSI global y est sensible)
    mix = pd.DataFrame({"reference": ref["city"].value_counts(normalize=True),
                        "current": cur["city"].value_counts(normalize=True)}).fillna(0)
    # PSI par ville : sépare la vraie dérive d'un simple changement de mix
    by_city = {c: {f: psi(ref.loc[ref.city == c, f], cur.loc[cur.city == c, f])
                   for f in ("price", "dist_center_km", "accommodates")}
               for c in sorted(set(ref.city) & set(cur.city))}
    level = {f: ("forte" if v > 0.25 else "modérée" if v > 0.1 else "stable")
             for f, v in feats.items() if not np.isnan(v)}
    perf_drift = (test_mae is not None and cur_mae is not None and cur_mae > 1.2 * test_mae)
    return {"psi": feats, "level": level, "city_mix": mix.round(3).to_dict(),
            "psi_by_city": by_city, "test_mae": test_mae, "current_mae": cur_mae,
            "performance_drift": bool(perf_drift),
            "retrain": bool(perf_drift or any(v == "forte" for v in level.values()))}


def main():
    cfg = load_config()
    ref = pd.read_parquet(ROOT / "reports" / "reference_sample.parquet")
    model = joblib.load(ROOT / cfg["serving"]["model_path"])
    cur = pd.read_parquet(ROOT / cfg["data"]["processed_dir"] / "stream_events.parquet")
    cur, _ = filter_outliers(cur, cfg, model.price_bounds)
    cur = add_features(cur)
    cur_mae = None
    db = ROOT / "data" / "stream" / "predictions.db"
    if db.exists():
        with sqlite3.connect(db) as con:
            s = pd.read_sql("SELECT abs_err FROM predictions WHERE abs_err IS NOT NULL", con)
        cur_mae = float(s["abs_err"].mean()) if len(s) else None
    rep = drift_report(ref, cur, model.metrics.get("mae"), cur_mae)
    out = ROOT / "reports" / "drift_report.json"
    out.write_text(json.dumps(rep, indent=2, ensure_ascii=False))
    print(json.dumps(rep, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
