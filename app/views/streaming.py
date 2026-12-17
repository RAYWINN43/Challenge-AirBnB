"""Dashboard temps réel du flux d'annonces scorées (Kafka -> consumer -> SQLite)."""
import sqlite3

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from common import (
    CITY_COLORS,
    CITY_LABELS,
    ROOM_LABELS,
    ROOT,
    chart,
    eur,
    load_metrics,
    num,
    page_header,
)

page_header("Scoring en temps réel",
            "Producer Kafka (relevés de septembre 2026, réservés au test) → consumer → modèle → "
            "topic <code>price-predictions</code> + base SQLite")

DB = ROOT / "data" / "stream" / "predictions.db"
auto = st.toggle("Rafraîchissement automatique (2 s)", value=True)

if not DB.exists():
    st.info("Aucune prédiction pour l'instant. Lancer :\n\n"
            "`make stream-local` (sans Kafka) ou `docker compose up` puis `make produce`")
    st.stop()

TEST_MAE = load_metrics().get("ensemble", {}).get("mae")


@st.fragment(run_every=2 if auto else None)
def dashboard():
    with sqlite3.connect(DB) as con:
        df = pd.read_sql("SELECT * FROM predictions ORDER BY ts DESC LIMIT 20000", con)
    if df.empty:
        st.info("En attente de messages…")
        return
    df = df.sort_values("ts").reset_index(drop=True)
    df["time"] = pd.to_datetime(df.ts, unit="s")
    df["ville"] = df.city.map(CITY_LABELS)
    recent = df.tail(500)
    last_min = df[df.ts > df.ts.max() - 60]

    c = st.columns(5)
    c[0].metric("Annonces scorées", num(len(df)), border=True)
    c[1].metric("Débit (dernière minute)", f"{num(len(last_min) / 60, 1)} / s", border=True)
    mae = recent.abs_err.mean()
    c[2].metric("MAE glissante (500)", eur(mae, 1), border=True,
                delta=f"{num(mae - TEST_MAE, 1)} € vs test" if TEST_MAE else None,
                delta_color="inverse")
    c[3].metric("Erreur médiane", f"{num((recent.abs_err / recent.price).median() * 100, 1)} %",
                border=True)
    c[4].metric("Latence / annonce", f"{num(recent.latency_ms.mean(), 2)} ms", border=True)

    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            st.subheader("Erreur moyenne glissante")
            st.caption("Moyenne sur les 200 dernières annonces · pointillés : MAE du jeu de test "
                       f"({eur(TEST_MAE, 1)})" if TEST_MAE else "Moyenne sur les 200 dernières annonces")
            df["mae_roll"] = df.abs_err.rolling(200, min_periods=20).mean()
            fig = go.Figure(go.Scatter(x=df.index + 1, y=df.mae_roll, mode="lines",
                                       line=dict(color="#257de0", width=2),
                                       hovertemplate="annonce %{x} : %{y:.1f} €<extra></extra>"))
            if TEST_MAE:
                fig.add_hline(y=TEST_MAE, line=dict(color="#6b7280", dash="dot", width=1))
            fig.update_layout(xaxis_title="annonces reçues", yaxis=dict(ticksuffix=" €"),
                              margin=dict(l=0, r=0, t=10, b=0))
            chart(fig, 280)
        with st.container(border=True):
            st.subheader("Erreur par ville")
            st.caption("MAE sur les 500 dernières annonces")
            g = recent.groupby("city").abs_err.agg(["mean", "size"]).reset_index()
            g = g.sort_values("mean")
            fig = go.Figure(go.Bar(
                x=g["mean"], y=g.city.map(CITY_LABELS), orientation="h",
                marker_color=[CITY_COLORS[c] for c in g.city],
                text=[f"{eur(m, 1)} · {n} annonces" for m, n in zip(g["mean"], g["size"])],
                textposition="outside", cliponaxis=False,
                hovertemplate="%{y} : %{x:.1f} €<extra></extra>"))
            fig.update_layout(xaxis=dict(ticksuffix=" €", range=[0, g["mean"].max() * 1.5]),
                              yaxis=dict(autorange="reversed"), margin=dict(l=0, r=0, t=0, b=0))
            chart(fig, 200)
    with right:
        with st.container(border=True):
            st.subheader("Où arrivent les annonces")
            m = df.tail(1500)
            fig = go.Figure()
            for city, sub in m.groupby("city"):
                fig.add_trace(go.Scattermap(
                    lat=sub.latitude, lon=sub.longitude, mode="markers", name=CITY_LABELS[city],
                    marker=dict(size=7, color=CITY_COLORS[city], opacity=0.75),
                    customdata=sub[["price", "pred"]].values,
                    hovertemplate="affiché %{customdata[0]:.0f} € · prédit "
                                  "%{customdata[1]:.0f} €<extra></extra>"))
            fig.update_layout(map=dict(style="carto-positron", zoom=4.5,
                                       center=dict(lat=46.0, lon=1.6)),
                              margin=dict(l=0, r=0, t=0, b=0),
                              legend=dict(y=0.98, yanchor="top", x=0.01,
                                          bgcolor="rgba(255,255,255,.85)"))
            chart(fig, 560)

    with st.container(border=True):
        st.subheader("Dernières annonces scorées")
        last = df.tail(10).iloc[::-1].copy()
        last["room_type"] = last.room_type.map(ROOM_LABELS).fillna(last.room_type)
        last["écart"] = (last.pred / last.price - 1) * 100
        st.dataframe(
            last[["time", "ville", "neighbourhood", "room_type", "accommodates", "price", "pred",
                  "écart"]],
            hide_index=True, width="stretch",
            column_config={
                "time": st.column_config.DatetimeColumn("Heure", format="HH:mm:ss"),
                "ville": "Ville", "neighbourhood": "Quartier", "room_type": "Type",
                "accommodates": st.column_config.NumberColumn("Voyageurs", format="%d"),
                "price": st.column_config.NumberColumn("Prix affiché", format="%.0f €"),
                "pred": st.column_config.NumberColumn("Prix prédit", format="%.0f €"),
                "écart": st.column_config.NumberColumn("Écart", format="%+.0f %%"),
            })


dashboard()
