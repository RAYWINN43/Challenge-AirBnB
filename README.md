# Challenge Airbnb — l'IA qui prédit le prix d'une nuitée

Prédire le prix affiché sur Airbnb pour un logement à **Paris, Lyon, Bordeaux et au Pays Basque**,
à partir de **tous les snapshots Inside Airbnb disponibles** (198 fichiers `listings.csv.gz`,
2020 → décembre 2026), avec un pipeline complet : collecte → nettoyage → features →
modèles → MLOps (tracking, registry, CI, monitoring, réentraînement) → serving (API + Web App)
→ **streaming temps réel** (Kafka).

**Démo en ligne :** application <http://167.172.165.129:8501> · API <http://167.172.165.129:8000/docs>
· MLflow <http://167.172.165.129:5001>

> Résultats, chiffres et figures : voir [Résultats](#résultats) (remplis automatiquement par
> `make train` dans `reports/metrics.json`).

---

## Architecture

```
 Inside Airbnb (198 snapshots)                                       ┌──────────────┐
        │  download.py (découverte auto des dates + téléchargement)   │  MLflow      │
        ▼                                                             │  tracking +  │
 BRONZE data/bronze/<ville>/<date>/listings.csv.gz  (brut, SHA-256)  │  registry    │
        │  silver.py (colonnes, types, équipements + contrôles qualité)└──────▲───────┘
        ▼                                                                    │
 SILVER data/silver/listings/<ville>/<date>.parquet  (2,1 M lignes)          │
        │  gold.py (dédoublonnage, tables modèle / flux / indicateurs)       │
        ▼                                                                    │
 GOLD   data/gold/listings_model.parquet  (1,05 M observations)              │
        │  engineering.py (aberrants, géo, saison, KNN-prix, hôte)           │
        ▼                                                                    │
 train.py : baselines → RF → XGBoost → CatBoost → LightGBM+Optuna → ensemble ┘
        │
        ▼ models/model.joblib  (PricePredictor : features + modèles, un seul objet)
   ┌────┴─────────────┬───────────────────────────┐
   ▼                  ▼                           ▼
 FastAPI /predict   Streamlit (front)       Kafka (Redpanda) ── producer : annonces du mois
   │  /metrics        estimation, perfs,       │                 jamais vu par le modèle
   │                  streaming live, data     ▼
   │                                        consumer (micro-batch) → topic price-predictions
   └──────────► Prometheus ◄────────────────── │ + SQLite → dashboard live
                    │                          │
                 Grafana                   drift.py (PSI + MAE) → retrain (GitHub Actions)
```

## Démarrage rapide

```bash
make setup          # venv + dépendances   (macOS : `brew install libomp` pour LightGBM/XGBoost)
make data           # découvre et télécharge les 198 snapshots (~1,6 Go)
make build          # médaillon : bronze -> silver (nettoyage + qualité) -> gold
make train          # entraîne + compare + tune + enregistre (MLflow)   [~1-2 h sur un laptop]
make figures        # figures des slides -> reports/figures/
make slides         # présentation (11 slides, Node.js) -> slides/Challenge_Airbnb_IA.pptx

make api            # http://localhost:8000/docs
make app            # http://localhost:8501
make mlflow         # http://localhost:5001
make stream-local   # flux temps réel simulé sans Kafka (voir la page "Streaming live")
make test           # tests unitaires + API (données synthétiques)
```

Stack complète conteneurisée (API, Web App, Kafka/Redpanda, consumer, MLflow, Prometheus, Grafana) :

```bash
docker compose up -d --build
docker compose --profile stream run --rm producer     # envoie les annonces dans Kafka
```

| Service | URL |
|---|---|
| Web App | http://localhost:8501 |
| API (Swagger) | http://localhost:8000/docs |
| MLflow | http://localhost:5001 |
| Prometheus | http://localhost:9090 |
| Grafana (admin/admin) | http://localhost:3000 |

## Notebook

[`notebooks/Challenge_Airbnb_pipeline.ipynb`](notebooks/Challenge_Airbnb_pipeline.ipynb) déroule
tout le pipeline dans l'ordre du sujet, avec les résultats déjà affichés : collecte, architecture
médaillon, prétraitement (a. colonnes, b. doublons, c. manquants, d. types), analyse descriptive,
recodage, valeurs aberrantes, séparation train / test, régressions linéaires simple et multiple
(Lyon, Paris), modèles avancés, modèle final et mise en production. Il importe le code de
`src/airbnb/` : les chiffres sont ceux de l'application. Pour le réexécuter : `make notebook`
(≈ 1 min 30, après `make data build train`).

## Démarche

### 1. Collecte (`src/airbnb/data/download.py`)
La page Inside Airbnb n'affiche que le dernier snapshot, mais les précédents restent servis à
une URL prévisible. Le script **sonde chaque jour** de 2015 à aujourd'hui (requêtes HEAD
parallèles) et trouve **198 snapshots** : Lyon (78, depuis 2020), Pays Basque (60, depuis 2022),
Bordeaux (46, depuis 2023), Paris (14, depuis nov. 2025). Le manifeste est versionné
(`data/bronze/manifest.csv`) ; `--incremental` ne cherche que les nouveautés (réentraînement mensuel).

### 2. Architecture médaillon (`src/airbnb/data/`)
Les données sont organisées en trois couches, chacune reconstruite à partir de la précédente :

| Couche | Contenu | Module | Rôle |
|---|---|---|---|
| **Bronze** | 198 `listings.csv.gz` tels que publiés (1,6 Go) + `_catalog.csv` (taille, SHA-256, date d'ingestion) | `download.py` | source immuable : on peut toujours tout reconstruire, une archive republiée est détectée |
| **Silver** | une table parquet propre et typée par snapshot (2,1 M lignes) + rapport qualité | `silver.py` | nettoyage incrémental (seuls les nouveaux snapshots sont traités) et contrôles : archive lisible, identifiants uniques et non nuls, coordonnées dans la ville, prix médian plausible |
| **Gold** | `listings_model` (1,05 M observations dédoublonnées), `stream_events` (flux), `kpi_city_snapshot`, `kpi_neighbourhood`, `_lineage.json` | `gold.py` | tables prêtes à l'emploi : le modèle, l'API, le flux et le dashboard ne lisent que cette couche |

Le rapport qualité est versionné dans `reports/data_quality.csv` : 186 snapshots conformes,
12 sans aucun prix publié (déc. 2025 → fév. 2026). `tests/test_medallion.py` vérifie les trois
couches (snapshot sans prix, incrémentalité, dédoublonnage, isolement de la période future).

### 3. Prétraitement (`src/airbnb/data/build_dataset.py`, appliqué dans silver et gold)
- **Sélection des colonnes** : 50 colonnes utiles parmi 75-90 (le schéma change entre 2020 et 2026).
- **Conversion des types** : `"$1,234.00"` → 1234.0, `"t"/"f"` → 1/0, `"95%"` → 0.95,
  `"1.5 shared baths"` → 1.5 + indicateur partagé, dates → ancienneté en jours.
- **Équipements** : 40 indicateurs par expressions régulières robustes aux variantes de libellés
  (« Wifi », « Fast wifi – 500 Mbps »…), + nombre total d'équipements.
- **Texte** : longueur de description, vocabulaire « haut de gamme » (vue mer, piscine, luxe…).
- **Valeurs manquantes** : annonces sans prix retirées (inactives : ~45 % des lignes récentes,
  et 100 % des snapshots déc. 2025 → fév. 2026) ; les autres manquants sont laissés à
  LightGBM/XGBoost/CatBoost qui les gèrent nativement (imputation médiane pour les modèles linéaires).
- **Doublons** : une annonce présente dans plusieurs snapshots avec le même prix et les mêmes
  caractéristiques n'apporte rien → 2,1 M lignes → 1,05 M observations.

### 4. Valeurs aberrantes (`src/airbnb/features/engineering.py`)
Règles métier (10 € ≤ prix ≤ 2000 €, ≤ 16 voyageurs, nuits minimum ≤ 365) puis quantiles
0,5 %–99,5 % **par ville appris sur le train** et réappliqués tels quels au test.

### 5. Features
- Géographie : distance au centre, distance à la côte (Pays Basque), quartier.
- **Prix du voisinage** : médiane du prix (log) des 25 / 5 annonces les plus proches
  (BallTree haversine), globale et pour le même type de logement.
- **Prix de l'hôte** : prix moyen des *autres* annonces du même hôte (conciergeries).
- Ces deux encodages de la cible sont calculés **hors-fold** (GroupKFold par annonce) : une
  annonce ne voit jamais son propre prix → pas de fuite.
- Saisonnalité (mois en sin/cos) et tendance (date du snapshot), ratios lits/chambres/SdB par voyageur.

### 6. Séparation train / test — l'évaluation honnête
- **Split par annonce** (`GroupShuffleSplit` sur `id`) : une même annonce n'est jamais à la fois
  en train et en test (sinon on « reconnaît » l'annonce et le score est artificiellement bon).
- **Holdout temporel** : les snapshots de **décembre 2026 ne sont jamais vus** à l'entraînement.
  Ils servent (a) de test « dans le futur », y compris sur les annonces **apparues après**
  l'entraînement (le vrai cas d'usage : « je publie mon logement »), et (b) de flux streaming.

### 7. Modèles (`src/airbnb/models/train.py`)
Cible = `log(1 + prix)` (distribution asymétrique, erreurs relatives).

| Étape | Modèle | Rôle |
|---|---|---|
| 0 | Médiane ville × type | baseline naïve |
| 1 | Régression linéaire simple (prix ~ capacité) | modèle du sujet |
| 2 | Régression linéaire multiple (Ridge + one-hot) | modèle du sujet |
| 3 | Random Forest | premier modèle non linéaire |
| 4 | XGBoost, CatBoost, LightGBM | gradient boosting, catégories natives |
| 5 | LightGBM + **Optuna** (20 essais TPE) | optimisation des hyperparamètres |
| 6 | **Ensemble** (poids NNLS sur la validation) | modèle final |

Toutes les expériences sont tracées dans **MLflow** (paramètres, métriques globales et par
ville) ; le modèle final est enregistré dans le **Model Registry** (`airbnb-price-model`).

### 8. Serving
- `PricePredictor` (`src/airbnb/models/predictor.py`) : **un seul objet sérialisé** contient
  features, encodeurs KNN/hôte, modèles et poids → l'API, l'app et le streaming exécutent
  exactement le même code (pas d'écart entraînement / production).
- **API FastAPI** : `/predict` (prix + fourchette P10–P90 + explication SHAP), `/predict/batch`,
  `/model-info`, `/reload`, `/metrics` (Prometheus).
- **Web App Streamlit** : estimation avec explication et annonces comparables sur carte,
  performances du modèle, streaming live, exploration des données.

### 9. Streaming & MLOps
- **Kafka (Redpanda)** : le producer publie les annonces du mois de holdout comme un flux
  d'annonces nouvellement publiées ; le consumer les score par micro-batches, publie sur
  `price-predictions`, stocke en SQLite, expose débit / latence / **MAE glissante** à Prometheus.
- **Monitoring** : Grafana (dashboard provisionné), `drift.py` calcule le **PSI** par feature et
  la dérive de performance → décision `retrain`.
- **CI** (`.github/workflows/ci.yml`) : lint (ruff) + tests (pytest, données synthétiques) +
  build Docker à chaque push. **Réentraînement planifié** (`retrain.yml`) chaque mois quand
  Inside Airbnb publie de nouveaux snapshots.

## Résultats

Voir `reports/metrics.json`, la page *Performance du modèle* de l'app, et `reports/figures/`.

<!-- RESULTS:START -->
| Modèle | MAE (€) | RMSE (€) | R² | R² log | Erreur médiane | ±20 % |
|---|---|---|---|---|---|---|
| Médiane ville × type | 86.2 | 156.4 | 0.094 | 0.281 | 38.9 % | 27 % |
| Régression linéaire simple | 86.8 | 149.4 | 0.173 | 0.270 | 42.5 % | 23 % |
| Régression linéaire multiple | 56.3 | 107.3 | 0.573 | 0.703 | 24.1 % | 42 % |
| Random Forest | 45.6 | 86.8 | 0.721 | 0.801 | 19.4 % | 51 % |
| XGBoost | 40.5 | 77.4 | 0.778 | 0.841 | 16.8 % | 57 % |
| CatBoost | 39.6 | 76.1 | 0.785 | 0.848 | 16.3 % | 59 % |
| LightGBM (défaut) | 40.0 | 76.7 | 0.782 | 0.845 | 16.5 % | 58 % |
| LightGBM + Optuna | 39.8 | 76.4 | 0.784 | 0.846 | 16.4 % | 58 % |
| **Ensemble (final)** | **39.2** | 75.5 | 0.789 | 0.851 | 16.1 % | 59 % |

Par ville (ensemble, test) :

| Ville | MAE (€) | Erreur médiane | R² log | ±20 % |
|---|---|---|---|---|
| Paris | 57.8 | 16.3 % | 0.818 | 59 % |
| Lyon | 23.2 | 15.8 % | 0.732 | 60 % |
| Bordeaux | 24.1 | 14.7 % | 0.831 | 63 % |
| Pays Basque | 37.2 | 16.9 % | 0.816 | 57 % |

Test temporel (décembre 2026, jamais vu à l'entraînement) :

| Périmètre | N | MAE (€) | Erreur médiane | ±20 % |
|---|---|---|---|---|
| Toutes les annonces | 63 852 | 42.9 | 14.0 % | 65 % |
| Annonces nouvelles | 2 295 | 48.8 | 19.0 % | 52 % |

Test : 195 093 observations d'annonces jamais vues à l'entraînement (split par identifiant).
Ensemble = 0,52 CatBoost + 0,34 LightGBM + 0,14 XGBoost (poids NNLS sur la validation).
Streaming (8 000 annonces de décembre rejouées) : MAE 43,5 €, cohérente avec le test temporel → pas de dérive de performance.

![Comparaison des modèles](reports/figures/05_models_mae.png)
![Prédit vs réel](reports/figures/07_pred_vs_real.png)
<!-- RESULTS:END -->

## Arborescence

```
configs/config.yaml          paramètres (villes, seuils, holdout, MLflow, Kafka)
src/airbnb/data/             médaillon : download (bronze), silver, gold
src/airbnb/features/         aberrants + feature engineering
src/airbnb/models/           entraînement, métriques, PricePredictor, schéma d'entrée
src/airbnb/streaming/        producer / consumer Kafka
src/airbnb/monitoring/       dérive (PSI) et décision de réentraînement
src/airbnb/reporting/        figures des slides
notebooks/                   notebook de présentation du pipeline complet
api/                         FastAPI
app/                         Streamlit (front)
tests/                       pytest
monitoring/                  Prometheus + Grafana
slides/                      présentation (build_deck.js -> .pptx)
```
