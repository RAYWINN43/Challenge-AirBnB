"""Tests des campagnes locales et de la sélection de saison."""
import pandas as pd
import pytest

from airbnb.data.local import paired, read_source, stay_months
from airbnb.features.comparables import MATCH_FIELDS, neighbours
from airbnb.features.engineering import add_features, season_priority


def test_december_collection_uses_campaign_not_last_scrape(tmp_path):
    folder = tmp_path / "PARISlistings.csv"
    folder.mkdir()
    path = folder / "13decembrelistings.csv"
    path.write_text("scrape_id,id,availability_30,price,last_scraped\n"
                    "20251213062844,987,12,,2026-01-02\n", encoding="utf-8")
    city, day, df = read_source(path)
    assert (city, day) == ("paris", "2025-12-13")
    assert df.price.isna().all()
    assert df.availability_30.iloc[0] == 12
    assert not stay_months(tmp_path, "paris")

    # La liste suit les dates de séjour, y compris si un CSV change en cours de session.
    quotes = folder / "juin.csv"
    quotes.write_text("price_quote_checkin_date\n2027-06-21\n2026-06-13\n2027-06-21\n"
                      "2026-12-24\nincorrect\n", encoding="utf-8")
    assert stay_months(tmp_path, "paris") == {(2026, 6), (2027, 6), (2026, 12)}
    assert not stay_months(tmp_path, "lyon")
    quotes.write_text("price_quote_checkin_date\n2028-07-14\n", encoding="utf-8")
    assert stay_months(tmp_path, "paris") == {(2028, 7)}


def test_same_listings_only():
    a = pd.DataFrame({"price": [100.0, None, 1000], "availability_30": [12, 8, 2]},
                     index=[1, 2, 3])
    b = pd.DataFrame({"price": [120.0, 60, 10], "availability_30": [9, 5, 6]},
                     index=[1, 2, 4])
    result = paired(a, b)
    assert result["shared"] == 2 and result["shared_priced"] == 1
    assert result["median_change_pct"] == pytest.approx(20)
    assert result["available_delta"] == -3
    assert pd.isna(paired(a.assign(price=float("nan")), b)["median_change_pct"])


def test_season_priorities():
    assert season_priority(pd.Series([3, 6, 7, 8, 9, 12])).tolist() == [-1, 1, 1, 1, 0, 1]


def test_price_uses_stay_and_fallback(clean_df):
    frame = clean_df.head(3).copy()
    frame["snapshot_date"] = pd.Timestamp("2026-03-21")
    frame["stay_date"] = pd.to_datetime(["2026-07-14", "2026-12-24", None])
    out = add_features(frame)
    assert out.snap_month.tolist() == [7, 12, 3]
    assert out.winter_holidays.tolist() == [0, 1, 0]
    assert out.season_priority.tolist() == [1, 1, -1]
    assert (out.snapshot_date == "2026-03-21").all()


def test_comparable_filters_and_one_price_per_listing():
    base = dict(city="paris", latitude=48.87, longitude=2.31, accommodates=4, bedrooms=2,
                beds=2, bathrooms=1, minimum_nights=2, room_type="Entire home/apt",
                property_type="Entire rental unit", snapshot_date="2026-06-21", amenities=["wifi"])
    row = dict(base, id=1, am_wifi=1, stay_date=pd.Timestamp("2026-06-21"), price=135)
    alternatives = [{field: None} for field in MATCH_FIELDS]
    alternatives += [{"am_wifi": 0}, {"stay_date": pd.Timestamp("2026-03-21")},
                     {"latitude": 48.51}, {"price": 0}]
    data = pd.DataFrame([row, dict(row, price=102, stay_date=pd.Timestamp("2026-06-03")),
                         *[{**row, "id": i, **alt} for i, alt in enumerate(alternatives, 2)]])
    assert neighbours(data, base).price.tolist() == [135]
    assert neighbours(data, dict(base, bedrooms=5)).empty
