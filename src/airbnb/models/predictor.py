"""Objet de prédiction sérialisable : TOUT ce qu'il faut pour passer d'une annonce
brute à un prix, sans dépendre du code d'entraînement.

Le même objet est utilisé par l'API FastAPI, l'app Streamlit et le consumer Kafka
-> aucune divergence train/serving (training-serving skew).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from airbnb.features.engineering import GeoKNNPrice, HostPrice, add_features, to_model_matrix


@dataclass
class PricePredictor:
    models: dict                  # nom -> modèle entraîné (prédit log1p(prix))
    weights: dict                 # nom -> poids dans l'ensemble
    feature_cols: list[str]
    categories: dict
    knn: GeoKNNPrice
    host: HostPrice
    defaults: dict                # ville -> {feature: médiane} pour les champs absents
    price_bounds: dict
    metrics: dict = field(default_factory=dict)
    version: str = "dev"

    def _prepare(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        if "snapshot_date" not in df:
            df["snapshot_date"] = pd.Timestamp.today().normalize()
        if "id" not in df:
            df["id"] = -1
        for col in ("host_id", "first_review_days", "last_review_days", "reviews_per_month"):
            if col not in df:  # nouvelle annonce : pas d'historique
                df[col] = np.nan
        # Valeurs par défaut (médiane de la ville) UNIQUEMENT pour les champs absents
        # (formulaire de l'app). Un NaN présent est laissé tel quel : c'est ainsi que
        # les modèles l'ont vu à l'entraînement (sinon écart train / production).
        missing = [c for c in self.defaults["_global"] if c not in df]
        for col in missing:
            df[col] = [self.defaults.get(c, self.defaults["_global"]).get(col, np.nan)
                       for c in df["city"]]
        df = add_features(df)
        df = pd.concat([df, self.knn.transform(df), self.host.transform(df)], axis=1)
        return to_model_matrix(df, self.feature_cols, self.categories)

    def predict_log(self, df: pd.DataFrame) -> np.ndarray:
        X = self._prepare(df)
        total = sum(self.weights.values())
        return sum(w * _predict(self.models[n], X) for n, w in self.weights.items()) / total

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return np.expm1(self.predict_log(df))

    def predict_interval(self, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        """Fourchette basée sur les quantiles des résidus (log) du jeu de test."""
        p = self.predict_log(df)
        lo, hi = self.metrics.get("resid_q10", -0.2), self.metrics.get("resid_q90", 0.2)
        return np.expm1(p + lo), np.expm1(p + hi)

    def explain(self, df: pd.DataFrame, top: int = 8) -> list[dict]:
        """Contributions SHAP (LightGBM pred_contrib) de la 1re ligne, en % du prix."""
        if "lightgbm" not in self.models:
            return []
        X = self._prepare(df.iloc[:1])
        contrib = self.models["lightgbm"].predict(X, pred_contrib=True)[0]
        s = pd.Series(contrib[:-1], index=self.feature_cols)
        s = s.reindex(s.abs().sort_values(ascending=False).index)[:top]
        return [{"feature": k, "effect_pct": float(np.expm1(v) * 100)} for k, v in s.items()]


def _predict(model, X: pd.DataFrame) -> np.ndarray:
    name = type(model).__name__
    if name.startswith("CatBoost"):
        Xc = X.copy()
        for c in Xc.select_dtypes("category"):
            Xc[c] = Xc[c].astype(str)
        return model.predict(Xc)
    return model.predict(X)
