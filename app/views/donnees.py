"""Exploration des données collectées (analyse descriptive)."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from common import (
    CITY_COLORS,
    CITY_COLORS_LABEL,
    CITY_LABELS,
    ROOM_LABELS,
    ROOT,
    chart,
    eur,
    num,
    page_header,
)

page_header("Les données",
            "Toutes les archives <code>listings.csv.gz</code> publiées par Inside Airbnb pour "
            "Paris, Lyon, Bordeaux et le Pays Basque")

manifest = ROOT / "data" / "raw" / "manifest.csv"
CITY_ORDER = list(CITY_LABELS.values())


@st.cache_data
def load():
    cols = ["city", "price", "room_type", "accommodates", "snapshot_date"]
    p = ROOT / "data" / "processed" / "listings_all.parquet"
    if not p.exists():
        return pd.DataFrame(columns=cols)
    df = pd.read_parquet(p, columns=cols).dropna(subset=["price"])
    return df.sample(min(200_000, len(df)), random_state=0)


df = load()
df = df[df.price.between(10, 1000)].copy()
df["ville"] = df.city.map(CITY_LABELS)

if manifest.exists():
    m = pd.read_csv(manifest, parse_dates=["date"])
    m["ville"] = m.city.map(CITY_LABELS)
    c = st.columns(4)
    c[0].metric("Snapshots collectés", num(len(m)), border=True)
    c[1].metric("Période couverte", f"{m.date.min():%Y} → {m.date.max():%Y}", border=True)
    c[2].metric("Annonces-snapshots", "≈ 1,05 M", border=True,
                help="Après nettoyage et suppression des doublons")
    c[3].metric("Villes", "4", border=True)

    with st.container(border=True):
        st.subheader("Chronologie des snapshots")
        st.caption("Chaque trait = une archive téléchargée · Paris n'est publié que depuis "
                   "novembre 2025")
        fig = go.Figure()
        for city in CITY_LABELS:
            sub = m[m.city == city]
            fig.add_trace(go.Scatter(
                x=sub.date, y=[CITY_LABELS[city]] * len(sub), mode="markers",
                name=CITY_LABELS[city], showlegend=False,
                marker=dict(symbol="line-ns-open", size=14, line=dict(width=2.5,
                            color=CITY_COLORS[city])),
                hovertemplate="%{y} · %{x|%d/%m/%Y}<extra></extra>"))
        counts = m.groupby("ville").date.agg(["count", "min", "max"])
        fig.update_yaxes(categoryorder="array", categoryarray=CITY_ORDER[::-1],
                         ticktext=[f"{v}  ({counts.loc[v, 'count']})" for v in CITY_ORDER[::-1]],
                         tickvals=CITY_ORDER[::-1], showgrid=False)
        fig.update_layout(margin=dict(l=0, r=0, t=10, b=0))
        chart(fig, 230)

if df.empty:
    st.info("Données détaillées indisponibles : lancer `make data build`.")
    st.stop()

left, right = st.columns(2, gap="large")
with left:
    with st.container(border=True, height="stretch"):
        st.subheader("Distribution des prix par ville")
        st.caption("Prix par nuit entre 10 et 1 000 € · trait vertical = médiane")
        fig = px.histogram(df[df.price <= 600], x="price", facet_row="ville", color="ville",
                           nbins=60,
                           range_x=[0, 600], histnorm="percent",
                           category_orders={"ville": CITY_ORDER},
                           color_discrete_map=CITY_COLORS_LABEL)
        for i, v in enumerate(CITY_ORDER):
            med = df.loc[df.ville == v, "price"].median()
            row = len(CITY_ORDER) - i
            fig.add_vline(x=med, row=row, col=1, line=dict(color="#1f2933", width=1, dash="dot"))
            yref = "y domain" if row == 1 else f"y{row} domain"
            fig.add_annotation(x=0.99, y=0.95, xref="x domain", yref=yref, xanchor="right",
                               yanchor="top", showarrow=False, align="right",
                               text=f"<b>{v}</b><br>médiane {eur(med)}", font=dict(size=12))
        fig.for_each_annotation(lambda a: a.update(text="") if "ville=" in a.text else None)
        fig.update_traces(hovertemplate="%{x} € : %{y:.1f} %<extra></extra>")
        fig.update_layout(showlegend=False, bargap=0.05, margin=dict(l=0, r=0, t=10, b=0))
        fig.update_yaxes(title="", ticksuffix=" %", nticks=3, matches=None, autorange=True)
        fig.update_xaxes(title="")
        fig.update_xaxes(title="prix / nuit (€)", row=1)
        chart(fig, 420)
with right:
    with st.container(border=True, height="stretch"):
        st.subheader("Prix médian par type de logement")
        st.caption("Les logements entiers représentent la grande majorité des annonces")
        g = df.groupby(["ville", "room_type"]).price.median().reset_index()
        g["type"] = g.room_type.map(ROOM_LABELS)
        fig = px.bar(g, x="type", y="price", color="ville", barmode="group",
                     category_orders={"ville": CITY_ORDER, "type": list(ROOM_LABELS.values())},
                     color_discrete_map=CITY_COLORS_LABEL,
                     labels={"price": "prix médian", "type": ""})
        fig.update_traces(hovertemplate="%{x} : %{y:.0f} €<extra></extra>",
                          marker_line_width=0)
        fig.update_layout(yaxis=dict(ticksuffix=" €"), bargap=0.25, bargroupgap=0.08)
        chart(fig, 420)

with st.container(border=True):
    st.subheader("Saisonnalité et tendance")
    st.caption("Prix médian par snapshot · les archives de décembre 2025 à février 2026 ne "
               "contiennent aucun prix")
    g = (df.groupby(["ville", pd.Grouper(key="snapshot_date", freq="MS")]).price.median()
         .reset_index())
    # grille mensuelle complète : les mois sans prix créent un trou au lieu d'un segment
    g = pd.concat([
        s.set_index("snapshot_date").reindex(
            pd.date_range(s.snapshot_date.min(), s.snapshot_date.max(), freq="MS"))
         .rename_axis("snapshot_date").reset_index().assign(ville=v)
        for v, s in g.groupby("ville")])
    fig = px.line(g, x="snapshot_date", y="price", color="ville", markers=True,
                  category_orders={"ville": CITY_ORDER}, color_discrete_map=CITY_COLORS_LABEL,
                  labels={"price": "prix médian", "snapshot_date": ""})
    fig.update_traces(line_width=2, marker_size=5,
                      hovertemplate="%{x|%m/%Y} : %{y:.0f} €<extra></extra>")
    fig.update_layout(yaxis=dict(ticksuffix=" €"), hovermode="x unified")
    chart(fig, 360)

with st.container(border=True):
    st.subheader("Prix médian selon la capacité")
    st.caption("Le prix augmente avec le nombre de voyageurs, nettement plus vite à Paris et au "
               "Pays Basque")
    g = df[df.accommodates <= 10].groupby(["ville", "accommodates"]).price.median().reset_index()
    fig = px.line(g, x="accommodates", y="price", color="ville", markers=True,
                  category_orders={"ville": CITY_ORDER}, color_discrete_map=CITY_COLORS_LABEL,
                  labels={"price": "prix médian", "accommodates": "voyageurs"})
    fig.update_traces(line_width=2, marker_size=7,
                      hovertemplate="%{x} voyageurs : %{y:.0f} €<extra></extra>")
    fig.update_layout(yaxis=dict(ticksuffix=" €"), xaxis=dict(dtick=1), hovermode="x unified")
    chart(fig, 340)
