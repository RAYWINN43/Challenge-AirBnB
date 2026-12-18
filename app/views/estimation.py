"""Estimer le prix d'une nuitée pour un logement décrit dans le formulaire."""
from datetime import date

import numpy as np
import plotly.graph_objects as go
import streamlit as st
from common import (
    AMENITY_LABELS,
    CITY_LABELS,
    DOWN,
    ROOM_LABELS,
    ROOT,
    UP,
    chart,
    eur,
    feature_label,
    load_comparables,
    neighbourhoods,
    page_header,
    predict,
)
from seasons import choose_stay, price_gap, same_home, snapshots

from airbnb.config import load_config
from airbnb.data.build_dataset import AMENITIES
from airbnb.data.local import stay_months
from airbnb.features.comparables import neighbours

PROPERTY_TYPES = {
    "Entire rental unit": "Appartement entier", "Entire condo": "Appartement en copropriété",
    "Entire home": "Maison entière", "Entire loft": "Loft", "Entire townhouse": "Maison de ville",
    "Entire villa": "Villa", "Entire serviced apartment": "Appartement avec services",
    "Private room in rental unit": "Chambre dans un appartement",
    "Private room in home": "Chambre dans une maison",
    "Private room in bed and breakfast": "Chambre d'hôtes", "Room in hotel": "Chambre d'hôtel",
    "Room in boutique hotel": "Chambre d'hôtel boutique", "Shared room in hostel": "Dortoir",
}

page_header("À quel prix louer mon appartement sur Airbnb ?",
            "Renseignez les caractéristiques de votre logement et la période du séjour "
            "pour obtenir un prix conseillé par nuit.")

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
    try:
        with st.spinner("Lecture des dates de séjour…"):
            months = stay_months(ROOT / load_config()["data"]["dataset_dir"], city)
    except (OSError, ValueError):
        months = set()
    if not months:  # CSV détaillés absents (ex. serveur sans Git LFS) : les 12 prochains mois
        today = date.today()
        months = {(today.year + (today.month - 1 + k) // 12, (today.month - 1 + k) % 12 + 1)
                  for k in range(12)}
    stay = choose_stay(months)
    radius = st.select_slider("Rayon de comparaison (km)", options=[1, 2, 3, 5, 10, 20], value=3)
    with st.expander("Options avancées"):
        superhost = st.checkbox("Superhost")
        instant = st.checkbox("Réservation instantanée", value=True)
        n_reviews = st.number_input("Nombre d'avis", 0, 2000, 0)
        rating = st.slider("Note moyenne", 0.0, 5.0, 4.8, 0.05) if n_reviews else None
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
if inp != payload:
    st.info("Le formulaire a changé. Cliquez sur « Estimer le prix » pour actualiser les résultats.")
    st.stop()

# ----------------------------------------------------------------------------- résultat
comp = load_comparables()
near = neighbours(comp, inp, radius) if len(comp) else comp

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
    <span class="chip">{stay:%d/%m/%Y}</span>
  </div>
</div>""", unsafe_allow_html=True)
with side:
    a, b = st.columns(2)
    a.metric("Revenu pour 7 nuits", eur(p * 7), border=True)
    if len(near):
        med = near.price.median()
        b.metric("Médiane des voisins", eur(med), border=True,
                 delta=f"estimation : {(p / med - 1) * 100:+.0f} %",
                 delta_color="off")
    else:
        b.metric("Médiane des voisins", "—", border=True)
    st.caption("Fourchette calibrée sur 80 % des erreurs de test. "
               "La projection sur 7 nuits suppose qu’elles sont toutes louées.")
    if len(near) < 5:
        st.info(f"{len(near)} logement(s) comparable(s). Vous pouvez élargir le rayon.")
    chosen = st.number_input("Mon tarif par nuit (€)", min_value=1, value=max(1, round(p)),
                             key=f"tarif-{p}-{stay}-{hood}")
    text = f"Écart avec l’estimation de l’IA : {price_gap(chosen, p)}."
    if len(near):
        text += f" Écart avec la médiane des {len(near)} voisins : {price_gap(chosen, med)}."
    st.caption(text)

left, right = st.columns(2, gap="large")
with left:
    with st.container(border=True):
        st.subheader("Pourquoi ce prix ?")
        st.caption("Contribution des caractéristiques selon la composante LightGBM du modèle")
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
        if len(near):
            st.caption(f"{len(near)} logements à moins de {radius} km · même mois de séjour, "
                       "toutes années confondues · point rouge = position renseignée")
            st.caption("Même ville, même type de location et de bien, mêmes capacité, chambres, "
                       "lits, salles de bain et minimum de nuits. Tous les équipements cochés "
                       "sont présents. Jusqu’à 60 annonces distinctes, par distance.")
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
            # Cadrer les voisins autour du logement, y compris si le rayon est élargi.
            span_km = max(0.5, 2 * near.dist.max())
            world_km = 40075 * np.cos(np.radians(inp["latitude"]))
            zoom = float(np.clip(np.log2(250 * world_km / (512 * span_km)), 1, 16))
            fig.update_layout(map=dict(style="carto-positron", zoom=zoom,
                                       center=dict(lat=inp["latitude"], lon=inp["longitude"])),
                              margin=dict(l=0, r=0, t=0, b=0),
                              legend=dict(y=0.98, yanchor="top", x=0.01,
                                          bgcolor="rgba(255,255,255,.85)"))
            chart(fig, 390)
            with st.expander("Détail des prix autour de moi"):
                st.dataframe({
                    "Quartier": near.neighbourhood_cleansed.tolist(),
                    "Distance (km)": near.dist.round(2).tolist(),
                    "Relevé": near.snapshot_date.dt.strftime("%d/%m/%Y").tolist(),
                    "Séjour": near.stay_date.dt.strftime("%d/%m/%Y").tolist(),
                    "Nuit (€)": near.price.round(2).tolist(),
                }, hide_index=True, width="stretch")
        else:
            st.info("Aucune offre ne correspond à tous les critères dans ce rayon pour ce mois. "
                    "Le prix du modèle reste disponible.")

same_home(inp, res, comp, radius, months)
with st.expander("Comparer deux relevés de la ville"):
    snapshots(inp["city"], "estimate")
