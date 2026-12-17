"""Entraînement, comparaison et sélection des modèles (tracking MLflow).

Démarche :
 1. Séparation train / test PAR ANNONCE (GroupShuffleSplit sur `id`) : une même
    annonce, présente dans plusieurs snapshots, ne peut pas être à la fois en
    train et en test -> score honnête sur des logements jamais vus.
 2. Valeurs aberrantes : bornes apprises sur le train, réappliquées au test.
 3. Baselines du sujet : médiane par ville, régression linéaire simple
    (prix ~ capacité), régression linéaire multiple.
 4. Modèles non linéaires : RandomForest, XGBoost, LightGBM, CatBoost
    (cible = log1p(prix) : erreurs relatives, distribution moins asymétrique).
 5. Optimisation des hyperparamètres LightGBM avec Optuna.
 6. Ensemble pondéré (poids optimisés sur la validation), évaluation finale
    sur le test, enregistrement dans le Model Registry MLflow.

Usage : python -m airbnb.models.train [--trials 30] [--sample 0]
"""
from __future__ import annotations

import argparse
import json
import time

import joblib
import lightgbm as lgb
import mlflow
import numpy as np
import optuna
import pandas as pd
from catboost import CatBoostRegressor
from scipy.optimize import nnls
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

from airbnb.config import ROOT, load_config
from airbnb.features.engineering import (
    CATEGORICAL,
    GeoKNNPrice,
    HostPrice,
    add_features,
    filter_outliers,
    to_model_matrix,
)
from airbnb.models.metrics import regression_report
from airbnb.models.predictor import PricePredictor, _predict

TARGET = "price"
DROP = {"id", "host_id", "price", "snapshot_date", "stay_date", "is_holdout"}
DEFAULT_FIELDS = [  # champs remplis par la médiane de la ville s'ils manquent à l'inférence
    "bedrooms", "beds", "bathrooms", "minimum_nights", "maximum_nights", "availability_30",
    "availability_60", "availability_90", "availability_365", "host_listings_count",
    "host_total_listings_count", "calculated_host_listings_count", "n_amenities",
    "desc_len", "host_since_days", "host_is_superhost", "host_has_profile_pic",
    "host_identity_verified", "instant_bookable", "has_availability", "has_license",
    "host_response_rate", "host_acceptance_rate", "number_of_reviews",
    "number_of_reviews_ltm", "number_of_reviews_l30d", "bath_shared", "luxury_words",
]


def group_split(df, test_size, seed):
    gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
    tr, te = next(gss.split(df, groups=df["id"]))
    return df.iloc[tr].copy(), df.iloc[te].copy()


def top_categories(df, col, min_count=30, max_n=80):
    vc = df[col].value_counts()
    return [str(x) for x in vc[vc >= min_count].index[:max_n]]


def prepare(cfg, sample: int = 0):
    df = pd.read_parquet(ROOT / cfg["data"]["gold_dir"] / "listings_model.parquet")
    if sample:
        ids = df["id"].drop_duplicates().sample(sample, random_state=0)
        df = df[df["id"].isin(ids)]
    # Holdout temporel : le dernier mois n'est jamais vu à l'entraînement
    future = df[df["is_holdout"]].copy()
    df = df[~df["is_holdout"]]
    future_new = ~future["id"].isin(df["id"])  # annonces apparues après l'entraînement

    seed = cfg["split"]["random_state"]
    train, test = group_split(df, cfg["split"]["test_size"], seed)
    train, bounds = filter_outliers(train, cfg)
    test, _ = filter_outliers(test, cfg, bounds)
    future["is_new"] = future_new
    future, _ = filter_outliers(future, cfg, bounds)
    train, valid = group_split(train, 0.1, seed + 1)

    train, valid, test, future = (add_features(d) for d in (train, valid, test, future))
    y = {k: np.log1p(d[TARGET].to_numpy()) for k, d in
         (("train", train), ("valid", valid), ("test", test), ("future", future))}

    k = cfg["features"]["knn_neighbors"]
    train_knn = GeoKNNPrice(k).oof_transform(train, y["train"])
    train_host = HostPrice().oof_transform(train, y["train"])
    # Pour valid/test et l'inférence : encodeurs ajustés sur tout le train
    knn = GeoKNNPrice(k).fit(train, y["train"])
    host = HostPrice().fit(train, y["train"])
    train = pd.concat([train, train_knn, train_host], axis=1)
    valid = pd.concat([valid, knn.transform(valid), host.transform(valid)], axis=1)
    test = pd.concat([test, knn.transform(test), host.transform(test)], axis=1)
    future = pd.concat([future, knn.transform(future), host.transform(future)], axis=1)

    feature_cols = [c for c in train.columns if c not in DROP | {"is_new"}]
    categories = {c: top_categories(train, c, max_n=60 if c == "property_type" else 400)
                  for c in CATEGORICAL}
    X = {k: to_model_matrix(d, feature_cols, categories) for k, d in
         (("train", train), ("valid", valid), ("test", test), ("future", future))}

    defaults = {"_global": train[DEFAULT_FIELDS].median(numeric_only=True).to_dict()}
    for city, g in train.groupby("city"):
        defaults[city] = g[DEFAULT_FIELDS].median(numeric_only=True).to_dict()
    meta = dict(knn=knn, host=host, feature_cols=feature_cols, categories=categories,
                defaults=defaults, bounds=bounds, frames=(train, valid, test, future))
    return X, y, meta


# --------------------------------------------------------------------------- modèles
def fit_linear_simple(X, y):
    m = make_pipeline(SimpleImputer(strategy="median"), LinearRegression())
    return m.fit(X[["accommodates"]], y)


def fit_linear_multiple(X, y):
    num = [c for c in X.columns if c not in CATEGORICAL]
    cat = [c for c in ["city", "room_type", "property_type"] if c in X]
    pre = ColumnTransformer([
        ("num", make_pipeline(SimpleImputer(strategy="median"), StandardScaler()), num),
        ("cat", OneHotEncoder(handle_unknown="ignore", min_frequency=50), cat),
    ])
    return make_pipeline(pre, Ridge(alpha=1.0)).fit(X, y)


def _rf_matrix(X):
    Xn = X.copy()
    for c in Xn.select_dtypes("category"):
        Xn[c] = Xn[c].cat.codes
    return Xn.fillna(-1)


def fit_rf(X, y):
    rf = RandomForestRegressor(n_estimators=100, min_samples_leaf=5, max_features=0.4, max_depth=24,
                               max_samples=min(300_000, len(X)), n_jobs=-1, random_state=0)
    return rf.fit(_rf_matrix(X), y)


LGB_BASE = dict(objective="regression", n_estimators=6000, learning_rate=0.05,
                num_leaves=255, min_child_samples=20, subsample=0.8, subsample_freq=1,
                colsample_bytree=0.6, reg_lambda=1.0, max_cat_to_onehot=8,
                cat_smooth=20, n_jobs=-1, verbose=-1, random_state=0)


def fit_lgb(Xtr, ytr, Xva, yva, **params):
    p = {**LGB_BASE, **params}
    m = lgb.LGBMRegressor(**p)
    m.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="l1",
          callbacks=[lgb.early_stopping(150, verbose=False)])
    return m


def fit_xgb(Xtr, ytr, Xva, yva):
    m = XGBRegressor(n_estimators=3000, learning_rate=0.08, max_depth=9,
                     min_child_weight=5, subsample=0.8, colsample_bytree=0.6,
                     tree_method="hist", enable_categorical=True, max_cat_to_onehot=8,
                     max_cat_threshold=32, early_stopping_rounds=100, eval_metric="mae", n_jobs=-1,
                     random_state=0)
    return m.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)


def fit_cat(Xtr, ytr, Xva, yva):
    def s(X):
        X = X.copy()
        for c in X.select_dtypes("category"):
            X[c] = X[c].astype(str)
        return X
    cats = [c for c in CATEGORICAL if c in Xtr]
    m = CatBoostRegressor(iterations=4000, learning_rate=0.1, depth=8, loss_function="RMSE",
                          eval_metric="MAE", od_type="Iter", od_wait=100, metric_period=100, thread_count=-1,
                          random_seed=0, verbose=False)
    return m.fit(s(Xtr), ytr, cat_features=cats, eval_set=(s(Xva), yva), use_best_model=True)


def tune_lgb(Xtr, ytr, Xva, yva, n_trials: int):
    """Optuna sur un sous-échantillon (rapide), puis réentraînement complet."""
    rng = np.random.default_rng(0)
    idx = rng.choice(len(Xtr), size=min(len(Xtr), 200_000), replace=False)
    Xs, ys = Xtr.iloc[idx], ytr[idx]

    def objective(trial):
        params = dict(
            learning_rate=0.1,
            num_leaves=trial.suggest_int("num_leaves", 31, 511, log=True),
            min_child_samples=trial.suggest_int("min_child_samples", 5, 100, log=True),
            colsample_bytree=trial.suggest_float("colsample_bytree", 0.3, 1.0),
            subsample=trial.suggest_float("subsample", 0.5, 1.0),
            reg_lambda=trial.suggest_float("reg_lambda", 1e-3, 30, log=True),
            reg_alpha=trial.suggest_float("reg_alpha", 1e-3, 10, log=True),
            min_split_gain=trial.suggest_float("min_split_gain", 0, 0.05),
            cat_smooth=trial.suggest_float("cat_smooth", 1, 100, log=True),
        )
        m = fit_lgb(Xs, ys, Xva, yva, **params)
        return float(np.mean(np.abs(np.expm1(m.predict(Xva)) - np.expm1(yva))))

    study = optuna.create_study(direction="minimize",
                                sampler=optuna.samplers.TPESampler(seed=0))
    study.optimize(objective, n_trials=n_trials, show_progress_bar=False)
    return study.best_params, study.best_value


def ensemble_weights(preds: dict, y: np.ndarray) -> dict:
    """Moindres carrés non négatifs sur la validation (log), normalisés."""
    names = list(preds)
    w, _ = nnls(np.column_stack([preds[n] for n in names]), y)
    w = w / w.sum() if w.sum() > 0 else np.ones(len(names)) / len(names)
    return {n: float(x) for n, x in zip(names, w) if x > 0.01}


# --------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--sample", type=int, default=0, help="nb d'annonces (0 = toutes)")
    ap.add_argument("--skip", nargs="*", default=[], help="modèles à ne pas entraîner")
    args = ap.parse_args()

    cfg = load_config()
    mlflow.set_tracking_uri(cfg["mlflow"]["tracking_uri"])
    name = cfg["mlflow"]["experiment"]
    if mlflow.get_experiment_by_name(name) is None:
        mlflow.create_experiment(name, artifact_location=(ROOT / "mlruns" / name).as_uri())
    mlflow.set_experiment(name)
    optuna.logging.set_verbosity(optuna.logging.WARNING)

    t0 = time.time()
    X, y, meta = prepare(cfg, args.sample)
    Xtr, Xva, Xte = X["train"], X["valid"], X["test"]
    ytr, yva, yte = y["train"], y["valid"], y["test"]
    print(f"train={len(Xtr):,} valid={len(Xva):,} test={len(Xte):,} "
          f"features={len(meta['feature_cols'])} ({time.time()-t0:.0f}s)")

    results, models, valid_preds = {}, {}, {}
    results["split"] = {name: len(frame) for name, frame in X.items()}
    test_frame = meta["frames"][2]

    def log_run(name, model, pred_te, pred_va=None, params=None):
        rep = regression_report(np.expm1(yte), np.expm1(pred_te))
        rep_city = {c: regression_report(np.expm1(yte[m]), np.expm1(pred_te[m]))
                    for c in test_frame["city"].unique()
                    for m in [(test_frame["city"] == c).to_numpy()]}
        with mlflow.start_run(run_name=name):
            mlflow.log_params({"model": name, "n_train": len(Xtr), **(params or {})})
            mlflow.log_metrics({f"test_{k}": v for k, v in rep.items()})
            for c, r in rep_city.items():
                mlflow.log_metrics({f"test_{c}_mae": r["mae"], f"test_{c}_r2": r["r2"]})
        results[name] = {**rep, "by_city": rep_city}
        if pred_va is not None:
            models[name], valid_preds[name] = model, pred_va
        print(f"{name:<20} MAE={rep['mae']:6.2f}€  RMSE={rep['rmse']:7.2f}  "
              f"R2={rep['r2']:.3f}  MdAPE={rep['mdape']:.1f}%  ±20%={rep['within_20pct']:.1f}%"
              f"  ({time.time()-t0:.0f}s)")

    # Baseline 0 : médiane du prix par ville x type
    tr = meta["frames"][0]
    med = tr.groupby(["city", "room_type"])["price"].median()
    p = test_frame.set_index(["city", "room_type"]).index.map(med).to_numpy(dtype=float)
    p = np.where(np.isnan(p), np.nanmedian(p), p)
    log_run("baseline_median", None, np.log1p(p))

    m = fit_linear_simple(Xtr, ytr)
    log_run("linreg_simple", m, m.predict(Xte[["accommodates"]]))
    m = fit_linear_multiple(Xtr, ytr)
    log_run("linreg_multiple", m, m.predict(Xte))
    if "rf" not in args.skip:
        m = fit_rf(Xtr, ytr)
        log_run("random_forest", m, m.predict(_rf_matrix(Xte)))

    if "xgboost" not in args.skip:
        m = fit_xgb(Xtr, ytr, Xva, yva)
        log_run("xgboost", m, m.predict(Xte), m.predict(Xva), {"best_iter": m.best_iteration})
    if "catboost" not in args.skip:
        m = fit_cat(Xtr, ytr, Xva, yva)
        log_run("catboost", m, _predict(m, Xte), _predict(m, Xva),
                {"best_iter": m.get_best_iteration()})

    m = fit_lgb(Xtr, ytr, Xva, yva)
    log_run("lgbm_default", m, m.predict(Xte), m.predict(Xva), {"best_iter": m.best_iteration_})

    if args.trials > 0:
        best, val = tune_lgb(Xtr, ytr, Xva, yva, args.trials)
        print(f"Optuna best valid MAE (sous-échantillon) = {val:.2f}€ {best}")
        m = fit_lgb(Xtr, ytr, Xva, yva, **best)
        log_run("lightgbm", m, m.predict(Xte), m.predict(Xva),
                {**best, "best_iter": m.best_iteration_})
    else:
        models["lightgbm"], valid_preds["lightgbm"] = models.pop("lgbm_default"), \
            valid_preds.pop("lgbm_default")
    models.pop("lgbm_default", None)
    valid_preds.pop("lgbm_default", None)

    # Ensemble
    weights = ensemble_weights(valid_preds, yva)
    results["weights"] = weights
    print("poids de l'ensemble :", weights)
    predictor = PricePredictor(models={n: models[n] for n in weights}, weights=weights,
                               feature_cols=meta["feature_cols"],
                               categories=meta["categories"], knn=meta["knn"], host=meta["host"],
                               defaults=meta["defaults"], price_bounds=meta["bounds"],
                               version=time.strftime("%Y%m%d-%H%M"))
    if "lightgbm" not in predictor.models:  # nécessaire pour l'explicabilité
        predictor.models["lightgbm"] = models["lightgbm"]
    total = sum(weights.values())
    pred_te = sum(w * _predict(models[n], Xte) for n, w in weights.items()) / total
    log_run("ensemble", None, pred_te)

    resid = yte - pred_te
    predictor.metrics = {**{k: v for k, v in results["ensemble"].items() if k != "by_city"},
                         "resid_q10": float(np.quantile(resid, 0.1)),
                         "resid_q90": float(np.quantile(resid, 0.9))}

    # Test temporel : snapshots du dernier mois (jamais vus), et parmi eux les
    # annonces totalement nouvelles (scénario "je publie mon logement")
    fut, Xfu, yfu = meta["frames"][3], X["future"], y["future"]
    if len(Xfu):
        pred_fu = sum(w * _predict(models[n], Xfu) for n, w in weights.items()) / total
        new = fut["is_new"].to_numpy(dtype=bool)
        temporal = {"future_all": regression_report(np.expm1(yfu), np.expm1(pred_fu))}
        if new.sum() > 20:
            temporal["future_new_listings"] = regression_report(np.expm1(yfu[new]),
                                                                np.expm1(pred_fu[new]))
        temporal["n_future"], temporal["n_future_new"] = int(len(yfu)), int(new.sum())
        results["temporal"] = temporal
        with mlflow.start_run(run_name="temporal_holdout"):
            for name, rep in temporal.items():
                if isinstance(rep, dict):
                    mlflow.log_metrics({f"{name}_{k}": v for k, v in rep.items()})
        for name, rep in temporal.items():
            if isinstance(rep, dict):
                print(f"{name:<20} MAE={rep['mae']:6.2f}€  R2={rep['r2']:.3f}  "
                      f"MdAPE={rep['mdape']:.1f}%  ±20%={rep['within_20pct']:.1f}%")
        predictor.metrics["future_all_mae"] = temporal["future_all"]["mae"]

    # Sauvegarde + registry
    out = ROOT / cfg["serving"]["model_path"]
    out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(predictor, out, compress=3)
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "metrics.json").write_text(json.dumps(results, indent=2))
    # prédictions de test pour l'analyse d'erreurs / slides
    pd.DataFrame({"id": test_frame["id"].to_numpy(), "city": test_frame["city"].to_numpy(),
                  "room_type": test_frame["room_type"].to_numpy(),
                  "price": np.expm1(yte), "pred": np.expm1(pred_te)}
                 ).to_parquet(reports / "test_predictions.parquet", index=False)
    imp = pd.Series(models["lightgbm"].booster_.feature_importance("gain"),
                    index=meta["feature_cols"]).sort_values(ascending=False)
    imp.to_csv(reports / "feature_importance.csv", header=["gain"])
    # échantillon de référence pour la détection de dérive (monitoring)
    meta["frames"][2].sample(min(20_000, len(test_frame)), random_state=0).to_parquet(
        reports / "reference_sample.parquet", index=False)

    with mlflow.start_run(run_name="final_model"):
        mlflow.log_params({"weights": json.dumps(weights), "version": predictor.version})
        mlflow.log_metrics({f"test_{k}": v for k, v in predictor.metrics.items()})
        mlflow.log_artifact(str(out))
        mlflow.log_artifact(str(reports / "metrics.json"))
        mlflow.log_artifact(str(reports / "feature_importance.csv"))
        try:
            mlflow.lightgbm.log_model(models["lightgbm"], name="lightgbm",
                                      registered_model_name=cfg["mlflow"]["registered_model"])
        except Exception as e:  # le registry ne doit pas bloquer l'entraînement
            print("[warn] registry:", e)
    print(f"Modèle sauvegardé -> {out}  ({time.time()-t0:.0f}s)")


if __name__ == "__main__":
    main()
