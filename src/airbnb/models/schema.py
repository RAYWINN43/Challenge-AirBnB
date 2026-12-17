"""Schéma d'entrée d'une annonce (API / app / streaming) -> DataFrame de features brutes."""
from __future__ import annotations

import json
from datetime import date
from functools import lru_cache
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel, Field

from airbnb.config import ROOT
from airbnb.data.build_dataset import AMENITIES

City = Literal["paris", "lyon", "bordeaux", "pays-basque"]
RoomType = Literal["Entire home/apt", "Private room", "Hotel room", "Shared room"]
NEIGH_FILE = ROOT / "models" / "neighbourhoods.json"


class ListingInput(BaseModel):
    city: City
    latitude: float = Field(..., ge=42.5, le=49.5)
    longitude: float = Field(..., ge=-2.5, le=5.5)
    room_type: RoomType = "Entire home/apt"
    property_type: str = "Entire rental unit"
    accommodates: int = Field(2, ge=1, le=16)
    bedrooms: float | None = Field(None, ge=0, le=20)
    beds: float | None = Field(None, ge=0, le=30)
    bathrooms: float | None = Field(None, ge=0, le=20)
    bath_shared: bool = False
    amenities: list[str] = Field(default_factory=list,
                                 description=f"clés parmi : {', '.join(AMENITIES)}")
    n_amenities: int | None = None
    minimum_nights: int | None = Field(None, ge=1, le=365)
    instant_bookable: bool | None = None
    host_is_superhost: bool | None = None
    host_listings_count: int | None = None
    number_of_reviews: int | None = 0
    review_scores_rating: float | None = Field(None, ge=0, le=5)
    neighbourhood_cleansed: str | None = None
    host_id: int | None = None
    snapshot_date: date | None = Field(
        None, description="Date visée pour la nuitée (AAAA-MM-JJ). La saison en est déduite."
    )

    model_config = {"json_schema_extra": {"example": {
        "city": "paris", "latitude": 48.8606, "longitude": 2.3376,
        "room_type": "Entire home/apt", "property_type": "Entire rental unit",
        "accommodates": 4, "bedrooms": 2, "beds": 2, "bathrooms": 1,
        "amenities": ["wifi", "kitchen", "washer", "elevator", "tv"],
        "minimum_nights": 2, "number_of_reviews": 0, "snapshot_date": "2026-06-21"}}}


@lru_cache
def _neighbourhoods() -> dict:
    if NEIGH_FILE.exists():
        return json.loads(NEIGH_FILE.read_text())
    return {}


def nearest_neighbourhood(city: str, lat: float, lon: float) -> str | None:
    rows = _neighbourhoods().get(city)
    if not rows:
        return None
    arr = np.array([[r["lat"], r["lon"]] for r in rows])
    i = int(np.argmin((arr[:, 0] - lat) ** 2 + ((arr[:, 1] - lon) * np.cos(np.radians(lat))) ** 2))
    return rows[i]["name"]


def to_frame(listings: list[ListingInput | dict]) -> pd.DataFrame:
    rows = []
    for item in listings:
        d = item.model_dump() if isinstance(item, BaseModel) else dict(item)
        am = set(d.pop("amenities", []) or [])
        for k in AMENITIES:
            d[f"am_{k}"] = int(k in am)
        if d.get("n_amenities") is None:
            # une annonce moyenne liste ~3x plus d'équipements que nos 40 mots-clés
            d["n_amenities"] = max(len(am) * 3, 5) if am else None
        for b in ("bath_shared", "instant_bookable", "host_is_superhost"):
            if d.get(b) is not None:
                d[b] = float(d[b])
        if not d.get("neighbourhood_cleansed"):
            d["neighbourhood_cleansed"] = nearest_neighbourhood(d["city"], d["latitude"],
                                                                d["longitude"])
        if d.get("snapshot_date"):
            d["snapshot_date"] = pd.Timestamp(d["snapshot_date"])
        else:
            d["snapshot_date"] = pd.Timestamp.today().normalize()
        rows.append({k: v for k, v in d.items() if v is not None})
    return pd.DataFrame(rows)


def build_neighbourhood_centroids(parquet_path=None) -> dict:
    """Centroïdes des quartiers par ville (pour déduire le quartier depuis lat/lon)."""
    parquet_path = parquet_path or ROOT / "data" / "gold" / "listings_model.parquet"
    df = pd.read_parquet(parquet_path, columns=["city", "neighbourhood_cleansed",
                                                "latitude", "longitude"])
    g = df.groupby(["city", "neighbourhood_cleansed"])[["latitude", "longitude"]].median()
    out: dict = {}
    for (city, name), r in g.iterrows():
        out.setdefault(city, []).append({"name": name, "lat": float(r.latitude),
                                         "lon": float(r.longitude)})
    NEIGH_FILE.parent.mkdir(exist_ok=True)
    NEIGH_FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    return out


if __name__ == "__main__":
    print({k: len(v) for k, v in build_neighbourhood_centroids().items()})
