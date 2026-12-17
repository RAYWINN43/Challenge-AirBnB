"""Fonctions partagées par les pages Streamlit."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

API_URL = os.getenv("API_URL")  # si défini, l'app passe par l'API FastAPI

CITY_LABELS = {"paris": "Paris", "lyon": "Lyon", "bordeaux": "Bordeaux",
               "pays-basque": "Pays Basque"}
CITY_COLORS = {"paris": "#257de0", "lyon": "#f47230", "bordeaux": "#00b894",
               "pays-basque": "#f2a600"}


@st.cache_resource
def load_model():
    import joblib
    return joblib.load(ROOT / "models" / "model.joblib")


@st.cache_data
def neighbourhoods() -> dict:
    p = ROOT / "models" / "neighbourhoods.json"
    return json.loads(p.read_text()) if p.exists() else {}


@st.cache_data
def load_metrics() -> dict:
    p = ROOT / "reports" / "metrics.json"
    return json.loads(p.read_text()) if p.exists() else {}


@st.cache_data
def load_test_predictions() -> pd.DataFrame:
    p = ROOT / "reports" / "test_predictions.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


@st.cache_data
def load_comparables() -> pd.DataFrame:
    p = ROOT / "data" / "processed" / "stream_events.parquet"
    cols = ["city", "latitude", "longitude", "price", "room_type", "accommodates",
            "bedrooms", "neighbourhood_cleansed"]
    return pd.read_parquet(p, columns=cols) if p.exists() else pd.DataFrame(columns=cols)


def predict(payload: dict) -> dict:
    if API_URL:
        import requests
        r = requests.post(f"{API_URL}/predict", json=payload, timeout=30)
        r.raise_for_status()
        return r.json()
    from airbnb.models.schema import ListingInput, to_frame
    m = load_model()
    df = to_frame([ListingInput(**payload)])
    lo, hi = m.predict_interval(df)
    return {"price": float(m.predict(df)[0]), "price_low": float(lo[0]),
            "price_high": float(hi[0]), "model_version": m.version,
            "explanation": m.explain(df)}
