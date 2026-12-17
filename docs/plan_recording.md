# Plan du recording (15–20 min) — expliquer, ne pas lire

Les notes orateur détaillées sont dans `slides/Challenge_Airbnb_IA.pptx` (une par slide).

| Min | Slide | À montrer à l'écran | Message clé |
|---|---|---|---|
| 0–1 | 1 | slide de titre | Le bon prix d'une nuitée ; résultat annoncé d'entrée : 39 € d'erreur moyenne, 16 % d'erreur médiane |
| 1–3 | 2 | `Makefile`, `configs/config.yaml` | Architecture du projet : données → modèle → production, CI/CD ; besoin et métriques (€ et %) |
| 3–5 | 3 | `download.py` → `discover()`, `data/bronze/_catalog.csv`, `silver.py` → `quality_checks()`, `gold.py`, `reports/data_quality.csv` | 198 snapshots trouvés en sondant les URLs ; architecture médaillon, seule la couche Gold est lue en aval |
| 5–7 | 4 | `build_dataset.py` → `clean_snapshot()`, `deduplicate()` ; page *Données* de l'app | Étapes a–d du sujet, 2,09 M → 1,03 M lignes ; prix asymétrique → log(prix) |
| 7–9 | 5 | `engineering.py` → `GeoKNNPrice.oof_transform`, `tests/test_features.py` | Prix des voisins et de l'hôte, calculés hors-fold : pas de fuite |
| 9–10 | 6 | `train.py` → `prepare()` | Séparation par annonce + holdout temporel (décembre 2026) |
| 10–12 | 7 | **MLflow UI** (`make mlflow`) | Matrice de comparaison : de la régression simple (86,8 €) à l'ensemble (39,2 €), premier sur les 5 critères |
| 12–13 | 8 | page *Performance* de l'app | Matrice de confusion : 62,6 % dans la bonne tranche, 97,7 % à une tranche près ; test du futur 14 % et 19 % ; régression déséquilibrée |
| 13–16 | 9 | `docker-compose.yml`, **Swagger** `/docs`, **app** (estimer un T2 à Paris), terminal `make stream-local` + page *Streaming en direct* | Architecture de l'application : interface, streaming, supervision ; un seul `PricePredictor` pour l'API et le flux |
| 16–18 | 10 | `.github/workflows/`, `monitoring/drift.py`, Grafana | CI, dérive PSI, réentraînement mensuel |
| 18–19 | 11 | slide de conclusion | Limites honnêtes et pistes |

Conseils : préparer les onglets à l'avance (app, Swagger, MLflow, Grafana), lancer le flux
2 minutes avant la démo streaming, partager l'écran en 1080p, chaque membre présente une partie.
