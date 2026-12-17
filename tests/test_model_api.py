import numpy as np
from fastapi.testclient import TestClient

from airbnb.models.metrics import regression_report
from airbnb.models.schema import ListingInput, to_frame

EXAMPLE = ListingInput.model_config["json_schema_extra"]["example"]


def test_predictor_learns_location_and_size(predictor):
    p, _ = predictor
    small = {**EXAMPLE, "accommodates": 2, "bedrooms": 1}
    big = {**EXAMPLE, "accommodates": 7, "bedrooms": 3}
    far = {**EXAMPLE, "latitude": 48.95, "longitude": 2.50}
    ps, pb, pf = p.predict(to_frame([ListingInput(**d) for d in (small, big, far)]))
    assert 20 < ps < 1000
    assert pb > ps and pf < pb


def test_interval_and_explain(predictor):
    p, _ = predictor
    df = to_frame([ListingInput(**EXAMPLE)])
    lo, hi = p.predict_interval(df)
    assert lo[0] < p.predict(df)[0] < hi[0]
    ex = p.explain(df)
    assert ex and {"feature", "effect_pct"} <= set(ex[0])


def test_metrics():
    r = regression_report([100, 200], [110, 180])
    assert np.isclose(r["mae"], 15) and r["within_10pct"] == 100


def test_api(predictor, monkeypatch):
    _, path = predictor
    monkeypatch.setenv("MODEL_PATH", str(path))
    monkeypatch.setenv("PRED_LOG", str(path.parent / "log.jsonl"))
    import api.main as main
    main._state.clear()
    client = TestClient(main.app)
    assert client.get("/health").json()["status"] == "ok"
    r = client.post("/predict", json=EXAMPLE)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["price_low"] <= body["price"] <= body["price_high"]
    r = client.post("/predict/batch", json=[EXAMPLE, {**EXAMPLE, "city": "lyon",
                                                      "latitude": 45.76, "longitude": 4.83}])
    assert r.status_code == 200 and len(r.json()) == 2
    assert client.post("/predict", json={**EXAMPLE, "accommodates": 99}).status_code == 422
    assert "predicted_price_eur" in client.get("/metrics").text


def test_present_nan_is_not_replaced_by_defaults(predictor):
    """Régression : un NaN fourni doit rester NaN (comme à l'entraînement) ;
    seule une colonne absente reçoit la valeur par défaut de la ville."""
    p, _ = predictor
    df = to_frame([ListingInput(**EXAMPLE)])
    with_nan = df.assign(bathrooms=np.nan)
    assert np.isnan(p._prepare(with_nan)["bathrooms"].iloc[0])
    absent = df.drop(columns=["bathrooms"])
    assert p._prepare(absent)["bathrooms"].iloc[0] == p.defaults["_global"]["bathrooms"]
