"""Comparaison des modèles, erreurs par ville, importance des variables."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from common import CITY_COLORS, CITY_LABELS, ROOT, load_metrics, load_test_predictions

st.set_page_config(page_title="Performance du modèle", page_icon="📊", layout="wide")
st.title("📊 Performance du modèle")

metrics = load_metrics()
if not metrics:
    st.warning("Aucune métrique : lancer `make train`.")
    st.stop()

ORDER = ["baseline_median", "linreg_simple", "linreg_multiple", "random_forest", "xgboost",
         "catboost", "lgbm_default", "lightgbm", "ensemble"]
rows = [{"modèle": k, **{m: v for m, v in metrics[k].items() if m != "by_city"}}
        for k in ORDER if k in metrics]
tab = pd.DataFrame(rows)
best = metrics["ensemble"]

c = st.columns(4)
c[0].metric("MAE (test)", f"{best['mae']:.1f} €")
c[1].metric("Erreur médiane", f"{best['mdape']:.1f} %")
c[2].metric("R² (échelle log)", f"{best['r2_log']:.3f}")
c[3].metric("Prédictions à ±20 %", f"{best['within_20pct']:.0f} %")
st.caption("Test = annonces jamais vues à l'entraînement (séparation par identifiant d'annonce).")

st.subheader("Du modèle linéaire du sujet à l'ensemble de gradient boosting")
fig = px.bar(tab, x="modèle", y="mae", text=tab["mae"].map(lambda v: f"{v:.1f} €"),
             color=tab["modèle"].isin(["ensemble"]).map({True: "retenu", False: "candidat"}),
             color_discrete_map={"retenu": "#1d9a6c", "candidat": "#9aa5b1"})
fig.update_layout(yaxis_title="MAE (€) — plus bas = meilleur", xaxis_title="", showlegend=False,
                  height=380)
st.plotly_chart(fig, width="stretch")
st.dataframe(tab.set_index("modèle").style.format("{:.3f}"), width="stretch")

if "temporal" in metrics:
    t = metrics["temporal"]
    st.subheader("Test temporel : le mois suivant (jamais vu)")
    cols = st.columns(2)
    for col, key, label in [(cols[0], "future_all", f"Toutes les annonces ({t['n_future']:,})"),
                            (cols[1], "future_new_listings",
                             f"Annonces nouvelles ({t['n_future_new']:,})")]:
        if key in t:
            col.markdown(f"**{label}**")
            col.metric("MAE", f"{t[key]['mae']:.1f} €")
            col.metric("Erreur médiane", f"{t[key]['mdape']:.1f} %")

st.subheader("Par ville")
bc = pd.DataFrame(best["by_city"]).T.reset_index(names="ville")
bc["ville"] = bc["ville"].map(CITY_LABELS)
st.dataframe(bc.set_index("ville")[["mae", "mdape", "r2", "r2_log", "within_20pct"]]
             .style.format("{:.2f}"), width="stretch")

pred = load_test_predictions()
if len(pred):
    st.subheader("Prix prédit vs prix réel (test)")
    s = pred.sample(min(6000, len(pred)), random_state=0)
    fig = px.scatter(s, x="price", y="pred", color="city", opacity=0.35, log_x=True, log_y=True,
                     color_discrete_map=CITY_COLORS, height=480,
                     labels={"price": "prix réel (€)", "pred": "prix prédit (€)"})
    lim = [10, 2000]
    fig.add_shape(type="line", x0=lim[0], y0=lim[0], x1=lim[1], y1=lim[1],
                  line=dict(color="black", dash="dash"))
    st.plotly_chart(fig, width="stretch")

    pred["ape"] = (pred.pred - pred.price).abs() / pred.price * 100
    pred["tranche"] = pd.cut(pred.price, [0, 50, 80, 120, 200, 400, np.inf],
                             labels=["<50", "50-80", "80-120", "120-200", "200-400", ">400"])
    g = pred.groupby("tranche", observed=True)["ape"].median().reset_index()
    fig = px.bar(g, x="tranche", y="ape", text=g.ape.map(lambda v: f"{v:.0f} %"),
                 labels={"ape": "erreur médiane (%)", "tranche": "prix réel (€)"}, height=320)
    st.plotly_chart(fig, width="stretch")

imp_path = ROOT / "reports" / "feature_importance.csv"
if imp_path.exists():
    st.subheader("Variables les plus importantes (gain LightGBM)")
    imp = pd.read_csv(imp_path, index_col=0).head(20)
    imp["gain"] = imp["gain"] / imp["gain"].sum() * 100
    fig = px.bar(imp[::-1], x="gain", orientation="h", height=560,
                 labels={"gain": "part du gain (%)", "index": ""})
    st.plotly_chart(fig, width="stretch")
