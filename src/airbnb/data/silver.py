"""Couche SILVER : une table propre et typée par snapshot + contrôles qualité.

bronze/<ville>/<date>/listings.csv.gz  ->  silver/listings/<ville>/<date>.parquet

- nettoyage (airbnb.data.build_dataset.clean_snapshot) : sélection des colonnes,
  conversion des types, équipements, retrait des annonces sans prix ;
- incrémental : un snapshot n'est retraité que si son archive bronze est plus
  récente que son fichier silver (ou si `--full`) ;
- contrôles qualité (attentes) consignés dans silver/_quality.csv et copiés dans
  reports/data_quality.csv (versionné) :
    * l'archive est lisible et contient l'identifiant et le prix,
    * part d'annonces avec prix (un snapshot sans aucun prix est signalé),
    * identifiants uniques et non nuls,
    * coordonnées dans la zone de la ville,
    * prix médian plausible (entre 20 et 600 €).

Usage : python -m airbnb.data.silver [--full]
"""
from __future__ import annotations

import argparse
import shutil
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from airbnb.config import ROOT, load_config
from airbnb.data.build_dataset import clean_snapshot
from airbnb.features.engineering import CITY_CENTERS

# Rayon (en degrés) autour du centre au-delà duquel une annonce est hors zone
CITY_RADIUS_DEG = {"paris": 0.25, "lyon": 0.45, "bordeaux": 0.6, "pays-basque": 1.0}


def silver_path(silver_dir: Path, city: str, date: str) -> Path:
    return silver_dir / "listings" / city / f"{date}.parquet"


def quality_checks(df: pd.DataFrame, city: str, stats: dict) -> dict:
    """Mesures + statut d'un snapshot nettoyé."""
    n = len(df)
    q = {**stats, "rows_silver": n,
         "pct_priced": round(100 * n / stats["rows_bronze"], 1) if stats.get("rows_bronze") else 0}
    if n:
        lat0, lon0 = CITY_CENTERS[city]
        r = CITY_RADIUS_DEG[city]
        out = (np.hypot(df["latitude"] - lat0, df["longitude"] - lon0) > r) | df["latitude"].isna()
        q["pct_out_of_area"] = round(100 * out.mean(), 2)
        q["price_median"] = float(df["price"].median())
    else:
        q["pct_out_of_area"] = np.nan
        q["price_median"] = np.nan

    issues = []
    if n == 0:
        issues.append("aucun prix publié")
    if stats.get("null_ids"):
        issues.append(f"{stats['null_ids']} id nuls")
    if stats.get("duplicated_ids"):
        issues.append(f"{stats['duplicated_ids']} id dupliqués")
    if n and q["pct_out_of_area"] > 1:
        issues.append(f"{q['pct_out_of_area']} % hors zone")
    if n and not 20 <= q["price_median"] <= 600:
        issues.append(f"prix médian {q['price_median']:.0f} €")
    q["status"] = "sans_prix" if n == 0 else ("alerte" if issues else "ok")
    q["issues"] = " ; ".join(issues)
    return q


def _process(args: tuple[str, str, str, str, bool]) -> dict:
    bronze, city, date, out, force = args
    bronze, out = Path(bronze), Path(out)
    row = {"city": city, "date": date}
    if not force and out.exists() and out.stat().st_mtime >= bronze.stat().st_mtime:
        return {**row, "action": "à jour"}
    stats: dict = {}
    try:
        df = clean_snapshot(bronze, city, date, stats)
    except Exception as e:  # archive illisible : signalée, sans bloquer le pipeline
        return {**row, "action": "erreur", "status": "erreur", "issues": str(e)[:200]}
    q = quality_checks(df, city, stats)
    out.parent.mkdir(parents=True, exist_ok=True)
    if len(df):
        df.to_parquet(out, index=False)
    elif out.exists():
        out.unlink()
    return {**row, "action": "traité", **q}


def build_silver(cfg: dict, force: bool = False,
                 report: Path | None = ROOT / "reports" / "data_quality.csv") -> pd.DataFrame:
    bronze_dir = ROOT / cfg["data"]["bronze_dir"]
    silver_dir = ROOT / cfg["data"]["silver_dir"]
    jobs = [(str(p), p.parent.parent.name, p.parent.name,
             str(silver_path(silver_dir, p.parent.parent.name, p.parent.name)), force)
            for p in sorted(bronze_dir.glob("*/*/listings.csv.gz"))]
    print(f"silver : {len(jobs)} snapshots bronze")
    with ProcessPoolExecutor() as pool:
        results = pd.DataFrame(list(pool.map(_process, jobs)))

    # Fusion avec le rapport précédent pour les snapshots déjà à jour
    qpath = silver_dir / "_quality.csv"
    done = results[results["action"] != "à jour"].drop(columns="action")
    if qpath.exists():
        old = pd.read_csv(qpath, dtype={"date": str})
        keep = old.merge(done[["city", "date"]], how="left", indicator=True)
        done = pd.concat([keep[keep["_merge"] == "left_only"].drop(columns="_merge"), done])
    quality = done.sort_values(["city", "date"]).reset_index(drop=True)
    quality.to_csv(qpath, index=False)
    if report is not None:  # copie versionnée du rapport qualité
        report.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(qpath, report)

    print(results["action"].value_counts().to_string())
    print(quality["status"].value_counts().to_string())
    alerts = quality[quality["status"].isin(["alerte", "erreur"])]
    if len(alerts):
        print("alertes qualité :\n" + alerts[["city", "date", "issues"]].to_string(index=False))
    return quality


def read_silver(cfg: dict) -> pd.DataFrame:
    """Toutes les tables silver concaténées (ordre ville, date)."""
    silver_dir = ROOT / cfg["data"]["silver_dir"]
    files = sorted((silver_dir / "listings").glob("*/*.parquet"),
                   key=lambda p: (p.parent.name, p.stem))
    return pd.concat([pd.read_parquet(p) for p in files], ignore_index=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="retraite tous les snapshots")
    args, _ = parser.parse_known_args()
    build_silver(load_config(), force=args.full)


if __name__ == "__main__":
    main()
