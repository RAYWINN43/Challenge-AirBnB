# Challenge Airbnb — Estimer le prix d’une nuitée selon la saison

À quel tarif proposer un appartement pour quatre personnes à Lyon en mars, en été ou à Noël ?
L’application estime le **prix affiché par nuit** à Paris, Lyon, Bordeaux et au Pays basque.
Elle permet de comparer plusieurs dates pour le même logement et de situer son propre tarif
par rapport aux offres voisines. Les données portent sur les prix proposés. Elles ne permettent
pas de connaître le montant payé ni le nombre de nuits réservées.

Le modèle est entraîné sur **les 198 snapshots Inside Airbnb publiés** pour ces quatre zones
(2020 → décembre 2026, 1,05 million d’observations). **Sur les 195 093 observations du test**,
jamais vues, il obtient une erreur absolue moyenne de **39,17 €**, une erreur relative médiane
de **16,1 %** et un **R² de 0,789**. Sur décembre 2026, mois entièrement réservé, l’erreur
médiane tombe à **14,0 %**.

[Démarrage rapide](#démarrage-rapide) · [Résultats](#résultats) · [Notebook exécuté](notebooks/Challenge_Airbnb_pipeline.ipynb) · [Présentation](slides/Challenge_Airbnb_IA.pptx)

**Démo en ligne du groupe** · [Application](http://167.172.165.129:8501) · [API interactive](http://167.172.165.129:8000/docs) · [MLflow](http://167.172.165.129:5001)

## Démarrage rapide

Le dépôt contient le [modèle entraîné](models/model.joblib) et les [coordonnées des quartiers](models/neighbourhoods.json).
L’estimation fonctionne sans aucune donnée. Les CSV détaillés de `dataset/` (Git LFS) alimentent
les comparaisons de saison ; la couche Gold des 198 snapshots (`make data build`, 1,6 Go
téléchargés) alimente la carte des annonces comparables, la page **Les données** et le flux.
Le réentraînement est facultatif.

### 1. Récupérer les données avec Git LFS

Avec Git et Git LFS installés, exécuter les commandes suivantes. Si le dépôt est déjà cloné,
lancer uniquement `git lfs pull` à sa racine.

```bash
git lfs install
git clone https://github.com/RAYWINN43/Challenge-AirBnB.git
cd Challenge-AirBnB
git lfs pull
```

Le dossier [dataset](dataset/) doit contenir **16 fichiers CSV**, soit environ **897 Mo**.
Si un petit fichier commence par `version https://git-lfs`, Git a récupéré
un pointeur. Vérifier l’installation de Git LFS et relancer `git lfs pull`.
Le [manifeste](reports/dataset_manifest.csv) indique le chemin, la taille et l’empreinte SHA-256 de chaque fichier.

### 2. Démarrer avec Docker Compose

Depuis la racine du dépôt, avec Docker en cours d’exécution, lancer ces deux commandes.
La première utilise le service `prepare` uniquement pour calculer les comparaisons de saison à
partir des CSV. La seconde lance l’API et l’interface avec le modèle fourni.

```bash
docker compose --profile training run --rm --build prepare python -m airbnb.data.local
docker compose up -d --build api webapp
```

Ouvrir [l’application](http://localhost:8501). Pour vérifier que l’API a chargé le modèle,
consulter [son état](http://localhost:8000/health) et vérifier que le champ `status` vaut `ok`.

Dans **Estimer un prix**, choisir une ville et un quartier, décrire le logement, puis sélectionner
**Haute saison**, **Basse saison** ou **Date libre**. Cliquer sur **Estimer le prix** après chaque
modification. Saisir ensuite son propre tarif pour voir l’écart avec l’estimation et la médiane des voisins.

Pour consulter les journaux, utiliser `docker compose logs api webapp`. Pour arrêter les services,
utiliser `docker compose down`.

<details>
<summary><strong>Alternative sans Docker sous Windows avec PowerShell</strong></summary>

Utiliser Python 3.12 comme dans la CI. Les commandes suivantes appellent directement
l’interpréteur de l’environnement virtuel.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:PYTHONPATH = "src"
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m airbnb.data.local
.\.venv\Scripts\python.exe -m streamlit run app/Accueil.py
```

Par défaut, Streamlit charge le modèle localement. Pour démarrer également l’API, ouvrir
un autre terminal à la racine du dépôt.

```powershell
$env:PYTHONUTF8 = "1"
.\.venv\Scripts\python.exe -m uvicorn api.main:app --port 8000
```

Pour que Streamlit utilise cette API, définir `$env:API_URL = "http://localhost:8000"` avant
de démarrer Streamlit.

</details>

<details>
<summary><strong>Alternative sans Docker sous Linux, macOS ou WSL avec Make</strong></summary>

Le [Makefile](Makefile) utilise `.venv/bin/python`. Prévoir Python 3.12, Make et, sous macOS,
le support OpenMP pour les modèles d’arbres (`brew install libomp`).

```bash
make setup
make build-local   # comparaisons de saison (CSV de dataset/)
make data build    # facultatif : 198 snapshots -> couche Gold (1,6 Go)
make app
```

Dans un autre terminal, `make api` lance FastAPI et `make mlflow` ouvre le suivi des expériences.
Chaque service occupe son propre terminal.

</details>

## Comprendre les comparaisons

| Question | Calcul |
|---|---|
| Combien proposer pour ce logement selon la saison ? | Le modèle fait varier la date du séjour en gardant les autres caractéristiques fixes. L’interface compare mars, juin, juillet, août et les fêtes de décembre selon les mois disponibles pour la ville et l’année. |
| Que proposent les voisins ? | La carte retient jusqu’à 60 annonces distinctes du même mois de séjour, toutes années confondues. Elle trie par distance dans un rayon de 1 à 20 km, fixé à 3 km par défaut. |
| Comment les prix ont-ils évolué entre deux relevés ? | La page **Les données** rapproche les annonces par identifiant, calcule la variation de chaque prix renseigné aux deux dates et en prend la médiane. |

Le [calcul saisonnier](app/seasons.py) utilise mars comme référence quand le mois est disponible.
Le modèle apprend les écarts de prix à partir des devis, sans majoration fixe en haute saison.

Pour figurer sur la [carte des comparables](src/airbnb/features/comparables.py), une annonce doit correspondre à la ville, au type de location et de bien,
à la capacité, au nombre de chambres, de lits et de salles de bain, au minimum de nuits et à tous
les équipements cochés. Avec moins de cinq offres, la médiane est fragile. Élargir le rayon permet
de chercher plus loin sans relâcher les critères. Le modèle peut fournir une estimation même si
la carte reste vide.

À Lyon, **4 387 annonces** ont un prix renseigné en juin et en septembre 2026.
La variation médiane entre ces relevés atteint **+2,56 %**. Les dates et durées des séjours proposés peuvent changer
entre deux relevés. Cette variation ne mesure donc pas à elle seule l’effet de la saison.
[Consulter les 24 comparaisons](reports/date_comparisons.csv).

## Données et préparation

[download.py](src/airbnb/data/download.py) retrouve **tous les snapshots publiés** par
[Inside Airbnb](https://insideairbnb.com/get-the-data/) : la page n’affiche que le dernier, mais
l’URL suit un motif zone / date que le script sonde depuis 2015. Les données suivent une
architecture médaillon.

| Couche | Volume | Contenu |
|---|---:|---|
| Bronze | 198 archives · 1,6 Go | `listings.csv.gz` tels que publiés, empreinte SHA-256 ([manifeste](data/bronze/manifest.csv)) |
| Silver | 2,09 M lignes | Un Parquet propre par snapshot ; 186 conformes, 12 sans aucun prix (déc. 2025 → fév. 2026) écartés ([rapport qualité](reports/data_quality.csv)) |
| Gold | 1,05 M observations | Table du modèle dédoublonnée, annonces du flux (décembre 2026), indicateurs par ville et quartier |
| Filtrage pour la modélisation | 1,03 M observations | Entraînement, validation, test et test temporel |

Les **16 CSV détaillés** de `dataset/` (quatre relevés par zone, décembre 2025 → septembre 2026)
indiquent en plus la **date de séjour** de chaque devis (`price_quote_checkin_date`).
[airbnb.data.local](src/airbnb/data/local.py) (`make build-local`) en tire les comparaisons de
l’application : relevés successifs ([24 comparaisons](reports/date_comparisons.csv)),
[qualité](reports/dataset_quality.csv) et [manifeste](reports/dataset_manifest.csv).

### Pourquoi toutes les dates

Le même pipeline a été entraîné sur ces 16 relevés seulement. Les deux modèles sont évalués sur
**les mêmes 63 852 annonces de décembre 2026**, qu’aucun n’a vues
([comparaison](reports/model_comparison.json), `python -m airbnb.reporting.compare_models`).

| Données d’entraînement | MAE | Erreur médiane | R² | À ±20 % du prix |
|---|---:|---:|---:|---:|
| **198 snapshots (2020 → 2026)** | **42,88 €** | **14,0 %** | **0,812** | **65,4 %** |
| 16 relevés (déc. 2025 → sept. 2026) | 55,48 € | 18,1 % | 0,723 | 54,0 % |

L’historique complet réduit l’erreur de 12,6 € par nuit et l’emporte dans les quatre zones :
c’est le modèle livré.

## Résultats

Les valeurs ci-dessous proviennent des [métriques enregistrées](reports/metrics.json) pour
l’expérience MLflow `airbnb-price`. La **MAE** mesure l’écart absolu moyen en euros par nuit.
L’**erreur médiane** est la médiane des écarts absolus en pourcentage du prix affiché.
Le **R²** du tableau porte sur le prix en euros ; sur l’échelle `log(1 + prix)`, il vaut 0,851
sur le test.

<!-- RESULTS:START -->

| Évaluation | Observations | MAE | Erreur médiane | R² | À ±20 % du prix |
|---|---:|---:|---:|---:|---:|
| Test (annonces jamais vues) | 195 093 | 39,17 € | 16,1 % | 0,789 | 59,2 % |
| Test temporel · décembre 2026 | 63 852 | 42,88 € | 14,0 % | 0,812 | 65,4 % |
| Dont annonces nouvelles | 2 295 | 48,82 € | 19,0 % | 0,605 | 52,2 % |

Pour un propriétaire qui publie son premier logement, la dernière ligne est la plus pertinente.

### Test par territoire

| Territoire | MAE | Erreur médiane | R² | À ±20 % du prix |
|---|---:|---:|---:|---:|
| Bordeaux | 24,11 € | 14,7 % | 0,771 | 63,1 % |
| Lyon | 23,24 € | 15,8 % | 0,663 | 59,7 % |
| Paris | 57,76 € | 16,3 % | 0,743 | 58,7 % |
| Pays basque | 37,15 € | 16,9 % | 0,778 | 57,1 % |

### Choix du modèle

La régression simple atteint **86,79 €** de MAE, la régression multiple **56,26 €**. Le meilleur
modèle individuel, CatBoost, atteint **39,59 €**. L’ensemble (**39,17 €**) est premier sur les
cinq critères et réduit la MAE de **47,6 €** par rapport à la régression simple.

![Comparaison des neuf approches sur cinq critères](reports/figures/09_model_matrix.png)

Sur les [six tranches de prix](reports/price_band_confusion.json), **62,6 %** des prédictions
tombent dans la tranche du prix affiché et **97,7 %** dans cette tranche ou une tranche adjacente.

<!-- RESULTS:END -->

### Protocole d’évaluation

1. **Séparer par annonce.** Une même annonce apparaît dans des dizaines de snapshots :
   `GroupShuffleSplit` garde toutes ses observations dans un seul jeu. 696 395 observations
   servent à entraîner, 78 437 à régler les paramètres et les poids de l’ensemble, 195 093 au test.
2. **Réserver décembre 2026.** Le seuil `holdout_from` du [fichier de configuration](configs/config.yaml)
   vaut `2026-12-01` : ces 63 852 observations ne servent qu’au test temporel et au flux streaming.
3. **Construire les variables.** Le [prétraitement](src/airbnb/features/engineering.py) applique
   les règles métier puis les quantiles de prix de 0,5 % et 99,5 % par territoire établis
   sur l’entraînement. Les [106 variables](reports/feature_importance.csv) décrivent le logement,
   sa localisation, son hôte et la saison. Le prix médian des 25 voisins et les tarifs de l’hôte
   sont calculés hors-fold, pour exclure le prix de l’annonce à prédire.
4. **Combiner les prédictions.** Le [script d’entraînement](src/airbnb/models/train.py)
   apprend les poids sur la validation : CatBoost (52,1 %), LightGBM (33,8 %) et XGBoost
   (14,2 %), sur l’échelle `log(1 + prix)` avant de revenir aux euros.

## Tester l’API

Dans [Swagger](http://localhost:8000/docs), ouvrir **POST /predict**, cliquer sur **Try it out**
et envoyer cet exemple de logement parisien pour quatre voyageurs.

```json
{
  "city": "paris",
  "latitude": 48.8606,
  "longitude": 2.3376,
  "room_type": "Entire home/apt",
  "property_type": "Entire rental unit",
  "accommodates": 4,
  "bedrooms": 2,
  "beds": 2,
  "bathrooms": 1,
  "amenities": ["wifi", "kitchen", "washer", "elevator", "tv"],
  "minimum_nights": 2,
  "number_of_reviews": 0,
  "snapshot_date": "2026-06-21"
}
```

Dans le [schéma de l’API](src/airbnb/models/schema.py), `snapshot_date` désigne la **date du
séjour demandé**. Si le champ est absent, l’API utilise la date du jour.
Les territoires acceptés sont `paris`, `lyon`, `bordeaux` et `pays-basque`.
Pour comparer plusieurs dates, envoyer une liste de logements à `POST /predict/batch`
(jusqu’à 5 000 par requête).

La [réponse individuelle](api/main.py) contient le tarif en euros, les bornes `price_low` et `price_high`,
la version du modèle et les contributions SHAP de la composante LightGBM. La fourchette utilise
les 10ᵉ et 90ᵉ centiles des erreurs du test sur l’échelle logarithmique. Sa couverture peut
varier selon le territoire et le logement. [Voir le calcul](src/airbnb/models/predictor.py).

## Réentraîner et vérifier le projet

**Le réentraînement remplace le modèle et les rapports locaux.** Pour conserver les résultats
fournis, travailler dans une copie du dépôt. Le service Docker `prepare` exécuté sans commande
supplémentaire enchaîne le téléchargement des nouveaux snapshots, les couches Silver et Gold,
les comparaisons de saison, le calcul des centres de quartier, l’entraînement, la mesure de
dérive et la génération des figures.

```bash
docker compose --profile training run --rm --build prepare
```

Docker utilise trois essais Optuna par défaut. Pour en demander vingt, ajouter `-e TRIALS=20`
avant `prepare`. Après réentraînement, redémarrer les services actifs pour charger le nouveau modèle.
MLflow conserve l’ensemble complet comme fichier `model.joblib` et enregistre la composante
LightGBM dans le registre `airbnb-price-model`.

### Commandes de développement

Après `make setup`, sous Linux, macOS ou WSL, les commandes suivantes utilisent le [Makefile](Makefile).

| Commande | Effet |
|---|---|
| `make lint` et `make test` | Lancer Ruff et les 19 tests sur données synthétiques, sans les CSV complets |
| `make train` | Après `make build`, entraîner et comparer les modèles, puis actualiser les coordonnées des quartiers |
| `make all` | Télécharger les 198 snapshots, reconstruire les tables, entraîner avec 20 essais Optuna, mesurer la dérive et générer les figures |
| `make train-fast` | Après `make build`, entraîner sur 20 000 identifiants sans optimisation, avec remplacement du modèle local |
| `make notebook` | Après l’entraînement complet, réexécuter le notebook et enregistrer ses sorties |
| `make slides` | Après l’entraînement complet, régénérer les figures et la présentation avec Node.js et npm |

La base MLflow fournie référence le répertoire `/project` du conteneur. Pour entraîner hors
Docker et conserver les nouveaux essais dans une base locale séparée, utiliser ces commandes.

```bash
export MLFLOW_TRACKING_URI=sqlite:///.venv/experiences.db
make all
.venv/bin/mlflow ui --backend-store-uri "$MLFLOW_TRACKING_URI" --port 5001
```

Les graphiques détaillés de l’application et le notebook utilisent notamment
`reports/test_predictions.parquet`, produit par l’entraînement et absent du dépôt.
Après un entraînement séparé, `make drift` actualise le rapport de dérive et `make figures`
régénère les graphiques. Les chiffres de ce README se mettent à jour manuellement.

## Rejouer les annonces et suivre les performances

Après la préparation des tables, démarrer tous les services puis lancer le producteur Kafka.

```bash
docker compose up -d --build
docker compose --profile stream run --rm producer
```

Le [producteur](src/airbnb/streaming/producer.py) rejoue jusqu’à 20 000 observations de décembre 2026
sur le topic Kafka `listings` via Redpanda. Le [consommateur](src/airbnb/streaming/consumer.py)
estime les prix par lots, publie sur `price-predictions` et écrit dans SQLite. La page
[Streaming en direct](http://localhost:8501/streaming) affiche notamment l’erreur glissante sur
500 annonces. Sans Kafka, `make stream-local` réinitialise la base locale de simulation et rejoue
6 000 annonces pour une application Streamlit lancée hors Docker.

| Service local | Usage |
|---|---|
| [FastAPI](http://localhost:8000/docs) | Prédiction, [version et variables](http://localhost:8000/model-info), [métriques](http://localhost:8000/metrics) |
| [MLflow](http://localhost:5001) | Comparer les essais de l’expérience `airbnb-price` |
| [Prometheus](http://localhost:9090) et [Grafana](http://localhost:3000) | Suivre le débit, la latence et les erreurs du flux |

Le [rapport de dérive](reports/drift_report.json) compare les annonces de décembre 2026 au
test. L’indice de stabilité des prix (PSI) vaut 0,168 (dérive modérée) et l’erreur du flux
(43,5 €) reste proche de celle du test : la règle de détection ne recommande pas de
réentraînement.

La [CI](.github/workflows/ci.yml) lance Ruff, les tests
et la construction de l’image Docker. Le [réentraînement planifié](.github/workflows/retrain.yml)
télécharge chaque mois les nouveaux snapshots, réentraîne et archive les nouveaux résultats.

## Documents du groupe

**IPSSI · Groupe 13** — Antoine Blain, Evan Martin et Yan Langwana

La [présentation de 11 diapositives](slides/Challenge_Airbnb_IA.pptx), le
[rapport PDF](report/Rapport_Challenge_Airbnb_Groupe13.pdf), le
[notebook](notebooks/Challenge_Airbnb_pipeline.ipynb) et le
[plan d’enregistrement](docs/plan_recording.md) décrivent tous le modèle livré, entraîné sur
les 198 snapshots ([résultats](reports/metrics.json)).
