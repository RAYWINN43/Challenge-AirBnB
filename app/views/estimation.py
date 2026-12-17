"""Estimer le prix d'une nuitée pour un logement décrit dans le formulaire."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from common import (
    AMENITY_LABELS,
    CITY_LABELS,
    DOWN,
    ROOM_LABELS,
    UP,
    chart,
    eur,
    feature_label,
    load_comparables,
    neighbourhoods,
    page_header,
    predict,
)

from airbnb.data.build_dataset import AMENITIES

PROPERTY_TYPES = {
    "Entire rental unit": "Appartement entier", "Entire condo": "Appartement en copropriété",
    "Entire home": "Maison entière", "Entire loft": "Loft", "Entire townhouse": "Maison de ville",
    "Entire villa": "Villa", "Entire serviced apartment": "Appartement avec services",
    "Private room in rental unit": "Chambre dans un appartement",
    "Private room in home": "Chambre dans une maison",
    "Private room in bed and breakfast": "Chambre d'hôtes", "Room in hotel": "Chambre d'hôtel",
    "Room in boutique hotel": "Chambre d'hôtel boutique", "Shared room in hostel": "Dortoir",
}

page_header("Quel est le bon prix pour mon logement ?",
            "Décrivez votre logement dans le panneau de gauche : l'IA, entraînée sur "
            "≈ 1 million d'annonces Inside Airbnb (2020 → 2026), estime le prix d'une nuitée.")

# ----------------------------------------------------------------------------- formulaire
neigh = neighbourhoods()
with st.sidebar:
    st.subheader("Votre logement")
    city = st.selectbox("Ville", list(CITY_LABELS), format_func=CITY_LABELS.get)
    names = sorted(n["name"] for n in neigh.get(city, []))
    hood = st.selectbox("Quartier / commune", names) if names else None
    base = next((n for n in neigh.get(city, []) if n["name"] == hood), None)
    room_type = st.selectbox("Type de location", list(ROOM_LABELS), format_func=ROOM_LABELS.get)
    property_type = st.selectbox("Type de bien", list(PROPERTY_TYPES),
                                 format_func=PROPERTY_TYPES.get)
    c1, c2 = st.columns(2)
    accommodates = c1.number_input("Voyageurs", 1, 16, 4)
    bedrooms = c2.number_input("Chambres", 0, 20, 2)
    beds = c1.number_input("Lits", 0, 30, 2)
    bathrooms = c2.number_input("Salles de bain", 0.0, 20.0, 1.0, step=0.5, format="%.1f")
    min_nights = st.slider("Nuits minimum", 1, 30, 2)
    amenities = st.multiselect("Équipements", list(AMENITIES), format_func=AMENITY_LABELS.get,
                               default=["wifi", "kitchen", "washer", "tv", "heating", "hair_dryer"])
    with st.expander("Options avancées"):
        superhost = st.checkbox("Superhost")
        instant = st.checkbox("Réservation instantanée", value=True)
        n_reviews = st.number_input("Nombre d'avis", 0, 2000, 0)
        rating = st.slider("Note moyenne", 0.0, 5.0, 4.8, 0.05) if n_reviews else None
        stay = st.date_input("Période visée (saisonnalité)", format="DD/MM/YYYY")
        lat = st.number_input("Latitude", value=float(base["lat"]) if base else 48.8566,
                              format="%.5f")
        lon = st.number_input("Longitude", value=float(base["lon"]) if base else 2.3522,
                              format="%.5f")
    go_btn = st.button("Estimer le prix", type="primary", width="stretch",
                       icon=":material/euro:")

payload = dict(city=city, latitude=lat, longitude=lon, room_type=room_type,
               property_type=property_type, accommodates=accommodates, bedrooms=bedrooms,
               beds=beds, bathrooms=bathrooms, amenities=amenities, minimum_nights=min_nights,
               host_is_superhost=superhost, instant_bookable=instant,
               number_of_reviews=n_reviews, review_scores_rating=rating,
               neighbourhood_cleansed=hood, snapshot_date=str(stay))

if go_btn or "last" not in st.session_state:
    try:
        with st.spinner("Estimation en cours…"):
            st.session_state["last"] = predict(payload)
            st.session_state["last_input"] = payload
    except Exception as e:
        st.error(f"Prédiction impossible : {e}")
        st.stop()
res = st.session_state["last"]
inp = st.session_state.get("last_input", payload)

# ----------------------------------------------------------------------------- résultat
comp = load_comparables()
near = None
if len(comp):
    d = comp[(comp.city == inp["city"]) & (comp.room_type == inp["room_type"])].copy()
    d["dist"] = np.hypot(d.latitude - inp["latitude"],
                         (d.longitude - inp["longitude"]) * np.cos(np.radians(inp["latitude"])))
    near = d.nsmallest(60, "dist")
    near = near[near.price < near.price.quantile(0.98)]

lo, p, hi = res["price_low"], res["price"], res["price_high"]
pos = (p - lo) / (hi - lo) * 100 if hi > lo else 50
hero, side = st.columns([1.35, 1], gap="large")
with hero:
    st.markdown(f"""
<div class="hero">
  <div class="label">Prix conseillé par nuit</div>
  <div class="price">{eur(p)} <small>/ nuit</small></div>
  <div class="range"><div class="dot" style="left: calc({pos:.0f}% - 9px)"></div></div>
  <div class="range-lbl"><span>Fourchette basse <b>{eur(lo)}</b></span>
       <span>Fourchette haute <b>{eur(hi)}</b></span></div>
  <div style="margin-top:.9rem">
    <span class="chip">{CITY_LABELS[inp['city']]}</span>
    <span class="chip">{inp.get('neighbourhood_cleansed') or '—'}</span>
    <span class="chip">{ROOM_LABELS[inp['room_type']]}</span>
    <span class="chip">{inp['accommodates']} voyageurs</span>
  </div>
</div>""", unsafe_allow_html=True)
with side:
    a, b = st.columns(2)
    a.metric("Revenu pour 7 nuits", eur(p * 7), border=True)
    if near is not None and len(near):
        med = near.price.median()
        b.metric("Médiane des voisins", eur(med), border=True,
                 delta=f"votre prix : {(p / med - 1) * 100:+.0f} %",
                 delta_color="off")
    st.caption("8 annonces réelles sur 10 se situent dans la fourchette affichée · "
               f"modèle {res['model_version']}")

st.write("")
left, right = st.columns(2, gap="large")
with left:
    with st.container(border=True):
        st.subheader("Pourquoi ce prix ?")
        st.caption("Effet de chaque caractéristique par rapport à une annonce moyenne de la ville")
        ex = res.get("explanation") or []
        if ex:
            ex = sorted(ex, key=lambda e: abs(e["effect_pct"]))
            names_ = [feature_label(e["feature"]) for e in ex]
            vals = [e["effect_pct"] for e in ex]
            fig = go.Figure(go.Bar(
                x=vals, y=names_, orientation="h",
                marker_color=[UP if v > 0 else DOWN for v in vals],
                text=[f"{v:+.0f} %".replace("-", "−") for v in vals], textposition="outside",
                cliponaxis=False,
                hovertemplate="%{y} : %{x:+.1f} %<extra></extra>"))
            m = max(abs(v) for v in vals) * 1.3
            fig.update_layout(xaxis=dict(range=[-m, m], ticksuffix=" %", zeroline=True,
                                         zerolinecolor="#9aa5b1"),
                              margin=dict(l=0, r=10, t=10, b=0), showlegend=False)
            chart(fig, 360)
            st.markdown(f'<span style="color:{UP}">■</span> fait monter le prix &nbsp; '
                        f'<span style="color:{DOWN}">■</span> fait baisser le prix',
                        unsafe_allow_html=True)
with right:
    with st.container(border=True):
        st.subheader("Annonces comparables à proximité")
        if near is not None and len(near):
            st.caption(f"Les {len(near)} annonces du même type les plus proches "
                       "(décembre 2026), colorées par prix · point rouge = votre logement")
            fig = go.Figure()
            fig.add_trace(go.Scattermap(
                lat=near.latitude, lon=near.longitude, mode="markers",
                marker=dict(size=11, color=near.price, colorscale=[[0, "#cfe0fb"],
                            [1, "#123f8c"]], colorbar=dict(title="€ / nuit", thickness=10)),
                customdata=np.c_[near.price, near.accommodates, near.bedrooms],
                hovertemplate="%{customdata[0]:.0f} € · %{customdata[1]:.0f} voyageurs · "
                              "%{customdata[2]:.0f} ch.<extra></extra>", showlegend=False))
            fig.add_trace(go.Scattermap(lat=[inp["latitude"]], lon=[inp["longitude"]],
                                        mode="markers", marker=dict(size=22, color="white"),
                                        hoverinfo="skip", showlegend=False))
            fig.add_trace(go.Scattermap(lat=[inp["latitude"]], lon=[inp["longitude"]],
                                        mode="markers", marker=dict(size=15, color="#d9485f"),
                                        name="Votre logement",
                                        hovertemplate="Votre logement<extra></extra>"))
            fig.update_layout(map=dict(style="carto-positron", zoom=14.6,
                                       center=dict(lat=inp["latitude"], lon=inp["longitude"])),
                              margin=dict(l=0, r=0, t=0, b=0),
                              legend=dict(y=0.98, yanchor="top", x=0.01,
                                          bgcolor="rgba(255,255,255,.85)"))
            chart(fig, 390)
        else:
            st.info("Données de comparaison indisponibles (lancer `make build`).")
