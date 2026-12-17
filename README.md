# Challenge Airbnb — Estimer le prix d’une nuitée selon la saison

À quel tarif proposer un appartement pour quatre personnes à Lyon en mars, en été ou à Noël ?
L’application estime le **prix affiché par nuit** à Paris, Lyon, Bordeaux et au Pays basque.
Elle permet de comparer plusieurs dates pour le même logement et de situer son propre tarif
par rapport aux offres voisines. Les données portent sur les prix proposés. Elles ne permettent
pas de connaître le montant payé ni le nombre de nuits réservées.

**Sur les 24 730 observations du test principal**, le modèle final obtient une erreur absolue
moyenne de **54,51 €**, une erreur relative médiane de **15,8 %** et un **R² de 0,757**.

[Démarrage rapide](#démarrage-rapide) · [Résultats](#résultats) · [Notebook exécuté](notebooks/Challenge_Airbnb_pipeline.ipynb) · [Présentation](slides/Challenge_Airbnb_IA.pptx)

**Démo en ligne du groupe** · [Application](http://167.172.165.129:8501) · [API interactive](http://167.172.165.129:8000/docs) · [MLflow](http://167.172.165.129:5001)

## Démarrage rapide

Le dépôt contient le [modèle entraîné](models/model.joblib) et les [coordonnées des quartiers](models/neighbourhoods.json).
Pour lancer la démo avec les annonces comparables, il suffit de récupérer les CSV puis de
construire les tables locales. Le réentraînement est facultatif.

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
La première utilise le service `prepare` uniquement pour construire les tables à partir des CSV.
La seconde lance l’API et l’interface avec le modèle fourni.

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
make build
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

Le traitement [airbnb.data.local](src/airbnb/data/local.py) lit quatre relevés [Inside Airbnb](https://insideairbnb.com/get-the-data/) par
territoire, en décembre 2025, mars, juin et septembre 2026. **Les quatre fichiers de décembre 2025
ne contiennent aucun tarif.** Ils servent à comparer les volumes et les disponibilités. Le traitement
écarte les prix manquants de la régression.

| Étape | Volume | Contenu |
|---|---:|---|
| Sources brutes · Bronze | 397 647 lignes | 16 CSV de `dataset/`, identifiés par territoire et date de collecte |
| Nettoyage · Silver | 192 172 devis | 12 relevés avec prix positif, contrôlés puis enregistrés dans `data/silver/local/` |
| Dédoublonnage · Gold | 190 502 observations | [Tables Parquet](src/airbnb/data/gold.py) dans `data/gold/` pour le modèle, le flux et les indicateurs locaux |
| Filtrage pour la modélisation | 187 322 observations | Entraînement, validation, test principal et test temporel |

La **date de collecte** provient de `scrape_id` et détermine la séparation temporelle.
La **date de séjour** provient de `price_quote_checkin_date` et détermine la saison.
Si elle manque, le modèle utilise la date de collecte.
Deux devis portant sur des dates de séjour différentes restent distincts. Un relevé de juin
peut ainsi contenir un devis pour les fêtes de décembre.

`make build` reconstruit les tables Silver et Gold et actualise le [rapport qualité](reports/data_quality.csv),
le manifeste et les comparaisons. Les commandes historiques `make data`, `make silver` et
`make gold` correspondent à une autre chaîne de collecte. Les résultats ci-dessous reposent
uniquement sur les CSV versionnés dans `dataset/`.

## Résultats

Les valeurs ci-dessous proviennent des [métriques enregistrées](reports/metrics.json) pour
l’expérience MLflow `airbnb-saisons`. La **MAE** mesure l’écart absolu moyen en euros par nuit.
L’**erreur médiane** est la médiane des écarts absolus en pourcentage du prix affiché.
Le **R²** du tableau porte sur le prix en euros. L’application affiche aussi le R² sur l’échelle
`log(1 + prix)`, qui vaut 0,846 sur le test principal.

<!-- RESULTS:START -->

| Évaluation | Observations | MAE | Erreur médiane | R² | À ±20 % du prix |
|---|---:|---:|---:|---:|---:|
| Test principal · mars et juin 2026 | 24 730 | 54,51 € | 15,8 % | 0,757 | 59,6 % |
| Test temporel · septembre 2026 | 63 833 | 51,86 € | 15,1 % | 0,794 | 62,5 % |
| Dont identifiants absents des devis antérieurs | 7 709 | 56,24 € | 18,7 % | 0,638 | 52,7 % |

Pour un propriétaire qui publie son premier logement, la dernière ligne est la plus pertinente.
Elle porte sur les annonces absentes de l’historique tarifé. Les devis de test peuvent contenir
davantage d’informations que le formulaire d’une première annonce.

### Test principal par territoire

| Territoire | MAE | Erreur médiane | R² | À ±20 % du prix |
|---|---:|---:|---:|---:|
| Bordeaux | 28,50 € | 14,6 % | 0,798 | 63,0 % |
| Lyon | 25,32 € | 13,8 % | 0,721 | 64,3 % |
| Paris | 64,51 € | 16,1 % | 0,722 | 59,0 % |
| Pays basque | 45,44 € | 16,7 % | 0,820 | 57,1 % |

### Choix du modèle

La régression simple utilise la capacité d’accueil et atteint **113,87 €** de MAE. La régression
multiple Ridge réduit cette erreur à **70,65 €**. Le meilleur modèle individuel, CatBoost,
atteint **55,13 €**. L’ensemble réduit la MAE de **59,36 €** par rapport à la régression simple
et d’environ **0,63 €** par rapport à CatBoost.

![Comparaison des neuf approches sur cinq critères, de la médiane par ville et type de logement au modèle combiné](reports/figures/09_model_matrix.png)

Sur les [six tranches de prix](reports/price_band_confusion.json), **66,1 %** des prédictions
tombent dans la tranche du prix affiché et **98,6 %** dans cette tranche ou une tranche adjacente.

<!-- RESULTS:END -->

### Protocole d’évaluation

1. **Séparer par annonce.** Pour mars et juin, `GroupShuffleSplit` garde toutes les observations
   d’un même identifiant dans un seul jeu de données. Après filtrage, 88 891 observations servent à entraîner
   les modèles et 9 868 à régler leurs paramètres et les poids de l’ensemble. Le test principal
   porte sur d’autres identifiants.
2. **Réserver septembre.** Le seuil `holdout_from` du [fichier de configuration](configs/config.yaml)
   vaut `2026-09-01`. Tous les relevés à partir de cette date restent à part. Certaines annonces
   de septembre existaient déjà en mars ou en juin, d’où le calcul séparé sur les nouveaux identifiants.
3. **Construire les variables.** Le [prétraitement](src/airbnb/features/engineering.py) applique
   les règles métier puis les quantiles de prix de 0,5 % et 99,5 % par territoire établis
   sur l’entraînement. Les [109 variables](reports/feature_importance.csv) décrivent le logement, sa localisation
   et la saison du séjour. À l’entraînement, le calcul du prix médian des 25 voisins et des tarifs
   de l’hôte utilise cinq groupes. Chaque groupe reçoit des indicateurs calculés à partir des
   quatre autres pour exclure le prix de l’annonce à prédire.
4. **Combiner les prédictions.** Le [script d’entraînement](src/airbnb/models/train.py)
   apprend les poids sur la validation. Le modèle fourni combine CatBoost (55,1 %),
   XGBoost (22,5 %) et LightGBM (22,4 %) sur l’échelle `log(1 + prix)` avant de revenir aux euros.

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
supplémentaire enchaîne la préparation des CSV, le calcul des centres de quartier, l’entraînement,
la mesure de dérive et la génération des figures.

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
| `make all` | Reconstruire les tables, entraîner avec 20 essais Optuna, mesurer la dérive et générer les figures |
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

Le [producteur](src/airbnb/streaming/producer.py) rejoue jusqu’à 20 000 observations de septembre
sur le topic Kafka `listings` via Redpanda. Le [consommateur](src/airbnb/streaming/consumer.py)
estime les prix par lots, publie sur `price-predictions` et écrit dans SQLite. La page
[Streaming en direct](http://localhost:8501/streaming) affiche notamment l’erreur glissante sur
500 annonces. Sans Kafka, `make stream-local` réinitialise la base locale de simulation et rejoue
6 000 annonces pour une application Streamlit lancée hors Docker.

| Service local | Usage |
|---|---|
| [FastAPI](http://localhost:8000/docs) | Prédiction, [version et variables](http://localhost:8000/model-info), [métriques](http://localhost:8000/metrics) |
| [MLflow](http://localhost:5001) | Comparer les essais de l’expérience `airbnb-saisons` |
| [Prometheus](http://localhost:9090) et [Grafana](http://localhost:3000) | Suivre le débit, la latence et les erreurs du flux |

Le [rapport de dérive](reports/drift_report.json) compare les 63 833 observations de septembre
au test principal. L’indice de stabilité des prix (PSI) vaut 0,0044. La règle de détection
ne recommande pas de réentraînement pour cette campagne.

La [CI](.github/workflows/ci.yml) lance Ruff, les tests
et la construction de l’image Docker. Le [réentraînement planifié](.github/workflows/retrain.yml)
relit les CSV Git LFS du dépôt le 25 de chaque mois et archive les nouveaux résultats.
Pour intégrer des campagnes récentes à l’entraînement, ajouter les CSV et revoir `holdout_from`.

## Documents du groupe

**IPSSI · Groupe 13** — Antoine Blain, Evan Martin et Yan Langwana

La [présentation de 11 diapositives](slides/Challenge_Airbnb_IA.pptx) et le
[notebook](notebooks/Challenge_Airbnb_pipeline.ipynb) décrivent l’étude sur 16 relevés.
Le [rapport PDF](report/Rapport_Challenge_Airbnb_Groupe13.pdf) et le
[plan d’enregistrement](docs/plan_recording.md) décrivent la version antérieure sur 198 relevés.
Pour les chiffres de la version actuelle, consulter les [résultats du modèle](reports/metrics.json).
