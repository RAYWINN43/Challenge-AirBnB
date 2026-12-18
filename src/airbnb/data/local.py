"""Comparaisons de relevés à partir des CSV détaillés de dataset/ (Git LFS).

Par défaut : rapports de l'application (dataset_quality.csv, date_comparisons.csv,
dataset_manifest.csv). La couche Gold du modèle reste celle des 198 snapshots
(make build) ; `--gold` la reconstruit à partir de ces seuls CSV (expérience
comparée dans le rapport : moins de données, prédictions moins précises).
"""
from __future__ import annotations

import hashlib
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import pandas as pd

from airbnb.config import ROOT, load_config
from airbnb.data.build_dataset import clean_snapshot
from airbnb.data.gold import build_gold
from airbnb.data.silver import quality_checks

FOLDERS = {"bordeau": "bordeaux", "bordeaux": "bordeaux", "paris": "paris",
           "lyon": "lyon", "paysbasque": "pays-basque", "pays-basque": "pays-basque"}


def source_city(path: Path) -> str | None:
    return FOLDERS.get(path.parent.name.lower().removesuffix("listings.csv"))


@lru_cache(maxsize=128)
def _file_months(path: Path, mtime_ns: int, size: int) -> frozenset[tuple[int, int]]:
    """La date de modification et la taille invalident le cache d'un fichier remplacé."""
    column = "price_quote_checkin_date"
    if not size or column not in pd.read_csv(path, nrows=0).columns:
        return frozenset()
    values = pd.read_csv(path, usecols=[column], dtype="string")[column]
    dates = pd.to_datetime(values.dropna().unique(), errors="coerce", format="ISO8601")
    return frozenset((d.year, d.month) for d in dates.dropna())


def stay_months(folder: Path, city: str) -> set[tuple[int, int]]:
    """Périodes de séjour présentes dans les CSV de la ville, sans date de collecte."""
    months = set()
    for path in folder.rglob("*.csv"):
        if source_city(path) == city and path.is_file():
            stat = path.stat()
            months.update(_file_months(path, stat.st_mtime_ns, stat.st_size))
    return months


def read_source(path: Path) -> tuple[str, str, pd.DataFrame]:
    """La date de campagne vient du scrape_id. last_scraped peut déborder sur janvier."""
    city = source_city(path)
    if city is None:
        raise ValueError(f"Dossier de ville inconnu : {path.parent.name}")
    with path.open("rb") as stream:
        if stream.readline().startswith(b"version https://git-lfs"):
            raise ValueError(f"{path} est un pointeur Git LFS. Exécuter git lfs pull.")
    cols = ["scrape_id", "id", "availability_30", "price"]
    raw = pd.read_csv(path, usecols=cols, dtype={"scrape_id": "string", "id": "string"})
    days = raw.scrape_id.str[:8].unique()
    if len(days) != 1 or pd.isna(days[0]):
        raise ValueError(f"Date de campagne absente ou ambiguë dans {path}")
    day = pd.to_datetime(days[0], format="%Y%m%d").date().isoformat()
    raw["price"] = pd.to_numeric(raw.price.astype(str).str.replace(r"[$€,\s]", "", regex=True),
                                 errors="coerce")
    raw["price"] = raw.price.where(raw.price > 0)
    return city, day, raw


def paired(a: pd.DataFrame, b: pd.DataFrame) -> dict:
    """Suivre le même logement aux deux dates, même si son prix est absent."""
    common = a.join(b, how="inner", lsuffix="_a", rsuffix="_b")
    both = common.dropna(subset=["price_a", "price_b"])
    rate = (both.price_b / both.price_a - 1) * 100
    return {"shared": len(common), "shared_priced": len(both),
            "median_change_pct": rate.median(),
            "available_delta": (common.availability_30_b - common.availability_30_a).median()}


def process(job):
    path, local_dir = job
    city, date, raw = read_source(path)
    stats = {}
    df = clean_snapshot(path, city, date, stats)
    q = quality_checks(df, city, stats)
    if q["duplicated_ids"] or q["null_ids"]:
        raise ValueError(f"Identifiants manquants ou en double dans {path}")
    if len(df):
        out = local_dir / city / f"{date}.parquet"
        out.parent.mkdir(exist_ok=True, parents=True)
        df.to_parquet(out, index=False)
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    row = dict(city=city, date=date, file=path.relative_to(ROOT).as_posix(),
               sha256=digest, bytes=path.stat().st_size,
               available_30=raw.availability_30.mean(),
               dated_quotes=int(df.stay_date.notna().sum()), **q)
    print(city, date, len(raw), len(df), flush=True)
    return row, raw.set_index("id")[["price", "availability_30"]]


def main(argv: list[str] | None = None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", action="store_true",
                    help="reconstruire aussi la couche Gold à partir de ces CSV")
    args = ap.parse_args(argv)
    cfg = load_config()
    folder = ROOT / cfg["data"]["dataset_dir"]
    local_dir = ROOT / cfg["data"]["silver_dir"] / "local"
    files = sorted(f for f in folder.rglob("*.csv") if f.is_file())
    if not files:
        raise FileNotFoundError(f"Aucun CSV dans {folder}")
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    with ProcessPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(process, [(f, local_dir) for f in files]))
    catalog = pd.DataFrame([row for row, _ in results]).sort_values(["city", "date"])
    if catalog.duplicated(["city", "date"]).any():
        raise ValueError("Plusieurs fichiers pour la même ville et la même campagne")
    if set(catalog.city) != set(cfg["data"]["cities"]):
        raise ValueError("Une des quatre zones est absente")
    indexed = {(r["city"], r["date"]): frame for r, frame in results}
    pairs = []
    for city, sub in catalog.groupby("city"):
        for a, b in combinations(sub.date, 2):
            pairs.append({"city": city, "start": a, "end": b,
                          **paired(indexed[city, a], indexed[city, b])})
    if args.gold:
        holdout = cfg["data"]["holdout_from"]
        for city in cfg["data"]["cities"]:
            sub = catalog[(catalog.city == city) & (catalog.rows_silver > 0)]
            if not (sub.date < holdout).any() or not (sub.date >= holdout).any():
                raise ValueError(f"Historique et test temporel requis pour {city}")
        build_gold(cfg, local_catalog=catalog)
    catalog.to_csv(reports / "dataset_quality.csv", index=False)
    pd.DataFrame(pairs).to_csv(reports / "date_comparisons.csv", index=False)
    catalog[["city", "date", "file", "bytes", "sha256"]].to_csv(
        reports / "dataset_manifest.csv", index=False)
    print("Comparaisons terminées", len(pairs))


if __name__ == "__main__":
    main()
