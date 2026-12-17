"""Exploration des données collectées (analyse descriptive)."""
import pandas as pd
import plotly.express as px
import streamlit as st
from common import CITY_COLORS, CITY_LABELS, ROOT

st.set_page_config(page_title="Données", page_icon="🗂️", layout="wide")
st.title("🗂️ Les données")

manifest = ROOT / "data" / "raw" / "manifest.csv"
summary = ROOT / "reports" / "eda_summary.parquet"

if manifest.exists():
    m = pd.read_csv(manifest, parse_dates=["date"])
    st.subheader(f"{len(m)} snapshots Inside Airbnb collectés")
    fig = px.scatter(m, x="date", y="city", color="city", color_discrete_map=CITY_COLORS,
                     height=260, labels={"date": "", "city": ""})
    fig.update_traces(marker=dict(size=9, symbol="line-ns-open", line=dict(width=2)))
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig, width="stretch")
    st.dataframe(m.groupby("city").date.agg(["count", "min", "max"]).rename(
        columns={"count": "snapshots", "min": "premier", "max": "dernier"}))


@st.cache_data
def load():
    if summary.exists():
        return pd.read_parquet(summary)
    cols = ["city", "price", "room_type", "accommodates", "snapshot_date", "dist_center_km"]
    p = ROOT / "data" / "processed" / "listings_all.parquet"
    return pd.read_parquet(p, columns=[c for c in cols if c != "dist_center_km"]).sample(
        200_000, random_state=0)


df = load()
df = df[df.price.between(10, 1000)]
df["ville"] = df.city.map(CITY_LABELS)

col_l, col_r = st.columns(2)
with col_l:
    st.subheader("Distribution des prix par ville")
    fig = px.histogram(df, x="price", color="city", nbins=100, barmode="overlay", opacity=0.55,
                       color_discrete_map=CITY_COLORS, height=360,
                       labels={"price": "prix / nuit (€)"})
    st.plotly_chart(fig, width="stretch")
with col_r:
    st.subheader("Prix médian par type de logement")
    g = df.groupby(["ville", "room_type"]).price.median().reset_index()
    fig = px.bar(g, x="room_type", y="price", color="ville", barmode="group", height=360,
                 color_discrete_map={CITY_LABELS[k]: v for k, v in CITY_COLORS.items()},
                 labels={"price": "prix médian (€)", "room_type": ""})
    st.plotly_chart(fig, width="stretch")

st.subheader("Saisonnalité et tendance : prix médian par snapshot")
g = df.groupby(["ville", pd.Grouper(key="snapshot_date", freq="MS")]).price.median().reset_index()
fig = px.line(g, x="snapshot_date", y="price", color="ville", markers=True, height=360,
              color_discrete_map={CITY_LABELS[k]: v for k, v in CITY_COLORS.items()},
              labels={"price": "prix médian (€)", "snapshot_date": ""})
st.plotly_chart(fig, width="stretch")

st.subheader("Prix médian selon la capacité")
g = df[df.accommodates <= 10].groupby(["ville", "accommodates"]).price.median().reset_index()
fig = px.line(g, x="accommodates", y="price", color="ville", markers=True, height=340,
              color_discrete_map={CITY_LABELS[k]: v for k, v in CITY_COLORS.items()},
              labels={"price": "prix médian (€)", "accommodates": "voyageurs"})
st.plotly_chart(fig, width="stretch")
