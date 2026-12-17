"""Web App : estimation du prix d'une nuitée Airbnb.

Lancement : streamlit run app/Accueil.py
Point d'entrée : configure la page et la navigation entre les 4 vues (app/views/).
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Airbnb Price AI", page_icon="🏠", layout="wide")

VIEWS = Path(__file__).parent / "views"
nav = st.navigation({
    "Application": [
        st.Page(VIEWS / "estimation.py", title="Estimer un prix", icon=":material/euro:",
                default=True),
    ],
    "Le modèle": [
        st.Page(VIEWS / "performance.py", title="Performance", icon=":material/monitoring:",
                url_path="performance"),
        st.Page(VIEWS / "streaming.py", title="Streaming en direct", icon=":material/bolt:",
                url_path="streaming"),
        st.Page(VIEWS / "donnees.py", title="Les données", icon=":material/database:",
                url_path="donnees"),
    ],
})
with st.sidebar:
    st.caption("Challenge Airbnb · IA de prédiction du prix d'une nuitée")
nav.run()
