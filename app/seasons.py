"""Comparaison de devis pour un même logement et de relevés pour une même ville."""
from calendar import monthrange
from datetime import date

import pandas as pd
import streamlit as st
from common import API_URL, CITY_LABELS, ROOT, eur, num, predict

from airbnb.features.comparables import neighbours
from airbnb.features.engineering import SEASON_LEVELS

LABELS = {-1: "Basse saison", 0: "Intersaison", 1: "Haute saison"}
PERIODS = {"Mars": (3, 21), "Juin": (6, 21), "Juillet": (7, 21),
           "Août": (8, 21), "Fêtes de décembre": (12, 24)}


def label(month):
    return LABELS[SEASON_LEVELS.get(month, 0)]


def price_gap(amount: float, reference: float) -> str:
    """Calculer l’écart entre les deux tarifs affichés, arrondis à l’euro."""
    difference = round(amount) - round(reference)
    return f"{difference:+d} €" if difference else "0 €"


def choose_stay(months: set[tuple[int, int]]) -> date:
    if not months:
        st.warning("Aucune date de séjour disponible pour cette ville. Vérifiez les CSV.")
        st.stop()
    mode = st.radio("Saison", ["Haute saison", "Basse saison", "Date libre"], horizontal=True)
    if mode == "Date libre":
        first = date(*min(months), 1)
        end = max(months)
        last = date(*end, monthrange(*end)[1])
        default = min(max(date.today(), first), last)
        if (default.year, default.month) not in months:
            default = first
        day = st.date_input("Date du séjour", value=default, min_value=first,
                            max_value=last, format="DD/MM/YYYY")
        if day is None or (day.year, day.month) not in months:
            st.warning("Aucun séjour ce mois-ci dans les CSV. Choisissez un autre mois.")
            st.stop()
        st.caption(f"{label(day.month)} · mois présents dans les CSV de la ville.")
        return day
    if mode == "Haute saison":
        available = {m for _, m in months}
        options = [k for k, (m, _) in PERIODS.items() if k != "Mars" and m in available]
        if not options:
            st.info("Aucune période de haute saison disponible. Essayez « Date libre ».")
            st.stop()
        period = st.selectbox("Période", options)
    else:
        period = "Mars"
    month, day = PERIODS[period]
    years = sorted(y for y, m in months if m == month)
    if not years:
        st.info("Aucun séjour en mars pour cette ville. Essayez « Date libre ».")
        st.stop()
    current = date.today().year
    index = years.index(current) if current in years else 0
    year = st.selectbox("Année du séjour", years, index=index,
                        help="Années avec des séjours dans les CSV pour cette ville et ce mois.")
    selected = date(year, month, day)
    st.caption(f"Séjour du {selected:%d/%m/%Y} · pour un autre jour, choisir Date libre.")
    return selected


@st.cache_data(ttl=300, show_spinner=False)
def scenarios(payload, version, periods):
    year = date.fromisoformat(payload["snapshot_date"]).year
    items = [{**payload, "snapshot_date": date(year, *PERIODS[name]).isoformat()}
             for name in periods]
    if API_URL:
        import requests
        response = requests.post(f"{API_URL}/predict/batch", json=items, timeout=30)
        response.raise_for_status()
        predictions = response.json()
    else:
        predictions = [predict(item) for item in items]
    return {label: row["price"] for label, row in zip(periods, predictions, strict=True)}


def same_home(payload, result, data, radius, months):
    with st.container(border=True):
        st.subheader("Le même logement selon la saison")
        day = date.fromisoformat(payload["snapshot_date"])
        periods = tuple(k for k, (m, _) in PERIODS.items() if (day.year, m) in months)
        if not periods:
            st.caption("Aucune des périodes de comparaison n’est disponible cette année.")
            return
        st.caption(f"Estimations par nuit en {day.year}, à logement identique. "
                   "Seuls les mois présents dans les CSV de la ville sont comparés."
                   + (" Les écarts sont calculés par rapport à mars." if "Mars" in periods else ""))
        values = scenarios(payload, result["model_version"], periods)
        if len(data):
            data = data[data.city == payload["city"]]
        cols = st.columns(len(values))
        for col, (period, amount) in zip(cols, values.items()):
            month, number = PERIODS[period]
            delta = None
            if "Mars" in values and period != "Mars":
                delta = price_gap(amount, values["Mars"])
            col.metric(f"{number:02d}/{month:02d} · {period}", eur(amount),
                       delta=delta, delta_color="off")
            col.caption(label(month))
            if len(data):
                target = date(day.year, month, number).isoformat()
                near = neighbours(data, {**payload, "snapshot_date": target}, radius)
                if len(near):
                    col.caption(f"Médiane de {len(near)} voisins · {eur(near.price.median())}")
                else:
                    col.caption("Aucun voisin comparable")
        st.caption(f"Voisins à moins de {radius} km, sur le même mois de séjour toutes "
                   "années confondues. Sous cinq annonces, la médiane est fragile.")
        st.caption("Été et fêtes de décembre en haute saison, mars en basse saison. "
                   "Les prix dépendent des devis observés. Aucune hausse fixe n’est imposée. "
                   "Un tarif estimé ne mesure pas le nombre de réservations.")


def snapshots(city, key):
    folder = ROOT / "reports"
    if not (folder / "date_comparisons.csv").exists():
        st.info("Lancez le traitement des CSV locaux pour accéder aux comparaisons.")
        return
    q = pd.read_csv(folder / "dataset_quality.csv")
    q = q.loc[q.city == city].sort_values("date").set_index("date")
    pairs = pd.read_csv(folder / "date_comparisons.csv")
    if len(q) < 2:
        st.info("Deux relevés au minimum sont nécessaires.")
        return

    def display(value):
        d = date.fromisoformat(value)
        return f"{d:%d/%m/%Y} · {label(d.month)}"

    st.subheader(f"Comparer les relevés · {CITY_LABELS[city]}")
    st.caption("Dates de collecte des annonces. Les devis peuvent concerner un séjour ultérieur.")
    first, second = st.columns(2)
    choices = list(q.index)
    start = first.selectbox("Relevé de départ", choices[:-1], index=max(0, len(choices) - 3),
                            format_func=display, key=f"{key}-start-{city}")
    end = second.selectbox("Relevé suivant", [d for d in choices if d > start],
                           format_func=display, key=f"{key}-end-{city}-{start}")
    row = pairs.loc[(pairs.city == city) & (pairs.start == start) & (pairs.end == end)].iloc[0]
    a, b = q.loc[start], q.loc[end]
    x, y, z = st.columns(3)
    x.metric("Annonces communes", num(row.shared))
    y.metric("Avec prix aux deux dates", num(row.shared_priced))
    diff = row.median_change_pct
    z.metric("Variation médiane par annonce",
             f"{diff:+.2f} %".replace(".", ",") if pd.notna(diff) else "Indisponible")
    if pd.isna(diff):
        st.info("Aucun prix publié dans le relevé de décembre 2025. Les volumes et les "
                "disponibilités restent comparables. Un prix manquant ne vaut pas zéro.")
    else:
        st.caption("Variation calculée sur les mêmes identifiants avec deux prix renseignés. "
                   "La durée et les dates du séjour peuvent changer entre deux devis.")
    table = pd.DataFrame({
        "Relevé": [display(d) for d in q.index],
        "Annonces": q.rows_bronze.map(num),
        "Avec prix": q.rows_silver.map(num),
        "Devis médian / nuit": q.price_median.map(
            lambda v: eur(v, 2) if pd.notna(v) else "Non publié"),
        "Jours libres sur 30": q.available_30.map(lambda v: num(v, 1)),
    })
    st.dataframe(table, hide_index=True, width="stretch")
    st.caption(f"Entre ces deux relevés, la disponibilité moyenne passe de "
               f"{num(a.available_30, 1)} à {num(b.available_30, 1)} jours sur 30. "
               "Une nuit indisponible peut être louée ou bloquée par le propriétaire.")
