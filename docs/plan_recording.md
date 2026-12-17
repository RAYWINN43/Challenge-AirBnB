# Plan du recording (15–20 min) — expliquer, ne pas lire

Les notes orateur détaillées sont dans `slides/Challenge_Airbnb_IA.pptx` (une par slide).

| Min | Slides | À montrer à l'écran | Message clé |
|---|---|---|---|
| 0–1 | 1–2 | slides | Le besoin : le bon prix ; la métrique : erreur en € et en % |
| 1–2 | 3 | `Makefile`, `configs/config.yaml` | Pipeline reproductible en une commande |
| 2–4 | 4 | `src/airbnb/data/download.py` → `discover()` | 198 snapshots trouvés en sondant les URLs, pas seulement le dernier |
| 4–6 | 5 | `build_dataset.py` → `clean_snapshot()`, `AMENITIES` | Étapes a–d du sujet, dédoublonnage 2,1 M → 1,05 M |
| 6–7 | 6–7 | page *Données* de l'app | Asymétrie → log(prix), localisation, saison, trou déc.–fév. |
| 7–9 | 8 | `engineering.py` → `GeoKNNPrice.oof_transform`, `tests/test_features.py` | Encodage de cible hors-fold = pas de fuite |
| 9–10 | 9 | `train.py` → `prepare()` | Split par annonce + holdout temporel |
| 10–12 | 10–13 | **MLflow UI** (`make mlflow`), page *Performance* | Linéaire simple → ensemble ; chiffres par ville ; test du futur |
| 12–14 | 14 | **Swagger** `/docs`, puis **app** : estimer un T2 à Paris, changer le quartier / la capacité | Un seul `PricePredictor` pour tous les usages ; explication SHAP |
| 14–16 | 15 | terminal `make stream-local` + page *Streaming live* (ou `docker compose` + Grafana) | Annonces jamais vues scorées en direct, MAE glissante |
| 16–18 | 16 | `.github/workflows/`, `monitoring/drift.py` | CI, dérive PSI, réentraînement mensuel |
| 18–19 | 17 | slides | Limites honnêtes et pistes |

Conseils : préparer les onglets à l'avance (app, Swagger, MLflow, Grafana), lancer le flux
2 minutes avant la démo streaming, partager l'écran en 1080p, chaque membre présente une partie.
