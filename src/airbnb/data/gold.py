"""Couche GOLD : tables prêtes à l'emploi, construites à partir de la couche silver.

- gold/listings_model.parquet  : observations dédoublonnées pour l'entraînement
                                 (colonne is_holdout = période "future")
- gold/stream_events.parquet   : la période future seule, rejouée par le flux Kafka
                                 et utilisée comme annonces comparables par l'app
- gold/kpi_city_snapshot.parquet : indicateurs par ville et snapshot (nombre
                                 d'annonces, prix médian et quartiles, part de
                                 logements entiers, capacité moyenne)
- gold/kpi_neighbourhood.parquet : prix médian et volume par quartier sur les
                                 12 derniers mois
- gold/_lineage.json           : nombre de lignes de chaque couche et date de build

Usage : python -m airbnb.data.gold
"""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import pandas as pd

from airbnb.config import ROOT, load_config
from airbnb.data.build_dataset import deduplicate
from airbnb.data.silver import read_silver


def kpi_city_snapshot(silver: pd.DataFrame) -> pd.DataFrame:
    g = silver.groupby(["city", "snapshot_date"])
    return pd.DataFrame({
        "n_listings": g.size(),
        "price_median": g["price"].median(),
        "price_q1": g["price"].quantile(0.25),
        "price_q3": g["price"].quantile(0.75),
        "pct_entire": g["room_type"].apply(lambda s: 100 * (s == "Entire home/apt").mean()),
        "accommodates_mean": g["accommodates"].mean(),
    }).reset_index()


def kpi_neighbourhood(silver: pd.DataFrame) -> pd.DataFrame:
    last = silver.groupby("city")["snapshot_date"].transform("max")
    recent = silver[silver["snapshot_date"] > last - pd.DateOffset(months=12)]
    recent = recent[recent["price"].between(10, 2000)]
    return (recent.groupby(["city", "neighbourhood_cleansed"])
            .agg(n_listings=("id", "nunique"), price_median=("price", "median"),
                 latitude=("latitude", "median"), longitude=("longitude", "median"))
            .reset_index().sort_values(["city", "price_median"], ascending=[True, False]))


def build_gold(cfg: dict, *, local_catalog: pd.DataFrame | None = None) -> dict:
    gold_dir = ROOT / cfg["data"]["gold_dir"]
    gold_dir.mkdir(parents=True, exist_ok=True)
    if local_catalog is None:
        silver = read_silver(cfg)
    else:
        # Ne jamais réintroduire des fichiers d'une ancienne exécution.
        folder = ROOT / cfg["data"]["silver_dir"] / "local"
        silver = pd.concat([pd.read_parquet(folder / row.city / f"{row.date}.parquet")
                            for row in local_catalog.itertuples() if row.rows_silver],
                           ignore_index=True)

    model = deduplicate(silver, cfg["data"]["holdout_from"])
    stream = model[model["is_holdout"]]
    tables = {
        "listings_model": model,
        "stream_events": stream,
        "kpi_city_snapshot": kpi_city_snapshot(silver),
        "kpi_neighbourhood": kpi_neighbourhood(silver),
    }
    for name, df in tables.items():
        df.to_parquet(gold_dir / f"{name}.parquet", index=False)

    catalog = ROOT / cfg["data"]["bronze_dir"] / "_catalog.csv"
    bronze_files = (len(local_catalog) if local_catalog is not None
                    else len(pd.read_csv(catalog)) if catalog.exists() else None)
    lineage = {
        "built_at": dt.datetime.now().isoformat(timespec="seconds"),
        "bronze": {"archives": bronze_files},
        "silver": {"snapshots": int(silver.groupby(["city", "snapshot_date"]).ngroups),
                   "rows": len(silver)},
        "gold": {name: len(df) for name, df in tables.items()},
        "holdout_from": cfg["data"]["holdout_from"],
    }
    (gold_dir / "_lineage.json").write_text(json.dumps(lineage, indent=2, ensure_ascii=False))
    print(f"gold : silver {len(silver):,} lignes -> {len(model):,} après dédoublonnage "
          f"(dont {len(stream):,} pour le flux)")
    return lineage


def read_lineage(gold_dir: Path) -> dict:
    p = gold_dir / "_lineage.json"
    return json.loads(p.read_text()) if p.exists() else {}


def main() -> None:
    build_gold(load_config())


if __name__ == "__main__":
    main()
