"""Style commun du notebook : palette, graphiques matplotlib et tableaux à la française."""
from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from IPython.display import Markdown, display
from matplotlib.ticker import FuncFormatter, NullFormatter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
warnings.filterwarnings("ignore")
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")  # pas de message MLflow dans les sorties

CITIES = ["paris", "lyon", "bordeaux", "pays-basque"]
CITY = {"paris": "Paris", "lyon": "Lyon", "bordeaux": "Bordeaux", "pays-basque": "Pays Basque"}
COLOR = {"paris": "#257de0", "lyon": "#f47230", "bordeaux": "#00b894", "pays-basque": "#f2a600"}
ROOM = {"Entire home/apt": "Logement entier", "Private room": "Chambre privée",
        "Hotel room": "Chambre d'hôtel", "Shared room": "Chambre partagée"}
ACCENT, NEUTRAL, BLUE, INK, MUTED = "#d9485f", "#c3cad5", "#5b7bb0", "#1f2933", "#6b7280"
UP, DOWN = "#2f6fdf", "#e8743b"

plt.rcParams.update({
    "figure.dpi": 130, "figure.facecolor": "white", "savefig.bbox": "tight",
    "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 10,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.edgecolor": "#9ca3af", "axes.labelcolor": MUTED, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 8,
    "axes.titlecolor": INK, "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True,
    "grid.color": "#e8eaee", "grid.linewidth": 0.8, "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.major.size": 0, "ytick.major.size": 0, "xtick.minor.size": 0, "ytick.minor.size": 0,
    "legend.frameon": False, "legend.fontsize": 9.5, "figure.titlesize": 13,
    "figure.titleweight": "bold",
})

EUR = FuncFormatter(lambda v, _: f"{v:,.0f} €".replace(",", " "))
PCT = FuncFormatter(lambda v, _: f"{v:.0f} %")
SIGNED_PCT = FuncFormatter(lambda v, _: f"{v:+.0f} %".replace("+0 %", "0 %"))


def figure(title: str, ncols: int = 1, nrows: int = 1, size=(10, 3.6), **kw):
    """Figure avec un titre aligné à gauche, mise en page automatique."""
    fig, axes = plt.subplots(nrows, ncols, figsize=size, layout="constrained", **kw)
    fig.suptitle(title, x=0.0, ha="left")
    return fig, axes


def hbar_grid(ax) -> None:
    """Barres horizontales : grille verticale seulement."""
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", visible=True)


def euro_log_axis(ax, axis: str = "y", ticks=(20, 50, 100, 200, 500, 1000)) -> None:
    """Axe logarithmique en euros avec des graduations lisibles (20 €, 50 €, 100 €…)."""
    a = ax.yaxis if axis == "y" else ax.xaxis
    (ax.set_yscale if axis == "y" else ax.set_xscale)("log")
    a.set_major_formatter(EUR)
    a.set_minor_formatter(NullFormatter())
    (ax.set_yticks if axis == "y" else ax.set_xticks)(list(ticks))


def fmt(v: float, d: int = 1) -> str:
    return f"{v:,.{d}f}".replace(",", " ").replace(".", ",")


def table(df: pd.DataFrame, formats=None, caption: str | None = None, index: bool = True):
    """Tableau formaté à la française : nombres alignés à droite, texte à gauche."""
    st = df.style.format(formats or {}, na_rep="—", thousands=" ", decimal=",", precision=1)
    text_cols = [c for c in df.columns if not pd.api.types.is_numeric_dtype(df[c])
                 and not pd.api.types.is_datetime64_any_dtype(df[c])]
    if text_cols:
        st = st.set_properties(subset=text_cols, **{"text-align": "left"})
    if caption:
        st = st.set_caption(caption)
    if not index:
        st = st.hide(axis="index")
    return st.set_table_styles([
        {"selector": "caption", "props": "caption-side: top; text-align: left; font-size: 1.05em;"
                                         "font-weight: bold; color: #1f2933; padding: 6px 0;"},
        {"selector": "th", "props": "text-align: left; color: #4b5563; padding: 4px 10px;"},
        {"selector": "td", "props": "padding: 4px 10px;"},
    ])


def note(text: str) -> None:
    """Affiche un court texte de synthèse (Markdown) sous une cellule."""
    display(Markdown(text))
