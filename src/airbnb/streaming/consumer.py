"""Consumer : score en continu les annonces du topic `listings`.

Pour chaque micro-batch (N messages ou T secondes) :
  1. prédiction avec le même PricePredictor que l'API (pas de skew train/serving)
  2. publication sur le topic `price-predictions`
  3. stockage SQLite (data/stream/predictions.db) -> dashboard Streamlit
  4. métriques Prometheus (débit, latence, MAE glissante) sur :8001/metrics
  5. alerte si la MAE glissante dépasse le seuil -> déclencheur de réentraînement

Modes :
  python -m airbnb.streaming.consumer                 # Kafka
  python -m airbnb.streaming.consumer --local --rate 100   # sans Kafka (démo)
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
from collections import deque
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from prometheus_client import Counter, Gauge, Histogram, start_http_server

from airbnb.config import ROOT, load_config

DB_PATH = ROOT / "data" / "stream" / "predictions.db"

MSG = Counter("stream_messages_total", "Annonces scorées", ["city"])
LAT = Histogram("stream_batch_latency_seconds", "Latence de scoring d'un micro-batch")
MAE = Gauge("stream_rolling_mae_eur", "MAE glissante (500 dernières annonces)")
MDAPE = Gauge("stream_rolling_mdape_pct", "Erreur relative médiane glissante (%)")
ALERT = Gauge("stream_drift_alert", "1 si la MAE glissante dépasse le seuil")


def init_db(path: Path = DB_PATH) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False)
    con.execute("""CREATE TABLE IF NOT EXISTS predictions (
        ts REAL, id INTEGER, city TEXT, room_type TEXT, neighbourhood TEXT,
        latitude REAL, longitude REAL, accommodates REAL, price REAL, pred REAL,
        abs_err REAL, latency_ms REAL, model_version TEXT)""")
    con.commit()
    return con


class StreamScorer:
    def __init__(self, model_path: Path, alert_mae: float, window: int = 500):
        self.model = joblib.load(model_path)
        self.errors: deque = deque(maxlen=window)
        self.rel: deque = deque(maxlen=window)
        self.alert_mae = alert_mae
        self.con = init_db()

    def score(self, records: list[dict]) -> list[dict]:
        t0 = time.perf_counter()
        df = pd.DataFrame(records)
        pred = self.model.predict(df)
        lat_ms = (time.perf_counter() - t0) * 1000
        LAT.observe(lat_ms / 1000)
        out = []
        for rec, p in zip(records, pred):
            price = rec.get("price")
            err = abs(p - price) if price else None
            if err is not None:
                self.errors.append(err)
                self.rel.append(err / max(price, 1))
            MSG.labels(rec.get("city", "?")).inc()
            out.append({"ts": time.time(), "id": rec.get("id"), "city": rec.get("city"),
                        "room_type": rec.get("room_type"),
                        "neighbourhood": rec.get("neighbourhood_cleansed"),
                        "latitude": rec.get("latitude"), "longitude": rec.get("longitude"),
                        "accommodates": rec.get("accommodates"), "price": price,
                        "pred": float(p), "abs_err": err, "latency_ms": lat_ms / len(records),
                        "model_version": self.model.version})
        if self.errors:
            mae = float(np.mean(self.errors))
            MAE.set(mae)
            MDAPE.set(float(np.median(self.rel) * 100))
            ALERT.set(int(mae > self.alert_mae))
        pd.DataFrame(out).to_sql("predictions", self.con, if_exists="append", index=False)
        return out


def run_kafka(scorer: StreamScorer, cfg: dict, batch: int, max_wait: float):
    from kafka import KafkaConsumer, KafkaProducer
    s = cfg["serving"]
    consumer = KafkaConsumer(s["topic_in"], bootstrap_servers=s["kafka_bootstrap"],
                             group_id="price-scorer", auto_offset_reset="earliest",
                             value_deserializer=lambda b: json.loads(b.decode()))
    producer = KafkaProducer(bootstrap_servers=s["kafka_bootstrap"],
                             value_serializer=lambda v: json.dumps(v, default=str).encode())
    print(f"en écoute sur '{s['topic_in']}' -> '{s['topic_out']}'")
    while True:
        polled = consumer.poll(timeout_ms=int(max_wait * 1000), max_records=batch)
        records = [m.value for msgs in polled.values() for m in msgs]
        if not records:
            continue
        for res in scorer.score(records):
            producer.send(s["topic_out"], value=res)
        print(f"{len(records):4d} annonces scorées | MAE glissante = {MAE._value.get():.1f}€")


def run_local(scorer: StreamScorer, rate: float, batch: int, limit: int):
    """Simulation du flux sans broker : même logique de micro-batch."""
    from airbnb.streaming.producer import load_events, to_records
    records = to_records(load_events(None, limit, bounds=scorer.model.price_bounds))
    print(f"simulation locale : {len(records)} annonces à {rate}/s")
    for i in range(0, len(records), batch):
        chunk = records[i:i + batch]
        scorer.score(chunk)
        print(f"{i + len(chunk):6d} | MAE glissante = {MAE._value.get():.1f}€")
        time.sleep(len(chunk) / rate)


def main():
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--local", action="store_true", help="sans Kafka")
    ap.add_argument("--rate", type=float, default=100)
    ap.add_argument("--batch", type=int, default=50)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--max-wait", type=float, default=1.0)
    ap.add_argument("--metrics-port", type=int, default=8001)
    ap.add_argument("--alert-mae", type=float, default=80.0)
    ap.add_argument("--reset", action="store_true", help="vide la base de prédictions")
    args = ap.parse_args()

    if args.reset and DB_PATH.exists():
        DB_PATH.unlink()
    start_http_server(args.metrics_port)
    scorer = StreamScorer(ROOT / cfg["serving"]["model_path"], args.alert_mae)
    if args.local:
        run_local(scorer, args.rate, args.batch, args.limit)
    else:
        run_kafka(scorer, cfg, args.batch, args.max_wait)


if __name__ == "__main__":
    main()
