"""Consolidation de tous les snapshots en un dataset unique (parquet).

Étapes (cf. sommaire du projet) :
  a. sélection des colonnes utiles (les schémas varient entre 2020 et 2026)
  b. conversion des types (prix "$1,234.00" -> 1234.0, "t"/"f" -> 1/0, % -> float,
     "1.5 shared baths" -> 1.5 + flag partagé, dates -> ancienneté)
  c. extraction des équipements (amenities) via mots-clés robustes aux variantes
  d. suppression des lignes sans prix et des doublons
     (même annonce, même prix, mêmes caractéristiques sur plusieurs snapshots)

Chaque fichier est traité indépendamment (mémoire bornée), puis concaténé.

Usage : python -m airbnb.data.build_dataset
"""
from __future__ import annotations

import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from airbnb.config import ROOT, load_config

# a. Colonnes conservées (si présentes dans le snapshot)
KEEP_COLS = [
    "id", "host_id", "last_scraped", "name", "description",
    "host_since", "host_response_time", "host_response_rate", "host_acceptance_rate",
    "host_is_superhost", "host_listings_count", "host_total_listings_count",
    "host_has_profile_pic", "host_identity_verified",
    "neighbourhood_cleansed", "latitude", "longitude",
    "property_type", "room_type", "accommodates", "bathrooms", "bathrooms_text",
    "bedrooms", "beds", "amenities", "price",
    "minimum_nights", "maximum_nights", "has_availability",
    "availability_30", "availability_60", "availability_90", "availability_365",
    "number_of_reviews", "number_of_reviews_ltm", "number_of_reviews_l30d",
    "first_review", "last_review",
    "review_scores_rating", "review_scores_accuracy", "review_scores_cleanliness",
    "review_scores_checkin", "review_scores_communication", "review_scores_location",
    "review_scores_value", "license", "instant_bookable",
    "calculated_host_listings_count", "reviews_per_month",
]

# c. Équipements : nom de feature -> regex (insensible à la casse)
AMENITIES = {
    "wifi": r"wifi|internet",
    "kitchen": r"\bkitchen\b|cuisine",
    "washer": r"\bwasher\b|lave-linge",
    "dryer": r"\bdryer\b",
    "dishwasher": r"dishwasher",
    "air_conditioning": r"air conditioning|\bac\b|climatisation",
    "heating": r"heating",
    "workspace": r"workspace",
    "tv": r"\btv\b|hdtv|television",
    "pool": r"\bpool\b",
    "hot_tub": r"hot tub|jacuzzi",
    "free_parking": r"free (?:street |residential )?parking|free .*garage|free carport",
    "paid_parking": r"paid parking",
    "elevator": r"elevator|lift",
    "balcony": r"balcony",
    "patio": r"patio|terrace",
    "garden": r"garden|backyard",
    "bbq": r"bbq|barbecue",
    "sea_view": r"sea view|ocean view|beach view|waterfront|beachfront",
    "city_view": r"city skyline view|city view",
    "fireplace": r"fireplace",
    "gym": r"\bgym\b|exercise",
    "self_checkin": r"self check-in|lockbox|keypad|smart lock",
    "pets_allowed": r"pets allowed",
    "crib": r"\bcrib\b",
    "coffee": r"coffee|nespresso|espresso",
    "oven": r"\boven\b",
    "microwave": r"microwave",
    "bathtub": r"bathtub",
    "ev_charger": r"ev charger",
    "long_term": r"long term stays",
    "luggage": r"luggage",
    "breakfast": r"breakfast",
    "smoke_alarm": r"smoke alarm",
    "beach_access": r"beach access",
    "sauna": r"sauna",
    "bikes": r"bikes",
    "netflix": r"netflix|disney\+|amazon prime|streaming",
    "baby": r"baby|high chair|children",
    "hair_dryer": r"hair dryer",
}
_AMENITY_RX = {k: re.compile(v, re.I) for k, v in AMENITIES.items()}

LUXURY_WORDS = re.compile(
    r"luxe|luxury|prestige|standing|piscine|pool|vue mer|sea view|ocean|jacuzzi|spa|villa|"
    r"penthouse|haussmann|exceptionnel|exceptional|design|rooftop|terrasse|terrace", re.I)


def _to_float(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s.astype(str).str.replace(r"[$€,%\s]", "", regex=True)
                         .replace({"": np.nan, "nan": np.nan, "None": np.nan}),
                         errors="coerce")


def _to_bool(s: pd.Series) -> pd.Series:
    return s.map({"t": 1.0, "f": 0.0, True: 1.0, False: 0.0})


def _parse_bathrooms(df: pd.DataFrame) -> pd.DataFrame:
    txt = df.get("bathrooms_text", pd.Series(index=df.index, dtype=object)).astype(str).str.lower()
    num = pd.to_numeric(txt.str.extract(r"(\d+(?:\.\d+)?)")[0], errors="coerce")
    num = num.mask(num.isna() & txt.str.contains("half-bath"), 0.5)
    if "bathrooms" in df:
        num = pd.to_numeric(df["bathrooms"], errors="coerce").fillna(num)
    df["bathrooms"] = num
    df["bath_shared"] = txt.str.contains("shared").astype(float)
    return df.drop(columns=["bathrooms_text"], errors="ignore")


def clean_snapshot(path: Path, city: str, snapshot: str) -> pd.DataFrame:
    head = pd.read_csv(path, nrows=0).columns
    cols = [c for c in KEEP_COLS if c in head]
    df = pd.read_csv(path, usecols=cols, low_memory=False)
    df = df.reindex(columns=KEEP_COLS)

    # Cible : prix par nuit. On retire les annonces sans prix (inactives).
    df["price"] = _to_float(df["price"])
    df = df[df["price"].notna() & (df["price"] > 0)].copy()

    df["city"] = city
    df["snapshot_date"] = pd.Timestamp(snapshot)
    snap = df["snapshot_date"]

    # b. Conversions
    for c in ["host_response_rate", "host_acceptance_rate"]:
        df[c] = _to_float(df[c]) / 100
    for c in ["host_is_superhost", "host_has_profile_pic", "host_identity_verified",
              "has_availability", "instant_bookable"]:
        df[c] = _to_bool(df[c])
    for c in ["host_since", "first_review", "last_review"]:
        d = pd.to_datetime(df[c], errors="coerce")
        df[f"{c}_days"] = (snap - d).dt.days
    df = df.drop(columns=["host_since", "first_review", "last_review", "last_scraped"])
    df = _parse_bathrooms(df)

    # licence (enregistrement en mairie) : présente / exemptée / absente
    lic = df["license"].astype(str).str.lower()
    df["has_license"] = (df["license"].notna() & ~lic.str.contains("exempt|nan")).astype(float)
    df = df.drop(columns=["license"])

    # c. Équipements
    am = df["amenities"].fillna("").astype(str)
    df["n_amenities"] = am.str.count('",') + (am.str.len() > 2).astype(int)
    for k, rx in _AMENITY_RX.items():
        df[f"am_{k}"] = am.str.contains(rx).astype(np.int8)
    df = df.drop(columns=["amenities"])

    # Texte : longueur de description + vocabulaire "haut de gamme"
    text = df["name"].fillna("").astype(str) + " " + df["description"].fillna("").astype(str)
    df["desc_len"] = df["description"].fillna("").astype(str).str.len()
    df["luxury_words"] = text.str.count(LUXURY_WORDS)
    df = df.drop(columns=["name", "description"])

    num_cols = ["accommodates", "bedrooms", "beds", "minimum_nights", "maximum_nights",
                "host_listings_count", "host_total_listings_count", "latitude", "longitude"]
    for c in num_cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["maximum_nights"] = df["maximum_nights"].clip(upper=10_000)
    return df


def _worker(args: tuple[str, str, str]) -> pd.DataFrame:
    path, city, snap = args
    try:
        return clean_snapshot(Path(path), city, snap)
    except Exception as e:  # snapshot corrompu : on le signale sans bloquer
        print(f"[warn] {city} {snap}: {e}")
        return pd.DataFrame()


def build(raw_dir: Path, holdout_from: str) -> pd.DataFrame:
    jobs = [(str(p), p.parent.parent.name, p.parent.name)
            for p in sorted(raw_dir.glob("*/*/listings.csv.gz"))]
    print(f"{len(jobs)} snapshots à consolider")
    with ProcessPoolExecutor() as pool:
        parts = list(pool.map(_worker, jobs))
    df = pd.concat([p for p in parts if len(p)], ignore_index=True)
    n0 = len(df)

    # d. Doublons : une annonce dont prix + caractéristiques n'ont pas changé
    # d'un snapshot à l'autre n'apporte aucune information nouvelle -> on garde
    # l'observation la plus récente.
    # Le dédoublonnage est fait séparément avant / après la date de holdout pour
    # que la période "future" reste un vrai test temporel.
    df["is_holdout"] = df["snapshot_date"] >= pd.Timestamp(holdout_from)
    key = ["id", "price", "accommodates", "bedrooms", "beds", "bathrooms", "room_type",
           "property_type", "is_holdout"]
    df = df.sort_values("snapshot_date").drop_duplicates(subset=key, keep="last")
    print(f"{n0:,} lignes avec prix -> {len(df):,} après suppression des doublons")
    return df.reset_index(drop=True)


def main() -> None:
    cfg = load_config()
    out = ROOT / cfg["data"]["processed_dir"] / "listings_all.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    df = build(ROOT / cfg["data"]["raw_dir"], cfg["data"]["holdout_from"])
    df.to_parquet(out, index=False)
    print(f"-> {out} {df.shape}")
    print(df.groupby("city")["price"].describe())


if __name__ == "__main__":
    main()
