"""Données synthétiques réalistes + mini-modèle entraîné à la volée (CI sans données)."""
import gzip
import json

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
import pytest

from airbnb.config import load_config
from airbnb.data.build_dataset import AMENITIES, clean_snapshot
from airbnb.features.engineering import (
    CATEGORICAL,
    GeoKNNPrice,
    HostPrice,
    add_features,
    filter_outliers,
    to_model_matrix,
)
from airbnb.models.predictor import PricePredictor

CENTERS = {"paris": (48.8566, 2.3522), "lyon": (45.764, 4.8357)}


def raw_listings(n=600, seed=0, city="paris") -> pd.DataFrame:
    """Lignes au format brut Inside Airbnb (prix '$1,234.00', 't'/'f', amenities JSON...)."""
    rng = np.random.default_rng(seed)
    lat0, lon0 = CENTERS[city]
    acc = rng.integers(1, 8, n)
    lat = lat0 + rng.normal(0, 0.02, n)
    lon = lon0 + rng.normal(0, 0.03, n)
    dist = np.hypot(lat - lat0, lon - lon0)
    room = rng.choice(["Entire home/apt", "Private room"], n, p=[0.8, 0.2])
    price = (40 + 25 * acc) * np.exp(-4 * dist) * np.where(room == "Private room", 0.5, 1)
    price = price * rng.lognormal(0, 0.15, n)
    am_pool = ["Wifi", "Kitchen", "Washer", "Elevator", "Pool", "Air conditioning", "TV"]
    return pd.DataFrame({
        "id": np.arange(n) + seed * 100_000, "host_id": rng.integers(0, n // 3, n),
        "last_scraped": "2026-06-15", "name": "Appartement", "description": "Bel appartement",
        "host_since": "2018-05-01", "host_response_time": "within an hour",
        "host_response_rate": "100%", "host_acceptance_rate": "95%",
        "host_is_superhost": rng.choice(["t", "f"], n), "host_listings_count": 1,
        "host_total_listings_count": 1, "host_has_profile_pic": "t",
        "host_identity_verified": "t", "neighbourhood_cleansed": rng.choice(["A", "B", "C"], n),
        "latitude": lat, "longitude": lon,
        "property_type": np.where(room == "Private room", "Private room in rental unit",
                                  "Entire rental unit"),
        "room_type": room, "accommodates": acc, "bathrooms": np.nan,
        "bathrooms_text": rng.choice(["1 bath", "1.5 baths", "1 shared bath", "Half-bath"], n),
        "bedrooms": np.maximum(1, acc // 2), "beds": acc // 2 + 1,
        "amenities": [json.dumps(list(rng.choice(am_pool, 4, replace=False))) for _ in range(n)],
        "price": [f"${p:,.2f}" for p in price],
        "minimum_nights": 2, "maximum_nights": 365, "has_availability": "t",
        "availability_30": 10, "availability_60": 20, "availability_90": 30,
        "availability_365": rng.integers(0, 365, n), "number_of_reviews": rng.integers(0, 200, n),
        "number_of_reviews_ltm": 5, "number_of_reviews_l30d": 1,
        "first_review": "2020-01-01", "last_review": "2026-05-01",
        "review_scores_rating": 4.7, "review_scores_accuracy": 4.7,
        "review_scores_cleanliness": 4.7, "review_scores_checkin": 4.8,
        "review_scores_communication": 4.8, "review_scores_location": 4.8,
        "review_scores_value": 4.6, "license": "7510112345678", "instant_bookable": "f",
        "calculated_host_listings_count": 1, "reviews_per_month": 1.2,
    })


@pytest.fixture(scope="session")
def raw_csv(tmp_path_factory):
    p = tmp_path_factory.mktemp("raw") / "listings.csv.gz"
    with gzip.open(p, "wt") as f:
        raw_listings().to_csv(f, index=False)
    return p


@pytest.fixture(scope="session")
def clean_df(raw_csv):
    a = clean_snapshot(raw_csv, "paris", "2026-06-15")
    p2 = raw_csv.parent / "lyon.csv.gz"
    with gzip.open(p2, "wt") as f:
        raw_listings(400, seed=1, city="lyon").to_csv(f, index=False)
    b = clean_snapshot(p2, "lyon", "2026-06-15")
    return pd.concat([a, b], ignore_index=True)


@pytest.fixture(scope="session")
def predictor(clean_df, tmp_path_factory):
    cfg = load_config()
    df, bounds = filter_outliers(clean_df, cfg)
    df = add_features(df)
    y = np.log1p(df["price"].to_numpy())
    knn, host = GeoKNNPrice(10).fit(df, y), HostPrice().fit(df, y)
    df = pd.concat([df, GeoKNNPrice(10).oof_transform(df, y), HostPrice().oof_transform(df, y)],
                   axis=1)
    feats = [c for c in df.columns
             if c not in {"id", "host_id", "price", "snapshot_date", "stay_date"}]
    cats = {c: sorted(df[c].dropna().astype(str).unique().tolist()) for c in CATEGORICAL}
    X = to_model_matrix(df, feats, cats)
    model = lgb.LGBMRegressor(n_estimators=80, num_leaves=15, verbose=-1).fit(X, y)
    defaults = {"_global": df[["bedrooms", "beds", "bathrooms", "minimum_nights"]]
                .median().to_dict()}
    p = PricePredictor(models={"lightgbm": model}, weights={"lightgbm": 1.0}, feature_cols=feats,
                       categories=cats, knn=knn, host=host, defaults=defaults,
                       price_bounds=bounds, metrics={"mae": 20.0, "resid_q10": -0.2,
                                                     "resid_q90": 0.2}, version="test")
    path = tmp_path_factory.mktemp("model") / "model.joblib"
    joblib.dump(p, path)
    return p, path


__all__ = ["AMENITIES"]
