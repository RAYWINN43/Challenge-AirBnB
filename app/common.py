"""Fonctions et style partagés par les pages Streamlit."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

API_URL = os.getenv("API_URL")  # si défini, l'app passe par l'API FastAPI

CITY_LABELS = {"paris": "Paris", "lyon": "Lyon", "bordeaux": "Bordeaux",
               "pays-basque": "Pays Basque"}
CITY_COLORS = {"paris": "#257de0", "lyon": "#f47230", "bordeaux": "#00b894",
               "pays-basque": "#f2a600"}
CITY_COLORS_LABEL = {CITY_LABELS[k]: v for k, v in CITY_COLORS.items()}

ROOM_LABELS = {"Entire home/apt": "Logement entier", "Private room": "Chambre privée",
               "Hotel room": "Chambre d'hôtel", "Shared room": "Chambre partagée"}

MODEL_LABELS = {
    "baseline_median": "Médiane (référence)", "linreg_simple": "Régression simple",
    "linreg_multiple": "Régression multiple", "random_forest": "Random Forest",
    "xgboost": "XGBoost", "catboost": "CatBoost", "lgbm_default": "LightGBM (défaut)",
    "lightgbm": "LightGBM (Optuna)", "ensemble": "Ensemble final",
}

FEATURE_LABELS = {
    "neighbourhood_cleansed": "Quartier", "knn_room_logprice": "Prix des voisins (même type)",
    "knn_logprice": "Prix des logements voisins", "knn5_logprice": "Prix des 5 plus proches",
    "knn_logprice_std": "Dispersion des prix voisins", "knn_dist_km": "Densité d'annonces",
    "host_logprice": "Prix des autres annonces de l'hôte",
    "host_n_listings_train": "Taille du parc de l'hôte", "accommodates": "Capacité",
    "bedrooms": "Chambres", "beds": "Lits", "bathrooms": "Salles de bain",
    "bath_shared": "Salle de bain partagée", "room_type": "Type de logement",
    "property_type": "Type de bien", "city": "Ville", "latitude": "Latitude",
    "longitude": "Longitude", "dist_center_km": "Distance au centre",
    "dist_coast_km": "Distance à l'océan", "minimum_nights": "Nuits minimum",
    "maximum_nights": "Nuits maximum", "availability_30": "Disponibilité 30 j",
    "availability_60": "Disponibilité 60 j", "availability_90": "Disponibilité 90 j",
    "availability_365": "Disponibilité 365 j", "number_of_reviews": "Nombre d'avis",
    "number_of_reviews_ltm": "Avis sur 12 mois", "reviews_per_month": "Avis par mois",
    "reviews_per_year": "Avis par an", "review_scores_rating": "Note globale",
    "review_scores_location": "Note emplacement", "review_scores_value": "Note qualité-prix",
    "review_scores_cleanliness": "Note propreté", "host_is_superhost": "Superhost",
    "host_acceptance_rate": "Taux d'acceptation de l'hôte",
    "host_response_rate": "Taux de réponse de l'hôte",
    "host_response_time": "Délai de réponse de l'hôte",
    "host_listings_count": "Annonces de l'hôte", "host_total_listings_count":
    "Annonces de l'hôte (total)", "calculated_host_listings_count": "Annonces de l'hôte (ville)",
    "host_since_days": "Ancienneté de l'hôte", "host_is_pro": "Hôte professionnel",
    "instant_bookable": "Réservation instantanée", "first_review_days": "Ancienneté de l'annonce",
    "last_review_days": "Dernier avis", "has_license": "Numéro d'enregistrement",
    "n_amenities": "Nombre d'équipements", "desc_len": "Longueur de la description",
    "luxury_words": "Vocabulaire « luxe »", "snap_month": "Mois", "snap_year": "Année",
    "season_priority": "Saison", "summer": "Été", "winter_holidays": "Fêtes de fin d’année",
    "month_sin": "Saison", "month_cos": "Saison", "beds_per_guest": "Lits par voyageur",
    "bedrooms_per_guest": "Chambres par voyageur", "baths_per_guest": "Salles de bain par voyageur",
    "is_entire": "Logement entier", "occupancy_proxy": "Taux d'occupation estimé",
}


AMENITY_LABELS = {
    "wifi": "Wifi", "kitchen": "Cuisine", "washer": "Lave-linge", "dryer": "Sèche-linge",
    "dishwasher": "Lave-vaisselle", "air_conditioning": "Climatisation", "heating": "Chauffage",
    "workspace": "Espace de travail", "tv": "TV", "pool": "Piscine", "hot_tub": "Jacuzzi",
    "free_parking": "Parking gratuit", "paid_parking": "Parking payant", "elevator": "Ascenseur",
    "balcony": "Balcon", "patio": "Terrasse", "garden": "Jardin", "bbq": "Barbecue",
    "sea_view": "Vue mer", "city_view": "Vue sur la ville", "fireplace": "Cheminée",
    "gym": "Salle de sport", "self_checkin": "Arrivée autonome", "pets_allowed": "Animaux acceptés",
    "crib": "Lit bébé", "coffee": "Machine à café", "oven": "Four", "microwave": "Micro-ondes",
    "bathtub": "Baignoire", "ev_charger": "Borne de recharge", "long_term": "Séjours longs",
    "luggage": "Dépôt de bagages", "breakfast": "Petit-déjeuner", "smoke_alarm": "Détecteur de fumée",
    "beach_access": "Accès plage", "sauna": "Sauna", "bikes": "Vélos",
    "netflix": "Streaming (Netflix…)", "baby": "Équipement bébé", "hair_dryer": "Sèche-cheveux",
}


def feature_label(name: str) -> str:
    if name.startswith("am_"):
        return "Équipement : " + AMENITY_LABELS.get(name[3:], name[3:]).lower()
    return FEATURE_LABELS.get(name, name.replace("_", " ").capitalize())


# --------------------------------------------------------------------------- style
INK, MUTED, GRID = "#1f2933", "#6b7280", "#eceef1"
ACCENT, NEUTRAL = "#d9485f", "#b8c0cc"
UP, DOWN = "#2f6fdf", "#e8743b"  # effet à la hausse / à la baisse (paire sûre daltonisme)

pio.templates["airbnb"] = go.layout.Template(layout=dict(
    font=dict(family="Source Sans Pro, sans-serif", size=13, color=INK),
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    colorway=list(CITY_COLORS.values()),
    margin=dict(l=10, r=20, t=30, b=10),
    xaxis=dict(gridcolor=GRID, zeroline=False, linecolor=GRID, tickcolor=GRID,
               title_font=dict(color=MUTED, size=12), tickfont=dict(color=MUTED)),
    yaxis=dict(gridcolor=GRID, zeroline=False, linecolor=GRID, tickcolor=GRID,
               title_font=dict(color=MUTED, size=12), tickfont=dict(color=MUTED)),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title_text="",
                font=dict(size=12)),
    hoverlabel=dict(bgcolor="white", bordercolor=GRID, font=dict(color=INK, size=12)),
    barcornerradius=4, bargap=0.3,
    separators=", ",
))
pio.templates.default = "airbnb"

CSS = """
<style>
.block-container {padding-top: 2.2rem; max-width: 1350px;}
h1 {font-size: 2.05rem !important; letter-spacing: -0.02em;}
h3 {font-size: 1.15rem !important; margin-top: .6rem;}
.subtitle {color: #6b7280; font-size: 1.02rem; margin: -0.6rem 0 1.4rem 0;}
.hero {border: 1px solid #e4e7eb; border-radius: 14px; padding: 1.3rem 1.6rem;
       background: linear-gradient(135deg, #fff 0%, #fdf2f4 100%);}
.hero .label {color: #6b7280; font-size: .9rem; text-transform: uppercase; letter-spacing: .06em;}
.hero .price {font-size: 3.4rem; font-weight: 700; line-height: 1.1; color: #1f2933;}
.hero .price small {font-size: 1.2rem; font-weight: 500; color: #6b7280;}
.range {position: relative; height: 8px; border-radius: 4px; background: #f3d3d9;
        margin: 1.1rem 0 .45rem 0;}
.range .dot {position: absolute; top: -5px; width: 18px; height: 18px; border-radius: 50%;
             background: #d9485f; border: 3px solid #fff; box-shadow: 0 0 0 1px #d9485f;}
.range-lbl {display: flex; justify-content: space-between; color: #6b7280; font-size: .88rem;}
.chip {display: inline-block; padding: .15rem .6rem; border-radius: 999px; font-size: .8rem;
       background: #f6f7f9; border: 1px solid #e4e7eb; color: #4b5563; margin-right: .3rem;}
.layer {border-radius: 12px; padding: .9rem 1.1rem; min-height: 150px; border: 1px solid;}
.layer .name {font-size: .8rem; font-weight: 700; text-transform: uppercase;
              letter-spacing: .07em;}
.layer .big {font-size: 1.45rem; font-weight: 700; margin: .25rem 0 .3rem 0; color: #1f2933;}
.layer .detail {font-size: .86rem; color: #4b5563; line-height: 1.35;}
.layer.bronze {background: #fbf3ec; border-color: #e8c9ad;} .bronze .name {color: #9a5b2a;}
.layer.silver {background: #f3f5f8; border-color: #cfd6df;} .silver .name {color: #5b6676;}
.layer.gold {background: #fdf8e6; border-color: #ecd98f;} .gold .name {color: #8a6d00;}
.arrow {text-align: center; font-size: 1.8rem; color: #9aa5b1;}
[data-testid="stMetric"] {background: #fff;}
[data-testid="stMetricValue"] {font-size: 1.75rem;}
</style>
"""


def page_header(title: str, subtitle: str = "") -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.title(title)
    if subtitle:
        st.markdown(f'<div class="subtitle">{subtitle}</div>', unsafe_allow_html=True)


def eur(v: float, dec: int = 0) -> str:
    """Format monétaire français : 1 234,5 €."""
    s = f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")
    return f"{s} €"


def num(v: float, dec: int = 0) -> str:
    return f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")


def chart(fig, height: int | None = None, **kw) -> None:
    if height:
        fig.update_layout(height=height)
    fig.update_layout(legend_title_text=" ")  # "" est ignoré par le thème Streamlit
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False}, **kw)


# --------------------------------------------------------------------------- données
@st.cache_resource
def load_model():
    import joblib
    return joblib.load(ROOT / "models" / "model.joblib")


@st.cache_data
def neighbourhoods() -> dict:
    p = ROOT / "models" / "neighbourhoods.json"
    return json.loads(p.read_text()) if p.exists() else {}


@st.cache_data
def load_metrics() -> dict:
    p = ROOT / "reports" / "metrics.json"
    return json.loads(p.read_text()) if p.exists() else {}


@st.cache_data
def load_test_predictions() -> pd.DataFrame:
    p = ROOT / "reports" / "test_predictions.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


@st.cache_data
def load_comparables() -> pd.DataFrame:
    import pyarrow.parquet as pq

    from airbnb.data.build_dataset import AMENITIES
    from airbnb.features.comparables import MATCH_FIELDS
    p = ROOT / "data" / "gold" / "listings_model.parquet"
    cols = [*MATCH_FIELDS, "latitude", "longitude", "id", "price", "neighbourhood_cleansed",
            "snapshot_date", "stay_date", *[f"am_{k}" for k in AMENITIES]]
    if not p.exists():
        return pd.DataFrame(columns=cols)
    have = set(pq.read_schema(p).names)
    # Annonces récentes seulement (tous les mois de l'année y sont présents) : la table
    # complète (1 M lignes) prendrait trop de mémoire sur un petit serveur.
    df = pd.read_parquet(p, columns=[c for c in cols if c in have],
                         filters=[("snapshot_date", ">=", pd.Timestamp("2025-01-01"))])
    if "stay_date" not in df:  # snapshots sans devis daté : le séjour suit le relevé
        df["stay_date"] = df["snapshot_date"]
    df["stay_date"] = pd.to_datetime(df["stay_date"]).fillna(df["snapshot_date"])
    am = [c for c in df if c.startswith("am_")]
    df[am] = df[am].fillna(0).astype("int8")
    for c in ("city", "room_type", "property_type", "neighbourhood_cleansed"):
        df[c] = df[c].astype("category")
    return df


def predict(payload: dict) -> dict:
    if API_URL:
        import requests
        r = requests.post(f"{API_URL}/predict", json=payload, timeout=30)
        r.raise_for_status()
        return r.json()
    from airbnb.models.schema import ListingInput, to_frame
    m = load_model()
    df = to_frame([ListingInput(**payload)])
    lo, hi = m.predict_interval(df)
    return {"price": float(m.predict(df)[0]), "price_low": float(lo[0]),
            "price_high": float(hi[0]), "model_version": m.version,
            "explanation": m.explain(df)}
