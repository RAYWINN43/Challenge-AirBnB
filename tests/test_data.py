import numpy as np

from airbnb.data.build_dataset import AMENITIES


def test_clean_snapshot_types(clean_df):
    df = clean_df
    assert df["price"].dtype.kind == "f" and (df["price"] > 0).all()
    assert set(df["host_is_superhost"].dropna().unique()) <= {0.0, 1.0}
    assert df["host_response_rate"].max() <= 1.0
    # "Half-bath" -> 0.5, "1 shared bath" -> 1 + flag partagé
    assert df["bathrooms"].min() == 0.5
    assert df["bath_shared"].sum() > 0
    assert all(f"am_{k}" in df for k in AMENITIES)
    assert df["am_wifi"].sum() > 0 and df["am_pool"].sum() > 0
    assert {"city", "snapshot_date", "host_since_days", "n_amenities"} <= set(df.columns)
    assert not {"amenities", "description", "license"} & set(df.columns)


def test_no_missing_coordinates(clean_df):
    assert np.isfinite(clean_df[["latitude", "longitude"]].to_numpy()).all()
