"""Comparaison des modèles, erreurs par ville, importance des variables."""
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from common import (
    ACCENT,
    CITY_COLORS,
    CITY_COLORS_LABEL,
    CITY_LABELS,
    MODEL_LABELS,
    NEUTRAL,
    ROOT,
    chart,
    eur,
    feature_label,
    load_metrics,
    load_test_predictions,
    num,
    page_header,
)

page_header("Performance du modèle",
            "Toutes les mesures portent sur des annonces que le modèle n'a jamais vues : "
            "la séparation entraînement / test se fait par identifiant d'annonce.")

metrics = load_metrics()
if not metrics:
    st.warning("Aucune métrique : lancer `make train`.")
    st.stop()

best = metrics["ensemble"]
c = st.columns(4)
c[0].metric("Erreur moyenne (MAE)", eur(best["mae"], 1), border=True,
            help="Écart moyen en euros entre prix prédit et prix affiché")
c[1].metric("Erreur médiane", f"{num(best['mdape'], 1)} %", border=True,
            help="La moitié des prédictions sont à moins de ce pourcentage du vrai prix")
c[2].metric("R² (échelle log)", num(best["r2_log"], 3), border=True,
            help="Part de la variance du log-prix expliquée")
c[3].metric("Prédictions à ±20 %", f"{best['within_20pct']:.0f} %", border=True)

# --------------------------------------------------------------------------- modèles
ORDER = ["baseline_median", "linreg_simple", "linreg_multiple", "random_forest", "xgboost",
         "catboost", "lgbm_default", "lightgbm", "ensemble"]
tab = pd.DataFrame([{"key": k, "modèle": MODEL_LABELS[k],
                     **{m: v for m, v in metrics[k].items() if m != "by_city"}}
                    for k in ORDER if k in metrics])

st.write("")
with st.container(border=True):
    st.subheader("Du modèle linéaire du sujet à l'ensemble de gradient boosting")
    st.caption("Erreur moyenne en euros sur le jeu de test (plus court = meilleur)")
    t = tab.iloc[::-1]
    fig = go.Figure(go.Bar(
        x=t.mae, y=t["modèle"], orientation="h",
        marker_color=[ACCENT if k == "ensemble" else NEUTRAL for k in t.key],
        text=[eur(v, 1) for v in t.mae], textposition="outside", cliponaxis=False,
        hovertemplate="%{y} : %{x:.1f} €<extra></extra>"))
    fig.update_layout(xaxis=dict(ticksuffix=" €", range=[0, t.mae.max() * 1.15]),
                      margin=dict(l=0, r=30, t=10, b=0))
    chart(fig, 380)
    with st.expander("Toutes les métriques"):
        st.dataframe(
            tab.drop(columns="key").set_index("modèle"), width="stretch",
            column_config={
                "mae": st.column_config.NumberColumn("MAE (€)", format="%.1f"),
                "rmse": st.column_config.NumberColumn("RMSE (€)", format="%.1f"),
                "r2": st.column_config.NumberColumn("R²", format="%.3f"),
                "r2_log": st.column_config.NumberColumn("R² log", format="%.3f"),
                "mape": st.column_config.NumberColumn("MAPE (%)", format="%.1f"),
                "mdape": st.column_config.NumberColumn("Erreur médiane (%)", format="%.1f"),
                "within_10pct": st.column_config.NumberColumn("à ±10 % (%)", format="%.0f"),
                "within_20pct": st.column_config.NumberColumn("à ±20 % (%)", format="%.0f"),
            })

# --------------------------------------------------------------------------- futur + villes
left, right = st.columns(2, gap="large")
with left:
    with st.container(border=True, height="stretch"):
        st.subheader("Test du futur")
        st.caption("Snapshots de décembre 2026, jamais utilisés pour l'entraînement")
        tm = metrics.get("temporal", {})
        for key, label, n in [("future_all", "Toutes les annonces", tm.get("n_future")),
                              ("future_new_listings", "Annonces nouvelles",
                               tm.get("n_future_new"))]:
            if key in tm:
                st.markdown(f"**{label}** · {num(n)} annonces")
                a, b = st.columns(2)
                a.metric("Erreur moyenne", eur(tm[key]["mae"], 1))
                b.metric("Erreur médiane", f"{num(tm[key]['mdape'], 1)} %")
with right:
    with st.container(border=True, height="stretch"):
        st.subheader("Par ville")
        st.caption("Erreur médiane en % du prix réel")
        bc = pd.DataFrame(best["by_city"]).T.reset_index(names="city")
        bc["ville"] = bc.city.map(CITY_LABELS)
        bc = bc.sort_values("mdape")
        fig = go.Figure(go.Bar(
            x=bc.mdape, y=bc.ville, orientation="h",
            marker_color=[CITY_COLORS[c] for c in bc.city],
            text=[f"{num(v, 1)} %  ·  MAE {eur(m)}" for v, m in zip(bc.mdape, bc.mae)],
            textposition="outside", cliponaxis=False,
            hovertemplate="%{y} : %{x:.1f} %<extra></extra>"))
        fig.update_layout(xaxis=dict(ticksuffix=" %", range=[0, bc.mdape.max() * 1.6]),
                          yaxis=dict(autorange="reversed"), margin=dict(l=0, r=10, t=0, b=0))
        chart(fig, 250)

# --------------------------------------------------------------------------- prédictions
pred = load_test_predictions()
if len(pred):
    with st.container(border=True):
        st.subheader("Prix prédit vs prix réel")
        st.caption("6 000 annonces de test tirées au hasard · échelles logarithmiques · "
                   "la diagonale correspond à une prédiction parfaite")
        s = pred.sample(min(6000, len(pred)), random_state=0).copy()
        s["ville"] = s.city.map(CITY_LABELS)
        fig = px.scatter(s, x="price", y="pred", color="ville", facet_col="ville",
                         category_orders={"ville": list(CITY_LABELS.values())},
                         color_discrete_map=CITY_COLORS_LABEL, opacity=0.35, log_x=True,
                         log_y=True, labels={"price": "prix réel (€)", "pred": "prix prédit (€)"})
        fig.update_traces(marker=dict(size=5),
                          hovertemplate="réel %{x:.0f} € · prédit %{y:.0f} €<extra></extra>")
        for i in range(1, 5):
            fig.add_shape(type="line", x0=10, y0=10, x1=2000, y1=2000, row=1, col=i,
                          line=dict(color="#4b5563", dash="dot", width=1))
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1],
                                                   font=dict(size=13)))
        fig.update_layout(showlegend=False, margin=dict(l=0, r=0, t=30, b=0))
        fig.update_xaxes(tickvals=[20, 50, 100, 200, 500, 1000], range=[1, 3.3])
        fig.update_yaxes(tickvals=[20, 50, 100, 200, 500, 1000], range=[1, 3.3])
        chart(fig, 340)

left, right = st.columns(2, gap="large")
if len(pred):
    with left:
        with st.container(border=True, height="stretch"):
            st.subheader("Erreur selon le niveau de prix")
            st.caption("Erreur médiane en % · le modèle est le plus précis entre 50 et 120 €")
            pred["ape"] = (pred.pred - pred.price).abs() / pred.price * 100
            pred["tranche"] = pd.cut(pred.price, [0, 50, 80, 120, 200, 400, np.inf],
                                     labels=["< 50 €", "50–80 €", "80–120 €", "120–200 €",
                                             "200–400 €", "> 400 €"])
            g = pred.groupby("tranche", observed=True)["ape"].median().reset_index()
            fig = go.Figure(go.Bar(x=g.tranche.astype(str), y=g.ape, marker_color="#5b7bb0",
                                   text=[f"{num(v)} %" for v in g.ape], textposition="outside",
                                   cliponaxis=False,
                                   hovertemplate="%{x} : %{y:.1f} %<extra></extra>"))
            fig.update_layout(yaxis=dict(ticksuffix=" %", range=[0, g.ape.max() * 1.2]),
                              margin=dict(l=0, r=0, t=10, b=0))
            chart(fig, 330)

imp_path = ROOT / "reports" / "feature_importance.csv"
if imp_path.exists():
    with right:
        with st.container(border=True, height="stretch"):
            st.subheader("Variables les plus utiles")
            st.caption("Part du gain total des arbres LightGBM (12 premières)")
            imp = pd.read_csv(imp_path, index_col=0)
            imp["gain"] = imp["gain"] / imp["gain"].sum() * 100
            imp = imp.head(12).iloc[::-1]
            fig = go.Figure(go.Bar(x=imp.gain, y=[feature_label(f) for f in imp.index],
                                   orientation="h", marker_color="#5b7bb0",
                                   text=[f"{num(v, 1)} %" for v in imp.gain],
                                   textposition="outside", cliponaxis=False,
                                   hovertemplate="%{y} : %{x:.1f} %<extra></extra>"))
            fig.update_layout(xaxis=dict(ticksuffix=" %", range=[0, imp.gain.max() * 1.25]),
                              margin=dict(l=0, r=10, t=10, b=0))
            chart(fig, 330)
