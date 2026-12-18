"""Exploration des données collectées (analyse descriptive)."""
import json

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
from seasons import snapshots

page_header("Les données",
            "Toutes les archives <code>listings.csv.gz</code> publiées par Inside Airbnb pour "
            "Paris, Lyon, Bordeaux et le Pays Basque, organisées en architecture médaillon")

BRONZE, SILVER, GOLD = (ROOT / "data" / x for x in ("bronze", "silver", "gold"))
manifest = BRONZE / "manifest.csv"
CITY_ORDER = list(CITY_LABELS.values())


@st.cache_data
def load():
    cols = ["city", "price", "room_type", "accommodates", "snapshot_date"]
    p = GOLD / "listings_model.parquet"
    if not p.exists():
        return pd.DataFrame(columns=cols)
    df = pd.read_parquet(p, columns=cols).dropna(subset=["price"])
    return df.sample(min(200_000, len(df)), random_state=0)


@st.cache_data
def load_gold(name: str) -> pd.DataFrame:
    p = GOLD / f"{name}.parquet"
    return pd.read_parquet(p) if p.exists() else pd.DataFrame()


@st.cache_data
def load_layers() -> dict:
    lin = json.loads((GOLD / "_lineage.json").read_text()) if (GOLD / "_lineage.json").exists() \
        else {}
    cat = BRONZE / "_catalog.csv"
    bronze_gb = pd.read_csv(cat)["bytes"].sum() / 1e9 if cat.exists() else None
    q = ROOT / "reports" / "data_quality.csv"
    quality = pd.read_csv(q, dtype={"date": str}) if q.exists() else pd.DataFrame()
    return {"lineage": lin, "bronze_gb": bronze_gb, "quality": quality}


df = load()
df = df[df.price.between(10, 1000)].copy()
df["ville"] = df.city.map(CITY_LABELS)

# --------------------------------------------------------------------------- médaillon
layers = load_layers()
lin = layers["lineage"]
if lin:
    with st.container(border=True):
        st.subheader("Architecture médaillon")
        st.caption("Chaque couche est reconstruite à partir de la précédente "
                   "(`make data` puis `make build`) · le modèle, le flux et ce dashboard ne "
                   "lisent que la couche Gold")
        b, a1, s_, a2, g = st.columns([1, 0.12, 1, 0.12, 1.25], vertical_alignment="center")
        quality = layers["quality"]
        n_ok = int((quality.get("status") == "ok").sum()) if len(quality) else 0
        b.markdown(f"""<div class="layer bronze"><div class="name">Bronze · brut</div>
<div class="big">{lin['bronze']['archives']} archives</div>
<div class="detail">{num(layers['bronze_gb'] or 0, 1)} Go de <code>listings.csv.gz</code>,
jamais modifiées · empreinte SHA-256 de chaque fichier</div></div>""", unsafe_allow_html=True)
        a1.markdown('<div class="arrow">→</div>', unsafe_allow_html=True)
        s_.markdown(f"""<div class="layer silver"><div class="name">Silver · nettoyé</div>
<div class="big">{num(lin['silver']['rows'])} lignes</div>
<div class="detail">{lin['silver']['snapshots']} tables typées (une par snapshot) ·
{n_ok} snapshots conformes aux contrôles qualité</div></div>""", unsafe_allow_html=True)
        a2.markdown('<div class="arrow">→</div>', unsafe_allow_html=True)
        gd = lin["gold"]
        g.markdown(f"""<div class="layer gold"><div class="name">Gold · prêt à l'emploi</div>
<div class="big">{num(gd['listings_model'])} observations</div>
<div class="detail">dédoublonnées pour le modèle · {num(gd['stream_events'])} annonces pour le
flux · indicateurs par ville ({gd['kpi_city_snapshot']}) et par quartier
({gd['kpi_neighbourhood']})</div></div>""", unsafe_allow_html=True)

        if len(quality):
            with st.expander("Contrôles qualité de la couche Silver (un snapshot par ligne)"):
                st.caption("Attentes vérifiées : archive lisible, identifiants uniques et non "
                           "nuls, coordonnées dans la zone de la ville, prix médian plausible. "
                           "Les 12 snapshots « sans prix » (déc. 2025 → fév. 2026) ne "
                           "contiennent aucun prix publié : ils sont écartés.")
                qv = quality.copy()
                qv["city"] = qv.city.map(CITY_LABELS)
                qv["status"] = qv.status.map({"ok": "✅ conforme", "sans_prix": "⚪ sans prix",
                                              "alerte": "⚠️ alerte", "erreur": "❌ erreur"})
                st.dataframe(
                    qv[["city", "date", "status", "rows_bronze", "rows_silver", "pct_priced",
                        "pct_out_of_area", "duplicated_ids", "price_median", "issues"]],
                    hide_index=True, width="stretch", height=300,
                    column_config={
                        "city": "Ville", "date": "Snapshot", "status": "Statut",
                        "rows_bronze": st.column_config.NumberColumn("Lignes bronze",
                                                                     format="%d"),
                        "rows_silver": st.column_config.NumberColumn("Lignes silver",
                                                                     format="%d"),
                        "pct_priced": st.column_config.ProgressColumn(
                            "Avec prix", format="%.0f %%", min_value=0, max_value=100),
                        "pct_out_of_area": st.column_config.NumberColumn("Hors zone",
                                                                         format="%.2f %%"),
                        "duplicated_ids": st.column_config.NumberColumn("Id dupliqués",
                                                                        format="%d"),
                        "price_median": st.column_config.NumberColumn("Prix médian",
                                                                      format="%.0f €"),
                        "issues": "Remarques",
                    })

if manifest.exists():
    m = pd.read_csv(manifest, parse_dates=["date"])
    m["ville"] = m.city.map(CITY_LABELS)
    with st.container(border=True):
        st.subheader("Chronologie des snapshots")
        st.caption(f"{len(m)} archives de {m.date.min():%Y} à {m.date.max():%Y} · chaque trait "
                   "= une archive · Paris n'est publié que depuis novembre 2025")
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
    st.caption("Prix médian par snapshot (table Gold kpi_city_snapshot, toutes les annonces) · "
               "les archives de décembre 2025 à février 2026 ne contiennent aucun prix")
    kpi = load_gold("kpi_city_snapshot")
    if len(kpi):
        kpi["ville"] = kpi.city.map(CITY_LABELS)
        kpi["mois"] = kpi.snapshot_date.dt.to_period("M").dt.to_timestamp()
        g = kpi.groupby(["ville", "mois"]).price_median.median().reset_index()
        # grille mensuelle complète : les mois sans prix créent un trou au lieu d'un segment
        g = pd.concat([
            s.set_index("mois").reindex(pd.date_range(s.mois.min(), s.mois.max(), freq="MS"))
             .rename_axis("mois").reset_index().assign(ville=v)
            for v, s in g.groupby("ville")])
        fig = px.line(g, x="mois", y="price_median", color="ville", markers=True,
                      category_orders={"ville": CITY_ORDER},
                      color_discrete_map=CITY_COLORS_LABEL,
                      labels={"price_median": "prix médian", "mois": ""})
        fig.update_traces(line_width=2, marker_size=5,
                          hovertemplate="%{x|%m/%Y} : %{y:.0f} €<extra></extra>")
        fig.update_layout(yaxis=dict(ticksuffix=" €"), hovermode="x unified")
        chart(fig, 360)

nb = load_gold("kpi_neighbourhood")
if len(nb):
    with st.container(border=True):
        st.subheader("Quartiers les plus chers")
        st.caption("Prix médian sur les 12 derniers mois (table Gold kpi_neighbourhood) · "
                   "quartiers avec au moins 30 annonces")
        city = st.segmented_control("Ville", list(CITY_LABELS), format_func=CITY_LABELS.get,
                                    default="paris", label_visibility="collapsed")
        top = nb[(nb.city == (city or "paris")) & (nb.n_listings >= 30)].head(12).iloc[::-1]
        fig = go.Figure(go.Bar(
            x=top.price_median, y=top.neighbourhood_cleansed, orientation="h",
            marker_color=CITY_COLORS[city or "paris"],
            text=[f"{eur(v)} · {num(n)} annonces" for v, n in zip(top.price_median,
                                                                  top.n_listings)],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{y} : %{x:.0f} €<extra></extra>"))
        fig.update_layout(xaxis=dict(ticksuffix=" €", range=[0, top.price_median.max() * 1.35]),
                          margin=dict(l=0, r=10, t=10, b=0))
        chart(fig, 400)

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

# ------------------------------------------------------- relevés détaillés (dataset/, Git LFS)
with st.container(border=True):
    chosen = st.selectbox("Zone à comparer", list(CITY_LABELS), format_func=CITY_LABELS.get)
    snapshots(chosen, "data")
