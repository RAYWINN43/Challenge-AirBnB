import numpy as np
import pandas as pd

from airbnb.config import load_config
from airbnb.features.engineering import GeoKNNPrice, HostPrice, add_features, filter_outliers


def test_filter_outliers_reuses_train_bounds(clean_df):
    cfg = load_config()
    train, bounds = filter_outliers(clean_df, cfg)
    weird = clean_df.head(5).copy()
    weird["price"] = 99_999.0
    test, _ = filter_outliers(weird, cfg, bounds)
    assert len(test) == 0
    assert set(bounds) == {"paris", "lyon"}
    assert len(train) > 0.9 * len(clean_df)


def test_add_features(clean_df):
    df = add_features(clean_df)
    assert (df.loc[df.city == "paris", "dist_center_km"] < 15).all()
    assert df["dist_coast_km"].isna().all()  # seulement pour le Pays Basque
    assert df["month_sin"].between(-1, 1).all()


def test_knn_oof_does_not_leak_own_price(clean_df):
    df = clean_df.reset_index(drop=True)
    y = np.log1p(df["price"].to_numpy())
    y_leak = y.copy()
    y_leak[0] = 20.0  # prix absurde pour l'annonce 0
    oof = GeoKNNPrice(5).oof_transform(df, y_leak)
    # l'annonce 0 ne doit pas voir son propre prix dans sa feature
    assert oof.loc[0, "knn_logprice"] < 10


def test_host_price_excludes_own_listing():
    df = pd.DataFrame({"id": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
                       "host_id": [7, 7, 8, 8, 9, 9, 10, 10, 11, 11],
                       "snapshot_date": pd.Timestamp("2026-01-01")})
    y = np.arange(10, dtype=float)
    oof = HostPrice().oof_transform(df, y, n_splits=5)
    assert not np.isclose(oof["host_logprice"].to_numpy(), y).any()
    unknown = HostPrice().fit(df, y).transform(pd.DataFrame({"host_id": [999]}))
    assert np.isnan(unknown["host_logprice"].iloc[0])
