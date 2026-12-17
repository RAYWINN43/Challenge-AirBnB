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
    m = pd.read_csv(ROOT / "data" / "bronze" / "manifest.csv", parse_dates=["date"])
    fig, ax = plt.subplots(figsize=(11, 3.2))
    for i, (k, (_lab, col)) in enumerate(CITY.items()):
        d = m[m.city == k]
        ax.scatter(d.date, [i] * len(d), marker="|", s=260, color=col, linewidths=2.5)
        ax.text(d.date.max() + pd.Timedelta(days=25), i, f"{len(d)}", va="center", color=INK)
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
            s = s.reindex(pd.date_range(s.index.min(), s.index.max(), freq="MS"))  # trous visibles
            ax.plot(s.index, s.values, color=col, lw=2)
            ax.text(s.index[-1] + pd.Timedelta(days=12), s.dropna().values[-1], lab, color=INK,
                    va="center")
    ax.set_ylabel("prix médian (€)")
    ax.axvspan(pd.Timestamp("2025-12-01"), pd.Timestamp("2026-03-01"), color=GRID, alpha=0.6, lw=0)
    ax.text(pd.Timestamp("2026-01-15"), ax.get_ylim()[1] * 0.97, "snapshots\nsans prix",
            ha="center", va="top", color=INK2, fontsize=9)
    ax.set_title("Prix médian par snapshot : pic estival marqué au Pays Basque")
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


def main():
    fig_snapshots()
    fig_eda()
    if (ROOT / "reports" / "metrics.json").exists():
        fig_models()
        fig_predictions()
        fig_importance()
    print(f"figures -> {OUT}")


if __name__ == "__main__":
    main()
