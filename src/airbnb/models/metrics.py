"""Métriques en euros (lisibles pour le métier) calculées sur l'échelle prix réelle."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def regression_report(y_true, y_pred) -> dict:
    y_true, y_pred = np.asarray(y_true, float), np.asarray(y_pred, float)
    ape = np.abs(y_pred - y_true) / np.clip(y_true, 1, None)
    return {
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "r2": float(r2_score(y_true, y_pred)),
        "r2_log": float(r2_score(np.log1p(y_true), np.log1p(np.clip(y_pred, 0, None)))),
        "mape": float(ape.mean() * 100),
        "mdape": float(np.median(ape) * 100),
        "within_10pct": float((ape <= 0.10).mean() * 100),
        "within_20pct": float((ape <= 0.20).mean() * 100),
    }
