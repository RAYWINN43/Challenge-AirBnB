# Plan du recording (15–20 min) — expliquer, ne pas lire

Les notes orateur détaillées sont dans `slides/Challenge_Airbnb_IA.pptx` (une par slide).

| Min | Slides | À montrer à l'écran | Message clé |
|---|---|---|---|
| 0–1 | 1–2 | slides | Le besoin : le bon prix ; la métrique : erreur en € et en % |
| 1–2 | 3 | `Makefile`, `configs/config.yaml` | Pipeline reproductible en une commande |
| 2–3 | 4 | `src/airbnb/data/download.py` → `discover()` | 198 snapshots trouvés en sondant les URLs, pas seulement le dernier |
| 3–4 | 5 | `data/bronze/_catalog.csv`, `silver.py` → `quality_checks()`, `gold.py`, `reports/data_quality.csv`, page *Données* (bloc médaillon) | Architecture médaillon : brut immuable → nettoyé et contrôlé → tables prêtes ; tout le reste ne lit que Gold |
| 4–6 | 6 | `build_dataset.py` → `clean_snapshot()`, `AMENITIES`, `deduplicate()` | Étapes a–d du sujet, dédoublonnage 2,1 M → 1,05 M |
| 6–7 | 7–8 | page *Données* de l'app | Asymétrie → log(prix), localisation, saison, trou déc.–fév. |
| 7–9 | 9 | `engineering.py` → `GeoKNNPrice.oof_transform`, `tests/test_features.py` | Encodage de cible hors-fold = pas de fuite |
| 9–10 | 10 | `train.py` → `prepare()` | Split par annonce + holdout temporel |
| 10–12 | 11–14 | **MLflow UI** (`make mlflow`), page *Performance* | Linéaire simple → ensemble ; chiffres par ville ; test du futur |
| 12–14 | 15 | **Swagger** `/docs`, puis **app** : estimer un T2 à Paris, changer le quartier / la capacité | Un seul `PricePredictor` pour tous les usages ; explication SHAP |
| 14–16 | 16 | terminal `make stream-local` + page *Streaming en direct* (ou `docker compose` + Grafana) | Annonces jamais vues scorées en direct, MAE glissante |
| 16–18 | 17 | `.github/workflows/`, `monitoring/drift.py` | CI, dérive PSI, réentraînement mensuel |
| 18–19 | 18 | slides | Limites honnêtes et pistes |

Conseils : préparer les onglets à l'avance (app, Swagger, MLflow, Grafana), lancer le flux
2 minutes avant la démo streaming, partager l'écran en 1080p, chaque membre présente une partie.
