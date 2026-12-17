"""Dashboard temps réel du flux d'annonces scorées (Kafka -> consumer -> SQLite)."""
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st
from common import CITY_COLORS, ROOT

st.set_page_config(page_title="Streaming live", page_icon="⚡", layout="wide")
st.title("⚡ Scoring en temps réel")
st.caption("Producer Kafka (annonces du dernier mois, jamais vues) → consumer → modèle → "
           "topic `price-predictions` + base SQLite")

DB = ROOT / "data" / "stream" / "predictions.db"
auto = st.toggle("Rafraîchissement automatique (2 s)", value=True)

if not DB.exists():
    st.info("Aucune prédiction pour l'instant. Lancer :\n\n"
            "`make stream-local` (sans Kafka) ou `docker compose up` puis `make produce`")
    st.stop()

@st.fragment(run_every=2 if auto else None)
def dashboard():
    with sqlite3.connect(DB) as con:
        df = pd.read_sql("SELECT * FROM predictions ORDER BY ts DESC LIMIT 20000", con)
    if df.empty:
        st.info("En attente de messages…")
    else:
        df = df.sort_values("ts")
        df["time"] = pd.to_datetime(df.ts, unit="s")
        recent = df.tail(500)
        last_min = df[df.ts > df.ts.max() - 60]
        c = st.columns(5)
        c[0].metric("Annonces scorées", f"{len(df):,}")
        c[1].metric("Débit (dernière minute)", f"{len(last_min) / 60:.1f} / s")
        c[2].metric("MAE glissante (500)", f"{recent.abs_err.mean():.1f} €")
        c[3].metric("Erreur médiane", f"{(recent.abs_err / recent.price).median() * 100:.1f} %")
        c[4].metric("Latence / annonce", f"{recent.latency_ms.mean():.2f} ms")

        df["mae_roll"] = df.abs_err.rolling(200, min_periods=20).mean()
        col_l, col_r = st.columns([3, 2])
        with col_l:
            fig = px.line(df, x="time", y="mae_roll", height=300,
                          labels={"mae_roll": "MAE glissante (€)", "time": ""})
            st.plotly_chart(fig, width="stretch")
            s = df.tail(3000)
            fig = px.scatter(s, x="price", y="pred", color="city", log_x=True, log_y=True,
                             opacity=0.4, color_discrete_map=CITY_COLORS, height=340,
                             labels={"price": "prix affiché (€)", "pred": "prix prédit (€)"})
            fig.add_shape(type="line", x0=10, y0=10, x1=2000, y1=2000,
                          line=dict(color="black", dash="dash"))
            st.plotly_chart(fig, width="stretch")
        with col_r:
            m = df.tail(1500)
            fig = px.scatter_map(m, lat="latitude", lon="longitude", color="city",
                                 color_discrete_map=CITY_COLORS, zoom=4.6, height=420,
                                 center={"lat": 46.0, "lon": 1.8},
                                 hover_data=["price", "pred", "room_type"])
            fig.update_layout(margin=dict(l=0, r=0, t=0, b=0), map_style="open-street-map")
            st.plotly_chart(fig, width="stretch")
            g = recent.groupby("city").abs_err.mean().reset_index()
            st.dataframe(g.rename(columns={"abs_err": "MAE (€)"}), hide_index=True)

        st.subheader("Dernières annonces")
        st.dataframe(df.tail(15)[::-1][["time", "city", "neighbourhood", "room_type", "accommodates",
                                        "price", "pred", "abs_err"]].round(1),
                     hide_index=True, width="stretch")



dashboard()
