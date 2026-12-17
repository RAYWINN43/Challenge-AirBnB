"""Web App : estimation du prix d'une nuitée Airbnb.

Lancement : streamlit run app/Accueil.py
"""
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from common import CITY_LABELS, load_comparables, neighbourhoods, predict

from airbnb.data.build_dataset import AMENITIES

st.set_page_config(page_title="Airbnb Price AI", page_icon="🏠", layout="wide")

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
PROPERTY_TYPES = ["Entire rental unit", "Entire condo", "Entire home", "Entire loft",
                  "Entire townhouse", "Entire villa", "Entire serviced apartment",
                  "Private room in rental unit", "Private room in home",
                  "Private room in bed and breakfast", "Room in hotel", "Room in boutique hotel",
                  "Shared room in hostel"]

st.title("🏠 Quel est le bon prix pour mon logement ?")
st.caption("IA entraînée sur ~1 million d'annonces Inside Airbnb (198 snapshots, 2020 → 2026) "
           "— Paris, Lyon, Bordeaux, Pays Basque")

neigh = neighbourhoods()
with st.sidebar:
    st.header("Votre logement")
    city = st.selectbox("Ville", list(CITY_LABELS), format_func=CITY_LABELS.get)
    names = sorted(n["name"] for n in neigh.get(city, []))
    hood = st.selectbox("Quartier / commune", names) if names else None
    base = next((n for n in neigh.get(city, []) if n["name"] == hood), None)
    lat = st.number_input("Latitude", value=float(base["lat"]) if base else 48.8566, format="%.5f")
    lon = st.number_input("Longitude", value=float(base["lon"]) if base else 2.3522, format="%.5f")
    room_type = st.selectbox("Type", ["Entire home/apt", "Private room", "Hotel room", "Shared room"],
                             format_func={"Entire home/apt": "Logement entier",
                                          "Private room": "Chambre privée",
                                          "Hotel room": "Chambre d'hôtel",
                                          "Shared room": "Chambre partagée"}.get)
    property_type = st.selectbox("Type de bien", PROPERTY_TYPES)
    c1, c2 = st.columns(2)
    accommodates = c1.number_input("Voyageurs", 1, 16, 4)
    bedrooms = c2.number_input("Chambres", 0, 20, 2)
    beds = c1.number_input("Lits", 0, 30, 2)
    bathrooms = c2.number_input("Salles de bain", 0.0, 20.0, 1.0, step=0.5)
    min_nights = st.slider("Nuits minimum", 1, 30, 2)
    amenities = st.multiselect("Équipements", list(AMENITIES), format_func=AMENITY_LABELS.get,
                               default=["wifi", "kitchen", "washer", "tv", "heating", "hair_dryer"])
    with st.expander("Options avancées (hôte, avis, date)"):
        superhost = st.checkbox("Superhost")
        instant = st.checkbox("Réservation instantanée", value=True)
        n_reviews = st.number_input("Nombre d'avis", 0, 2000, 0)
        rating = st.slider("Note moyenne", 0.0, 5.0, 4.8, 0.05) if n_reviews else None
        stay = st.date_input("Période visée (saisonnalité)")
    go_btn = st.button("💶 Estimer le prix", type="primary", width="stretch")

payload = dict(city=city, latitude=lat, longitude=lon, room_type=room_type,
               property_type=property_type, accommodates=accommodates, bedrooms=bedrooms,
               beds=beds, bathrooms=bathrooms, amenities=amenities, minimum_nights=min_nights,
               host_is_superhost=superhost, instant_bookable=instant,
               number_of_reviews=n_reviews, review_scores_rating=rating,
               neighbourhood_cleansed=hood, snapshot_date=str(stay))

if go_btn or "last" not in st.session_state:
    try:
        st.session_state["last"] = predict(payload)
    except Exception as e:
        st.error(f"Prédiction impossible : {e}")
        st.stop()
res = st.session_state["last"]

c1, c2, c3 = st.columns(3)
c1.metric("Prix conseillé / nuit", f"{res['price']:.0f} €")
c2.metric("Fourchette basse (P10)", f"{res['price_low']:.0f} €")
c3.metric("Fourchette haute (P90)", f"{res['price_high']:.0f} €")
st.caption(f"Modèle {res['model_version']} — 80 % des annonces réelles tombent dans la fourchette.")

left, right = st.columns([1, 1])
with left:
    st.subheader("Pourquoi ce prix ?")
    ex = res.get("explanation") or []
    if ex:
        labels = {"knn_logprice": "Prix des logements voisins", "knn_room_logprice":
                  "Prix voisins (même type)", "accommodates": "Capacité", "bedrooms": "Chambres",
                  "dist_center_km": "Distance au centre", "room_type": "Type de logement",
                  "bathrooms": "Salles de bain", "city": "Ville", "knn5_logprice":
                  "Prix des 5 plus proches", "neighbourhood_cleansed": "Quartier"}
        names_ = [labels.get(e["feature"], e["feature"]) for e in ex][::-1]
        vals = [e["effect_pct"] for e in ex][::-1]
        fig = go.Figure(go.Bar(x=vals, y=names_, orientation="h",
                               marker_color=["#1d9a6c" if v > 0 else "#c0392b" for v in vals],
                               text=[f"{v:+.0f} %" for v in vals], textposition="outside"))
        fig.update_layout(height=380, margin=dict(l=0, r=30, t=10, b=0),
                          xaxis_title="effet sur le prix (%) vs annonce moyenne")
        st.plotly_chart(fig, width="stretch")
with right:
    st.subheader("Annonces comparables à proximité")
    comp = load_comparables()
    if len(comp):
        d = comp[(comp.city == city) & (comp.room_type == room_type)].copy()
        d["dist"] = np.hypot(d.latitude - lat, (d.longitude - lon) * np.cos(np.radians(lat)))
        d = d.nsmallest(60, "dist")
        d = d[d.price < d.price.quantile(0.98)]
        fig = px.scatter_map(d, lat="latitude", lon="longitude", color="price", size="accommodates",
                             color_continuous_scale="Viridis", zoom=13, height=380,
                             hover_data=["price", "accommodates", "bedrooms"])
        fig.add_trace(go.Scattermap(lat=[lat], lon=[lon], mode="markers",
                                    marker=dict(size=18, color="red"), name="Votre logement"))
        fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), map_style="open-street-map")
        st.plotly_chart(fig, width="stretch")
        st.caption(f"Médiane des 60 annonces les plus proches : {d.price.median():.0f} € / nuit")
