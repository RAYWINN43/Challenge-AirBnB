"""Architecture médaillon : bronze -> silver -> gold sur un mini jeu de données."""
import gzip
import json

import pandas as pd
import pytest

from airbnb.config import load_config
from airbnb.data.gold import build_gold
from airbnb.data.silver import build_silver, read_silver
from tests.conftest import raw_listings


@pytest.fixture(scope="module")
def layers(tmp_path_factory):
    root = tmp_path_factory.mktemp("lake")
    cfg = {**load_config()}
    cfg["data"] = {**cfg["data"], "bronze_dir": str(root / "bronze"),
                   "silver_dir": str(root / "silver"), "gold_dir": str(root / "gold"),
                   "holdout_from": "2026-12-01"}
    snaps = {"2026-10-01": raw_listings(300, seed=0), "2026-11-01": raw_listings(300, seed=0),
             "2026-12-01": raw_listings(300, seed=0),
             "2026-01-01": raw_listings(50, seed=2).assign(price=None)}  # snapshot sans prix
    for date, df in snaps.items():
        p = root / "bronze" / "paris" / date / "listings.csv.gz"
        p.parent.mkdir(parents=True)
        with gzip.open(p, "wt") as f:
            df.to_csv(f, index=False)
    quality = build_silver(cfg, report=root / "data_quality.csv")
    lineage = build_gold(cfg)
    return cfg, root, quality, lineage


def test_silver_one_table_per_priced_snapshot(layers):
    cfg, root, quality, _ = layers
    files = sorted((root / "silver" / "listings" / "paris").glob("*.parquet"))
    assert [f.stem for f in files] == ["2026-10-01", "2026-11-01", "2026-12-01"]
    status = quality.set_index("date")["status"]
    assert status["2026-01-01"] == "sans_prix"
    assert (status.drop("2026-01-01") != "erreur").all()
    assert (root / "data_quality.csv").exists()


def test_silver_is_incremental(layers):
    cfg, root, _, _ = layers
    f = root / "silver" / "listings" / "paris" / "2026-10-01.parquet"
    before = f.stat().st_mtime_ns
    build_silver(cfg, report=None)
    assert f.stat().st_mtime_ns == before  # snapshot déjà à jour : pas retraité


def test_gold_deduplicates_and_isolates_holdout(layers):
    cfg, root, _, lineage = layers
    silver = read_silver(cfg)
    model = pd.read_parquet(root / "gold" / "listings_model.parquet")
    stream = pd.read_parquet(root / "gold" / "stream_events.parquet")
    # oct. et nov. identiques -> une seule observation par annonce avant le holdout
    assert len(model[~model.is_holdout]) == silver[silver.snapshot_date < "2026-12-01"].id.nunique()
    # le snapshot de décembre (holdout) n'est pas dédoublonné avec le passé
    assert len(stream) == len(silver[silver.snapshot_date >= "2026-12-01"])
    assert stream.is_holdout.all()
    assert lineage["silver"]["rows"] == len(silver)
    assert json.loads((root / "gold" / "_lineage.json").read_text())["gold"]["stream_events"] == \
        len(stream)
    kpi = pd.read_parquet(root / "gold" / "kpi_city_snapshot.parquet")
    assert len(kpi) == 3 and (kpi.n_listings > 0).all()
