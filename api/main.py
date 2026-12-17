"""API de prédiction du prix d'une nuitée Airbnb (FastAPI).

Endpoints :
  GET  /health            état + version du modèle
  GET  /model-info        métriques de test, features, poids de l'ensemble
  POST /predict           une annonce -> prix, fourchette, explication
  POST /predict/batch     plusieurs annonces
  POST /reload            recharge le modèle (après réentraînement)
  GET  /metrics           métriques Prometheus (latence, volume, prix prédits)

Lancement : uvicorn api.main:app --reload
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import joblib
from fastapi import FastAPI, HTTPException
from prometheus_client import Histogram
from prometheus_fastapi_instrumentator import Instrumentator
from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from airbnb.models.schema import ListingInput, to_frame  # noqa: E402


def model_path() -> Path:
    return Path(os.getenv("MODEL_PATH", ROOT / "models" / "model.joblib"))


def pred_log() -> Path:
    return Path(os.getenv("PRED_LOG", ROOT / "data" / "serving" / "predictions.jsonl"))


PRICE_HIST = Histogram("predicted_price_eur", "Prix prédits (€)",
                       buckets=(25, 50, 75, 100, 150, 200, 300, 500, 1000, 2000))
LATENCY = Histogram("model_inference_seconds", "Temps d'inférence du modèle")

app = FastAPI(title="Airbnb Price AI", version="1.0",
              description="Prédit le prix d'une nuitée Airbnb (Paris, Lyon, Bordeaux, Pays Basque)")
Instrumentator().instrument(app).expose(app)
_state: dict = {}


def load_model():
    path = model_path()
    if not path.exists():
        raise RuntimeError(f"Modèle introuvable : {path} (lancer `make train`)")
    _state["model"] = joblib.load(path)
    _state["loaded_at"] = time.strftime("%Y-%m-%d %H:%M:%S")


def model():
    if "model" not in _state:
        load_model()
    return _state["model"]


class Prediction(BaseModel):
    price: float
    price_low: float
    price_high: float
    currency: str = "EUR"
    model_version: str
    explanation: list[dict] = []


def _log(inputs: list[dict], prices) -> None:
    log = pred_log()
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as f:
        for i, p in zip(inputs, prices):
            f.write(json.dumps({"ts": time.time(), **i, "pred": float(p)}, default=str) + "\n")


def _predict(items: list[ListingInput], explain: bool) -> list[Prediction]:
    m = model()
    df = to_frame(items)
    t0 = time.perf_counter()
    price = m.predict(df)
    lo, hi = m.predict_interval(df)
    LATENCY.observe(time.perf_counter() - t0)
    for p in price:
        PRICE_HIST.observe(float(p))
    _log([i.model_dump() for i in items], price)
    out = []
    for k in range(len(items)):
        expl = m.explain(df.iloc[[k]]) if explain else []
        out.append(Prediction(price=round(float(price[k]), 2), price_low=round(float(lo[k]), 2),
                              price_high=round(float(hi[k]), 2), model_version=m.version,
                              explanation=expl))
    return out


@app.get("/health")
def health():
    try:
        m = model()
        return {"status": "ok", "model_version": m.version, "loaded_at": _state["loaded_at"]}
    except Exception as e:
        return {"status": "error", "detail": str(e)}


@app.get("/model-info")
def model_info():
    m = model()
    return {"version": m.version, "weights": m.weights, "metrics": m.metrics,
            "n_features": len(m.feature_cols), "features": m.feature_cols}


@app.post("/predict", response_model=Prediction)
def predict(listing: ListingInput, explain: bool = True):
    try:
        return _predict([listing], explain)[0]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e


@app.post("/predict/batch", response_model=list[Prediction])
def predict_batch(listings: list[ListingInput]):
    if len(listings) > 5000:
        raise HTTPException(413, "5000 annonces max par appel")
    return _predict(listings, explain=False)


@app.post("/reload")
def reload_model():
    load_model()
    return health()
