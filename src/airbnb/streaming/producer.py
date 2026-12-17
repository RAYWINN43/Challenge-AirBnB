"""Producer : rejoue les annonces du dernier mois (holdout, jamais vues par le modèle)
comme un flux temps réel d'annonces publiées sur la plateforme -> topic Kafka `listings`.

Usage :
  python -m airbnb.streaming.producer --city paris --rate 50
  python -m airbnb.streaming.producer --all --rate 200 --limit 5000
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import pandas as pd

from airbnb.config import ROOT, load_config
from airbnb.features.engineering import filter_outliers


def load_events(cities: list[str] | None, limit: int, seed: int = 0,
                bounds: dict | None = None) -> pd.DataFrame:
    """Annonces du mois de holdout (jamais vues à l'entraînement), dans un ordre aléatoire.

    `bounds` : bornes de prix par ville apprises à l'entraînement -> même périmètre que
    l'évaluation (sinon la MAE du flux n'est pas comparable à celle du test).
    """
    path = ROOT / load_config()["data"]["gold_dir"] / "stream_events.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} absent : lancer `make train` d'abord")
    df = pd.read_parquet(path)
    c = load_config()["cleaning"]  # mêmes règles métier qu'à l'entraînement
    df = df[df["price"].between(c["min_price"], c["max_price"])]
    if bounds:
        df, _ = filter_outliers(df, load_config(), bounds)
    if cities:
        df = df[df["city"].isin(cities)]
    df = df.sample(frac=1, random_state=seed)
    return df.head(limit) if limit else df


def to_records(df: pd.DataFrame) -> list[dict]:
    df = df.replace({np.nan: None})
    df["snapshot_date"] = df["snapshot_date"].astype(str)
    if "stay_date" in df:
        df["stay_date"] = df["stay_date"].fillna(df["snapshot_date"]).astype(str)
    return df.to_dict(orient="records")


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--city", default="paris")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--rate", type=float, default=50, help="messages / seconde")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--bootstrap", default=cfg["serving"]["kafka_bootstrap"])
    args = ap.parse_args()

    from kafka import KafkaProducer
    producer = KafkaProducer(bootstrap_servers=args.bootstrap,
                             value_serializer=lambda v: json.dumps(v, default=str).encode(),
                             key_serializer=lambda k: str(k).encode(), linger_ms=20)
    cities = None if args.all else [args.city]
    import joblib
    bounds = joblib.load(ROOT / cfg["serving"]["model_path"]).price_bounds
    records = to_records(load_events(cities, args.limit, bounds=bounds))
    print(f"envoi de {len(records)} annonces sur '{cfg['serving']['topic_in']}' à {args.rate}/s")
    t0 = time.time()
    for i, rec in enumerate(records, 1):
        rec["event_ts"] = time.time()
        producer.send(cfg["serving"]["topic_in"], key=rec["id"], value=rec)
        # cadence régulière
        delay = t0 + i / args.rate - time.time()
        if delay > 0:
            time.sleep(delay)
        if i % 500 == 0:
            print(f"  {i} envoyés")
    producer.flush()
    print("terminé")


if __name__ == "__main__":
    main()
