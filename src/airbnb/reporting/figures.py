"""Figures statiques (PNG) pour les slides et le README -> reports/figures/."""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from airbnb.config import ROOT  # noqa: E402

OUT = ROOT / "reports" / "figures"
CITY = {"paris": ("Paris", "#257de0"), "lyon": ("Lyon", "#f47230"),
        "bordeaux": ("Bordeaux", "#00b894"), "pays-basque": ("Pays Basque", "#f2a600")}
INK, INK2, GRID, ACCENT, MUTED = "#191919", "#666666", "#e6e6e6", "#257de0", "#b8bec6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 12, "axes.edgecolor": GRID,
    "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "axes.titleweight": "bold", "axes.titlesize": 14,
    "axes.titlecolor": INK, "figure.dpi": 150, "savefig.bbox": "tight", "legend.frameon": False,
})


def _save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, facecolor="white")
    plt.close(fig)


def fig_snapshots():
    m = pd.read_csv(ROOT / "reports" / "dataset_manifest.csv", parse_dates=["date"])
    fig, ax = plt.subplots(figsize=(11, 3.2))
    for i, (k, (_lab, col)) in enumerate(CITY.items()):
        d = m[m.city == k]
        ax.scatter(d.date, [i] * len(d), marker="|", s=260, color=col, linewidths=2.5)
        for day in d.date:
            ax.annotate(day.strftime("%d/%m"), (day, i), xytext=(0, 7),
                        textcoords="offset points", ha="center", fontsize=9, color=INK)
    ax.set_ylim(-0.45, 3.55)
    ax.set_xticks(pd.to_datetime(["2025-12-20", "2026-03-24", "2026-06-20", "2026-09-17"]),
                  ["Déc. 2025", "Mars 2026", "Juin 2026", "Sept. 2026"])
    ax.set_yticks(range(4), [v[0] for v in CITY.values()])
    ax.grid(axis="y", visible=False)
    ax.set_title(f"{len(m)} snapshots Inside Airbnb collectés")
    _save(fig, "01_snapshots.png")


def fig_eda():
    df = pd.read_parquet(ROOT / "data" / "gold" / "listings_model.parquet",
                         columns=["city", "price", "accommodates", "room_type", "snapshot_date"])
    df = df[df.price.between(10, 2000)]
    # distribution des prix (log)
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.4), sharey=True)
    bins = np.logspace(1, np.log10(2000), 60)
    for ax, (k, (lab, col)) in zip(axes, CITY.items()):
        p = df.loc[df.city == k, "price"]
        ax.hist(p, bins=bins, color=col, edgecolor="white", linewidth=0.5)
        ax.set_xscale("log")
        ax.axvline(p.median(), color=INK, lw=1.5, ls="--")
        ax.set_title(f"{lab} — médiane {p.median():.0f} €", fontsize=12)
        ax.set_xticks([20, 100, 500], ["20", "100", "500"])
        ax.minorticks_off()
    axes[0].set_ylabel("annonces")
    fig.supxlabel("prix / nuit (€, échelle log)", color=INK2, fontsize=11, y=-0.06)
    _save(fig, "02_price_distribution.png")

    # prix vs capacité
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    g = df[df.accommodates.between(1, 10)].groupby(["city", "accommodates"]).price.median()
    for k, (lab, col) in CITY.items():
        s = g.loc[k]
        ax.plot(s.index, s.values, color=col, lw=2, marker="o", ms=6)
        ax.text(10.2, s.values[-1], lab, color=INK, va="center")
    ax.set_xlabel("voyageurs")
    ax.set_ylabel("prix médian (€)")
    ax.set_xlim(0.5, 11.8)
    ax.set_title("La capacité explique une partie du prix…")
    _save(fig, "03_price_vs_capacity.png")

    # tendance
    fig, ax = plt.subplots(figsize=(11, 4))
    t = df[df.snapshot_date >= "2023-01-01"].groupby(
        ["city", pd.Grouper(key="snapshot_date", freq="MS")]).price.median()
    for k, (lab, col) in CITY.items():
        if k in t.index.get_level_values(0):
            s = t.loc[k]
            ax.plot(s.index, s.values, color=col, lw=2, marker="o", label=lab)
    ax.legend(ncol=2)
    ax.set_ylabel("prix médian (€)")
    ax.axvspan(pd.Timestamp("2025-12-01"), pd.Timestamp("2026-03-01"), color=GRID, alpha=0.6, lw=0)
    ax.text(pd.Timestamp("2026-01-15"), ax.get_ylim()[1] * 0.97, "snapshots\nsans prix",
            ha="center", va="top", color=INK2, fontsize=9)
    ax.set_title("Devis médians par campagne de collecte")
    _save(fig, "04_seasonality.png")


def fig_models():
    m = json.loads((ROOT / "reports" / "metrics.json").read_text())
    order = [("baseline_median", "Médiane\nville×type"), ("linreg_simple", "Rég. linéaire\nsimple"),
             ("linreg_multiple", "Rég. linéaire\nmultiple"), ("random_forest", "Random\nForest"),
             ("xgboost", "XGBoost"), ("catboost", "CatBoost"), ("lightgbm", "LightGBM\n(Optuna)"),
             ("ensemble", "Ensemble")]
    order = [(k, lab) for k, lab in order if k in m]
    mae = [m[k]["mae"] for k, _ in order]
    fig, ax = plt.subplots(figsize=(11, 4.6))
    cols = [ACCENT if k == "ensemble" else MUTED for k, _ in order]
    bars = ax.bar(range(len(order)), mae, color=cols, width=0.62, edgecolor="white", lw=2)
    for b, v, (k, _) in zip(bars, mae, order):
        ax.text(b.get_x() + b.get_width() / 2, v + 1, f"{v:.1f} €", ha="center", color=INK,
                fontweight="bold" if k == "ensemble" else "normal")
    ax.set_xticks(range(len(order)), [lab for _, lab in order], fontsize=10.5)
    ax.set_ylabel("MAE sur le test (€)")
    ax.grid(axis="x", visible=False)
    ax.set_title("Erreur absolue moyenne par modèle (plus bas = meilleur)")
    _save(fig, "05_models_mae.png")

    # par ville
    bc = m["ensemble"]["by_city"]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    ks = [k for k in CITY if k in bc]
    v = [bc[k]["mdape"] for k in ks]
    ax.barh(range(len(ks)), v, color=[CITY[k][1] for k in ks], height=0.55)
    for i, (k, x) in enumerate(zip(ks, v)):
        ax.text(x + 0.3, i, f"{x:.1f} %  ·  MAE {bc[k]['mae']:.0f} €", va="center", color=INK)
    ax.set_yticks(range(len(ks)), [CITY[k][0] for k in ks])
    ax.invert_yaxis()
    ax.set_xlim(0, max(v) * 1.7)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("erreur relative médiane (%)")
    ax.set_title("Précision par ville (ensemble)")
    _save(fig, "06_by_city.png")


def fig_predictions():
    p = pd.read_parquet(ROOT / "reports" / "test_predictions.parquet")
    fig, axes = plt.subplots(1, 4, figsize=(15, 4), sharex=True, sharey=True)
    for ax, (k, (lab, col)) in zip(axes, CITY.items()):
        d = p[p.city == k].sample(min(4000, (p.city == k).sum()), random_state=0)
        ax.scatter(d.price, d.pred, s=6, alpha=0.25, color=col, linewidths=0)
        ax.plot([10, 2000], [10, 2000], color=INK, lw=1, ls="--")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_title(lab, fontsize=12)
        ax.set_xlabel("prix réel (€)")
    axes[0].set_ylabel("prix prédit (€)")
    _save(fig, "07_pred_vs_real.png")


def fig_importance():
    imp = pd.read_csv(ROOT / "reports" / "feature_importance.csv", index_col=0)["gain"]
    imp = (imp / imp.sum() * 100).head(15)[::-1]
    fig, ax = plt.subplots(figsize=(8, 5.6))
    ax.barh(imp.index, imp.values, color=ACCENT, height=0.6)
    for i, v in enumerate(imp.values):
        ax.text(v + 0.3, i, f"{v:.1f} %", va="center", color=INK, fontsize=10)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("part du gain total (%)")
    ax.set_title("Top 15 des variables (LightGBM)")
    _save(fig, "08_feature_importance.png")


# Matrices de choix du modèle --------------------------------------------------------------
MODELS = [("baseline_median", "Médiane (référence)"), ("linreg_simple", "Rég. linéaire simple"),
          ("linreg_multiple", "Rég. linéaire multiple"), ("random_forest", "Random Forest"),
          ("xgboost", "XGBoost"), ("lgbm_default", "LightGBM"),
          ("lightgbm", "LightGBM + Optuna"), ("catboost", "CatBoost"),
          ("ensemble", "Ensemble (choisi)")]
# (clé, libellé, format, True si plus haut = meilleur)
CRITERIA = [("mae", "MAE (€)", "{:.1f}", False), ("rmse", "RMSE (€)", "{:.1f}", False),
            ("r2", "R²", "{:.2f}", True), ("mdape", "Erreur\nmédiane (%)", "{:.1f}", False),
            ("within_20pct", "À ±20 %\n(%)", "{:.0f}", True)]
PRICE_BANDS = [0, 50, 80, 120, 200, 350, np.inf]
BAND_LABELS = ["< 50 €", "50–80 €", "80–120 €", "120–200 €", "200–350 €", "> 350 €"]
HEAT = matplotlib.colors.LinearSegmentedColormap.from_list("heat", ["#ffffff", "#d9485f"])


def _fr(txt: str) -> str:
    return txt.replace(".", ",")


def fig_model_matrix():
    """Matrice modèles × critères : la couleur indique le rang (foncé = meilleur)."""
    m = json.loads((ROOT / "reports" / "metrics.json").read_text())
    rows = [(k, lab) for k, lab in MODELS if k in m]
    vals = np.array([[m[k][c] for c, *_ in CRITERIA] for k, _ in rows])
    score = np.zeros_like(vals)
    for j, (*_, higher) in enumerate(CRITERIA):
        col = vals[:, j]
        lo, hi = col.min(), col.max()
        score[:, j] = (col - lo) / (hi - lo) if higher else (hi - col) / (hi - lo)
    # rang moyen sur les critères (1 = meilleur partout)
    ranks = np.column_stack([pd.Series(vals[:, j]).rank(ascending=not higher).to_numpy()
                             for j, (*_, higher) in enumerate(CRITERIA)])
    mean_rank = ranks.mean(axis=1)
    vals = np.column_stack([vals, mean_rank])
    score = np.column_stack([score, 1 - (mean_rank - 1) / (len(rows) - 1)])
    crit = CRITERIA + [("rank", "Rang\nmoyen", "{:.1f}", False)]

    fig, ax = plt.subplots(figsize=(10.2, 5.6))
    ax.imshow(score, cmap=HEAT, vmin=0, vmax=1, aspect="auto")
    for i, (k, _) in enumerate(rows):
        for j, (_, _, fmt, _) in enumerate(crit):
            ax.text(j, i, _fr(fmt.format(vals[i, j])), ha="center", va="center", fontsize=11,
                    color="white" if score[i, j] > 0.6 else INK,
                    fontweight="bold" if k == "ensemble" else "normal")
    ax.set_xticks(range(len(crit)), [lab for _, lab, *_ in crit], fontsize=10.5)
    ax.axvline(len(CRITERIA) - 0.5, color="white", lw=6)
    ax.set_yticks(range(len(rows)), [lab for _, lab in rows])
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    best = [k for k, _ in rows].index("ensemble")
    ax.add_patch(plt.Rectangle((-0.5, best - 0.5), len(crit), 1, fill=False, ec=INK, lw=2))
    for lab in ax.get_yticklabels():
        if lab.get_text().startswith("Ensemble"):
            lab.set_fontweight("bold")
            lab.set_color(INK)
    ax.set_title("Matrice de comparaison des modèles (jeu de test, foncé = meilleur)",
                 loc="left", pad=40)
    _save(fig, "09_model_matrix.png")


def price_band_confusion(p: pd.DataFrame) -> dict:
    real = pd.cut(p.price, PRICE_BANDS, labels=BAND_LABELS, right=False)
    pred = pd.cut(p.pred, PRICE_BANDS, labels=BAND_LABELS, right=False)
    cm = pd.crosstab(real, pred, normalize="index").reindex(
        index=BAND_LABELS, columns=BAND_LABELS, fill_value=0) * 100
    gap = (real.cat.codes - pred.cat.codes).abs()
    return {"bands": BAND_LABELS, "matrix": cm.round(1).values.tolist(),
            "counts": real.value_counts().reindex(BAND_LABELS).astype(int).tolist(),
            "exact": float((gap == 0).mean() * 100), "within_one": float((gap <= 1).mean() * 100),
            "under": float((pred.cat.codes < real.cat.codes).mean() * 100),
            "over": float((pred.cat.codes > real.cat.codes).mean() * 100)}


def fig_confusion():
    """Matrice de confusion par tranche de prix (modèle final, jeu de test)."""
    p = pd.read_parquet(ROOT / "reports" / "test_predictions.parquet")
    c = price_band_confusion(p)
    (ROOT / "reports" / "price_band_confusion.json").write_text(json.dumps(c, indent=2))
    cm = np.array(c["matrix"])
    fig, ax = plt.subplots(figsize=(7.6, 6.2))
    ax.imshow(cm, cmap=HEAT, vmin=0, vmax=100)
    for i in range(len(BAND_LABELS)):
        for j in range(len(BAND_LABELS)):
            v = cm[i, j]
            if v >= 1:
                ax.text(j, i, _fr(f"{v:.0f} %"), ha="center", va="center", fontsize=11,
                        color="white" if v > 45 else INK, fontweight="bold" if i == j else None)
    ax.set_xticks(range(len(BAND_LABELS)), BAND_LABELS, rotation=30, ha="right")
    ax.set_yticks(range(len(BAND_LABELS)),
                  [f"{b}  ({n})" for b, n in zip(BAND_LABELS, c["counts"])])
    ax.set_xlabel("tranche de prix prédite")
    ax.set_ylabel("tranche de prix réelle (nombre d'annonces)")
    ax.tick_params(length=0)
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title(_fr(f"Matrice de confusion par tranche de prix\n{c['exact']:.1f} % dans la bonne "
                     f"tranche · {c['within_one']:.1f} % à une tranche près"), loc="left")
    _save(fig, "10_confusion_matrix.png")


def main():
    fig_snapshots()
    fig_eda()
    if (ROOT / "reports" / "metrics.json").exists():
        fig_models()
        fig_predictions()
        fig_importance()
        fig_model_matrix()
        fig_confusion()
    print(f"figures -> {OUT}")


if __name__ == "__main__":
    main()
