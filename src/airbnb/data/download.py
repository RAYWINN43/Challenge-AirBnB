"""Collecte des données Inside Airbnb : découverte + téléchargement de TOUS les snapshots.

Inside Airbnb n'affiche que le dernier snapshot de chaque ville sur la page
"get the data", mais les snapshots précédents restent servis à une URL
prévisible : {base}/{region}/{ville}/{AAAA-MM-JJ}/data/listings.csv.gz

1. `discover` sonde (requête HEAD) chaque jour de chaque année configurée
   et écrit la liste des snapshots existants dans data/raw/manifest.csv
2. `download` télécharge chaque listings.csv.gz manquant dans
   data/raw/<ville>/<date>/listings.csv.gz

Usage :
    python -m airbnb.data.download            # découverte + téléchargement
    python -m airbnb.data.download --skip-discover
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import requests

from airbnb.config import ROOT, load_config

HEADERS = {"User-Agent": "airbnb-price-challenge/1.0 (student project)"}


def snapshot_url(base_url: str, city_path: str, date: str) -> str:
    return f"{base_url}/{quote(city_path)}/{date}/data/listings.csv.gz"


def _exists(session: requests.Session, url: str) -> bool:
    for _ in range(3):
        try:
            return session.head(url, timeout=15, headers=HEADERS).status_code == 200
        except requests.RequestException:
            continue
    return False


def discover(cfg: dict, workers: int = 32, since: dict | None = None) -> list[tuple[str, str]]:
    """Retourne la liste (ville, date) des snapshots existants.

    `since` : {ville: date} -> ne sonde que les jours postérieurs (mode incrémental).
    """
    base = cfg["data"]["base_url"]
    candidates = []
    for city, path in cfg["data"]["cities"].items():
        start = dt.date(min(cfg["data"]["discover_years"]), 1, 1)
        if since and city in since:
            start = dt.date.fromisoformat(since[city]) + dt.timedelta(days=1)
        day = start
        while day <= dt.date.today():
            candidates.append((city, day.isoformat(), snapshot_url(base, path, day.isoformat())))
            day += dt.timedelta(days=1)

    session = requests.Session()
    with ThreadPoolExecutor(workers) as pool:
        flags = list(pool.map(lambda c: _exists(session, c[2]), candidates))
    found = sorted((c[0], c[1]) for c, ok in zip(candidates, flags) if ok)
    print(f"{len(found)} snapshots trouvés sur {len(candidates)} dates sondées")
    return found


def write_manifest(found: list[tuple[str, str]], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["city", "date"])
        w.writerows(found)


def read_manifest(path: Path) -> list[tuple[str, str]]:
    with path.open() as f:
        return [(r["city"], r["date"]) for r in csv.DictReader(f)]


def download_all(cfg: dict, snapshots: list[tuple[str, str]], workers: int = 6) -> None:
    base = cfg["data"]["base_url"]
    raw_dir = ROOT / cfg["data"]["raw_dir"]

    def _get(item: tuple[str, str]) -> str:
        city, date = item
        dest = raw_dir / city / date / "listings.csv.gz"
        if dest.exists() and dest.stat().st_size > 0:
            return "skip"
        dest.parent.mkdir(parents=True, exist_ok=True)
        url = snapshot_url(base, cfg["data"]["cities"][city], date)
        tmp = dest.with_suffix(".part")
        with requests.get(url, stream=True, timeout=120, headers=HEADERS) as r:
            r.raise_for_status()
            with tmp.open("wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        tmp.rename(dest)
        return "ok"

    with ThreadPoolExecutor(workers) as pool:
        for item, status in zip(snapshots, pool.map(_get, snapshots)):
            print(f"[{status}] {item[0]} {item[1]}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-discover", action="store_true",
                        help="réutilise data/raw/manifest.csv")
    parser.add_argument("--incremental", action="store_true",
                        help="ne cherche que les snapshots plus récents que le manifest")
    args = parser.parse_args()

    cfg = load_config()
    manifest = ROOT / cfg["data"]["raw_dir"] / "manifest.csv"
    if args.skip_discover and manifest.exists():
        snapshots = read_manifest(manifest)
    elif args.incremental and manifest.exists():
        known = read_manifest(manifest)
        last = {}
        for city, date in known:
            last[city] = max(last.get(city, date), date)
        snapshots = sorted(set(known) | set(discover(cfg, since=last)))
        write_manifest(snapshots, manifest)
    else:
        snapshots = discover(cfg)
        write_manifest(snapshots, manifest)
    download_all(cfg, snapshots)


if __name__ == "__main__":
    main()
