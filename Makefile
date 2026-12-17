# Pipeline complet : make all  (données -> features -> entraînement -> rapports)
PY := .venv/bin/python
export PYTHONPATH := src
export MLFLOW_DISABLE_AGENT_HINT := 1
export GIT_PYTHON_REFRESH := quiet

.PHONY: setup data data-update build train train-fast neighbourhoods figures all api app mlflow \
        stream-local produce consume drift retrain test lint docker-up docker-down

setup:            ## environnement virtuel + dépendances
	python3 -m venv .venv && $(PY) -m pip install -U pip && $(PY) -m pip install -r requirements.txt

data:             ## découverte + téléchargement de tous les snapshots Inside Airbnb
	$(PY) -m airbnb.data.download

build:            ## consolidation, nettoyage, dédoublonnage -> parquet
	$(PY) -m airbnb.data.build_dataset

train:            ## entraînement complet + Optuna + MLflow + registry
	$(PY) -m airbnb.models.train --trials 20
	$(MAKE) neighbourhoods

train-fast:       ## entraînement rapide (échantillon, sans tuning) pour tester
	$(PY) -m airbnb.models.train --sample 20000 --trials 0 --skip rf catboost xgboost
	$(MAKE) neighbourhoods

neighbourhoods:
	$(PY) -m airbnb.models.schema

figures:          ## figures EDA + résultats pour les slides
	$(PY) -m airbnb.reporting.figures

all: data build train figures

api:              ## API FastAPI -> http://localhost:8000/docs
	.venv/bin/uvicorn api.main:app --reload --port 8000

app:              ## Web App Streamlit -> http://localhost:8501
	.venv/bin/streamlit run app/Accueil.py

mlflow:           ## interface MLflow -> http://localhost:5001
	.venv/bin/mlflow ui --backend-store-uri sqlite:///mlflow.db --port 5001

stream-local:     ## flux simulé sans Kafka (démo)
	$(PY) -m airbnb.streaming.consumer --local --rate 80 --limit 6000 --reset

produce:          ## producer Kafka (broker local du docker compose)
	$(PY) -m airbnb.streaming.producer --all --rate 100 --limit 20000

consume:          ## consumer Kafka
	$(PY) -m airbnb.streaming.consumer --reset

drift:            ## rapport de dérive -> reports/drift_report.json
	$(PY) -m airbnb.monitoring.drift

data-update:      ## ajoute uniquement les nouveaux snapshots
	$(PY) -m airbnb.data.download --incremental

retrain: data-update build train drift   ## boucle MLOps : nouvelles données -> nouveau modèle
	curl -s -X POST localhost:8000/reload || true

test:
	$(PY) -m pytest -q

lint:
	.venv/bin/ruff check src api app tests

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down
