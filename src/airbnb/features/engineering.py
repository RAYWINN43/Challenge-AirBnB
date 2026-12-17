"""Feature engineering + gestion des valeurs aberrantes.

- `filter_outliers` : règles métier + quantiles par ville (sur l'entraînement)
- `add_features`    : distance au centre, saisonnalité, ratios, regroupement des
                      catégories rares
- `GeoKNNPrice`     : prix médian (log) des k plus proches voisins géographiques,
                      global et pour le même type de logement. Calculé hors-fold
                      (GroupKFold sur l'id d'annonce) à l'entraînement pour ne pas
                      faire fuiter la cible.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.neighbors import BallTree

EARTH_KM = 6371.0

# Centres de référence (hyper-centre touristique)
CITY_CENTERS = {
    "paris": (48.8566, 2.3522),          # Hôtel de Ville
    "lyon": (45.7640, 4.8357),           # Bellecour / Presqu'île
    "bordeaux": (44.8412, -0.5800),      # Place de la Bourse
    "pays-basque": (43.4832, -1.5586),   # Biarritz (front de mer)
}
# Points d'intérêt secondaires (la mer compte beaucoup au Pays Basque)
COAST_POINTS = np.array([
    (43.4832, -1.5586), (43.3881, -1.6631), (43.4500, -1.5900), (43.3580, -1.7740),
    (43.5270, -1.5150), (43.4180, -1.6200),
])

CATEGORICAL = ["city", "room_type", "property_type", "neighbourhood_cleansed",
               "host_response_time"]


def haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((lat2 - lat1) / 2) ** 2
         + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_KM * np.arcsin(np.sqrt(a))


def filter_outliers(df: pd.DataFrame, cfg: dict, bounds: dict | None = None):
    """Retire les valeurs aberrantes. Retourne (df_filtré, bornes_par_ville).

    Les bornes (quantiles 0.5% / 99.5% du prix par ville) sont apprises sur le
    train puis réappliquées telles quelles au test.
    """
    c = cfg["cleaning"]
    m = (df["price"].between(c["min_price"], c["max_price"])
         & (df["accommodates"].fillna(1) <= c["max_accommodates"])
         & (df["minimum_nights"].fillna(1) <= c["min_nights_max"])
         & df["latitude"].notna() & df["longitude"].notna())
    df = df[m]
    if bounds is None:
        q = df.groupby("city")["price"].quantile([0.005, 0.995]).unstack()
        bounds = {city: (float(r[0.005]), float(r[0.995])) for city, r in q.iterrows()}
    lo = np.array([bounds.get(c, (0, np.inf))[0] for c in df["city"]], dtype=float)
    hi = np.array([bounds.get(c, (0, np.inf))[1] for c in df["city"]], dtype=float)
    price = df["price"].to_numpy(dtype=float)
    return df[(price >= lo) & (price <= hi)].copy(), bounds


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for c in ("beds", "bedrooms", "bathrooms", "number_of_reviews", "first_review_days",
              "availability_365", "calculated_host_listings_count"):
        if c not in df:
            df[c] = np.nan
    clat = np.array([CITY_CENTERS.get(c, (np.nan, np.nan))[0] for c in df["city"]], dtype=float)
    clon = np.array([CITY_CENTERS.get(c, (np.nan, np.nan))[1] for c in df["city"]], dtype=float)
    df["dist_center_km"] = haversine_km(df["latitude"], df["longitude"], clat, clon)
    lat, lon = df["latitude"].to_numpy()[:, None], df["longitude"].to_numpy()[:, None]
    df["dist_coast_km"] = haversine_km(lat, lon, COAST_POINTS[:, 0], COAST_POINTS[:, 1]).min(1)
    df.loc[df["city"] != "pays-basque", "dist_coast_km"] = np.nan

    # Pour les devis, la date de séjour peut être très différente du relevé.
    # L'API transmet la date visée dans snapshot_date pour rétrocompatibilité.
    snap = pd.to_datetime(df["snapshot_date"])
    if "stay_date" in df:
        snap = pd.to_datetime(df["stay_date"], errors="coerce").fillna(snap)
    df["season_priority"] = season_priority(snap.dt.month)
    df["winter_holidays"] = ((snap.dt.month == 12) & (snap.dt.day >= 20)).astype(int)
    df["summer"] = snap.dt.month.isin([6, 7, 8]).astype(int)
    df["snap_month"] = snap.dt.month
    df["snap_year"] = snap.dt.year + (snap.dt.month - 1) / 12
    df["month_sin"] = np.sin(2 * np.pi * df["snap_month"] / 12)
    df["month_cos"] = np.cos(2 * np.pi * df["snap_month"] / 12)

    acc = df["accommodates"].clip(lower=1)
    df["beds_per_guest"] = df["beds"] / acc
    df["bedrooms_per_guest"] = df["bedrooms"] / acc
    df["baths_per_guest"] = df["bathrooms"] / acc
    df["reviews_per_year"] = df["number_of_reviews"] / (df["first_review_days"].clip(lower=30) / 365)
    df["is_entire"] = (df["room_type"] == "Entire home/apt").astype(int)
    df["host_is_pro"] = (df["calculated_host_listings_count"].fillna(1) >= 5).astype(int)
    df["occupancy_proxy"] = 1 - df["availability_365"] / 365
    return df


SEASON_LEVELS = {3: -1, 6: 1, 7: 1, 8: 1, 12: 1}


def season_priority(month):
    """Priorité indicative de la demande, sans majoration forfaitaire du prix."""
    return month.map(SEASON_LEVELS).fillna(0).astype(int)


class GeoKNNPrice:
    """Prix (log) médian des k voisins géographiques : global et même room_type."""

    def __init__(self, k: int = 25):
        self.k = k

    @staticmethod
    def _rad(df):
        return np.radians(df[["latitude", "longitude"]].to_numpy(dtype=float))

    def fit(self, df: pd.DataFrame, y_log: np.ndarray):
        ref = df[["id", "latitude", "longitude", "room_type", "snapshot_date"]].copy()
        ref["y"] = y_log
        # une seule observation par annonce (la plus récente) pour ne pas
        # sur-pondérer les annonces présentes dans beaucoup de snapshots
        ref = ref.sort_values("snapshot_date").drop_duplicates("id", keep="last")
        self.trees_ = {"_all": (BallTree(self._rad(ref), metric="haversine"), ref["y"].to_numpy())}
        for rt, g in ref.groupby("room_type"):
            if len(g) > self.k:
                self.trees_[rt] = (BallTree(self._rad(g), metric="haversine"), g["y"].to_numpy())
        return self

    def _query(self, key, X, k):
        tree, y = self.trees_[key]
        k = min(k, len(y))
        dist, idx = tree.query(X, k=k)
        vals = y[idx]
        return np.median(vals, axis=1), vals.std(axis=1), dist.mean(axis=1) * EARTH_KM

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        X = self._rad(df)
        out = pd.DataFrame(index=df.index)
        med, std, d = self._query("_all", X, self.k)
        out["knn_logprice"], out["knn_logprice_std"], out["knn_dist_km"] = med, std, d
        med5, _, _ = self._query("_all", X, 5)
        out["knn5_logprice"] = med5
        out["knn_room_logprice"] = np.nan
        for rt in df["room_type"].dropna().unique():
            if rt in self.trees_:
                m = (df["room_type"] == rt).to_numpy()
                out.loc[m, "knn_room_logprice"] = self._query(rt, X[m], self.k)[0]
        return out

    def oof_transform(self, df: pd.DataFrame, y_log: np.ndarray, n_splits: int = 5) -> pd.DataFrame:
        """Version hors-fold pour le jeu d'entraînement (pas de fuite de la cible)."""
        parts = []
        for tr, va in GroupKFold(n_splits).split(df, groups=df["id"]):
            knn = GeoKNNPrice(self.k).fit(df.iloc[tr], y_log[tr])
            parts.append(knn.transform(df.iloc[va]))
        return pd.concat(parts).loc[df.index]


class HostPrice:
    """Prix (log) moyen des AUTRES annonces du même hôte.

    Une observation par annonce (la plus récente). À l'entraînement, calcul
    hors-fold groupé par annonce : la cible de l'annonce elle-même n'est jamais
    utilisée. Hôte inconnu / mono-annonce -> NaN.
    """

    def fit(self, df: pd.DataFrame, y_log: np.ndarray):
        ref = df[["id", "host_id", "snapshot_date"]].copy()
        ref["y"] = y_log
        ref = ref.sort_values("snapshot_date").drop_duplicates("id", keep="last")
        g = ref.groupby("host_id")["y"]
        self.stats_ = pd.DataFrame({"sum": g.sum(), "n": g.count()})
        return self

    def transform(self, df: pd.DataFrame) -> pd.DataFrame:
        s = self.stats_.reindex(df["host_id"]) if "host_id" in df else None
        out = pd.DataFrame(index=df.index)
        if s is None:
            out["host_logprice"], out["host_n_listings_train"] = np.nan, 0.0
            return out
        out["host_logprice"] = (s["sum"] / s["n"]).to_numpy()
        out["host_n_listings_train"] = s["n"].fillna(0).to_numpy()
        return out

    def oof_transform(self, df: pd.DataFrame, y_log: np.ndarray, n_splits: int = 5) -> pd.DataFrame:
        parts = []
        for tr, va in GroupKFold(n_splits).split(df, groups=df["id"]):
            parts.append(HostPrice().fit(df.iloc[tr], y_log[tr]).transform(df.iloc[va]))
        return pd.concat(parts).loc[df.index]


def to_model_matrix(df: pd.DataFrame, feature_cols: list[str], categories: dict) -> pd.DataFrame:
    X = df.reindex(columns=feature_cols).copy()
    # les messages JSON (streaming / API) arrivent souvent en dtype object
    for c in X.columns:
        if c not in CATEGORICAL and X[c].dtype == object:
            X[c] = pd.to_numeric(X[c], errors="coerce")
    for c in CATEGORICAL:
        if c in X:
            X[c] = pd.Categorical(X[c].where(X[c].isin(categories[c]), "_other"),
                                  categories=categories[c] + ["_other"])
    return X
