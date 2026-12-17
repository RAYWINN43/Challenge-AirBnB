"""Annonces comparables à afficher à l'hôte. Aucun prix ne sert à trier les voisins."""
from __future__ import annotations

import pandas as pd

from airbnb.features.engineering import haversine_km

MATCH_FIELDS = ("city", "room_type", "property_type", "accommodates", "bedrooms",
                "beds", "bathrooms", "minimum_nights")


def neighbours(data: pd.DataFrame, listing: dict, radius: float = 3.0) -> pd.DataFrame:
    """Même mois de séjour, mêmes critères physiques et équipements demandés.

    On retient un seul devis par annonce, le plus proche de la date visée,
    puis on classe par distance. Aucune relâche automatique des critères.
    """
    day = pd.Timestamp(listing["snapshot_date"])
    matches = data.price.between(10, 2000) & data.stay_date.dt.month.eq(day.month)
    for field in MATCH_FIELDS:
        matches &= data[field].eq(listing[field])
    for key in listing.get("amenities", []):
        matches &= data[f"am_{key}"].eq(1)
    group = data.loc[matches].copy()
    group["dist"] = haversine_km(group.latitude, group.longitude,
                                 listing["latitude"], listing["longitude"])
    group["gap"] = (group.stay_date - day).abs()
    return (group.loc[group.dist <= radius]
            .sort_values(["gap", "snapshot_date"], ascending=[True, False])
            .drop_duplicates("id").sort_values(["dist", "id"]).head(60))
