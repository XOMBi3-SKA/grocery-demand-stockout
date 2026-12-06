"""Extract, clean and load the Favorita data into a star schema.

Output: data/processed/grocery.db (SQLite) plus one CSV per table for Power BI.
Run from the repo root:  python src/etl.py
"""
import sqlite3

import pandas as pd

from config import RAW_FILES, PROCESSED, DB_PATH, START_DATE, END_DATE, TOP_N_FAMILIES

SHOCK_START, SHOCK_END = "2016-04-16", "2016-04-24"   # week after the 16 April 2016 earthquake


def extract():
    train = pd.read_csv(RAW_FILES["train"], parse_dates=["date"],
                        usecols=["date", "store_nbr", "family", "sales", "onpromotion"])
    stores = pd.read_csv(RAW_FILES["stores"])
    holidays = pd.read_csv(RAW_FILES["holidays"], parse_dates=["date"])
    oil = pd.read_csv(RAW_FILES["oil"], parse_dates=["date"])
    return train, stores, holidays, oil


def build_dim_family(train):
    totals = train.groupby("family")["sales"].sum().sort_values(ascending=False)
    top = totals.head(TOP_N_FAMILIES).index
    return pd.DataFrame({"family_id": range(1, len(top) + 1), "family": top,
                         "sales_rank": range(1, len(top) + 1)})


def build_dim_store(train, stores):
    first_sale = train[train["sales"] > 0].groupby("store_nbr")["date"].min().rename("first_sale_date")
    dim = stores.merge(first_sale, left_on="store_nbr", right_index=True, how="left")
    dim["store_type"] = dim.pop("type")
    dim["in_forecast_set"] = dim["first_sale_date"] <= pd.Timestamp(START_DATE)
    return dim


def build_dim_date(holidays, oil):
    dates = pd.date_range(START_DATE, END_DATE, freq="D")
    d = pd.DataFrame({"date": dates})
    d["year"] = d["date"].dt.year
    d["month"] = d["date"].dt.month
    d["month_name"] = d["date"].dt.strftime("%b")
    d["day"] = d["date"].dt.day
    d["weekday_num"] = d["date"].dt.dayofweek + 1          # Monday = 1
    d["weekday"] = d["date"].dt.day_name()
    d["is_weekend"] = d["weekday_num"] >= 6
    d["is_payday"] = d["day"].eq(15) | d["date"].dt.is_month_end
    d["is_day_after_payday"] = d["day"].isin([1, 16])
    d["is_christmas_day"] = (d["month"] == 12) & (d["day"] == 25)
    d["is_new_year_day"] = (d["month"] == 1) & (d["day"] == 1)
    d["is_shock"] = d["date"].between(SHOCK_START, SHOCK_END)

    national = holidays[(holidays["locale"] == "National") & ~holidays["transferred"]
                        & (holidays["type"] != "Work Day")]
    national = national.groupby("date")["description"].first().rename("national_holiday")
    d = d.merge(national, left_on="date", right_index=True, how="left")
    d["is_national_holiday"] = d["national_holiday"].notna()

    oil_daily = (oil.set_index("date")["dcoilwtico"]
                 .reindex(pd.date_range(oil["date"].min(), END_DATE, freq="D"))
                 .ffill().bfill())
    d["oil_price"] = d["date"].map(oil_daily).round(2)
    return d


def build_fact(train, dim_store, dim_family, dim_date, holidays):
    f = train[train["date"].between(START_DATE, END_DATE)
              & train["family"].isin(dim_family["family"])].copy()

    # Add back the days the stores were shut (Christmas), so every store, family and day has a row
    grid = pd.MultiIndex.from_product([dim_date["date"], dim_store["store_nbr"], dim_family["family"]],
                                      names=["date", "store_nbr", "family"]).to_frame(index=False)
    f = grid.merge(f, on=["date", "store_nbr", "family"], how="left")
    f["row_added"] = f["sales"].isna()
    f[["sales", "onpromotion"]] = f[["sales", "onpromotion"]].fillna(0)

    f = f.merge(dim_family[["family_id", "family"]], on="family").drop(columns="family")

    # A store day with no sales in any family, on or after the store opened, is a closed day
    store_day = f.groupby(["date", "store_nbr"])["sales"].transform("sum")
    opened = f["store_nbr"].map(dim_store.set_index("store_nbr")["first_sale_date"])
    f["is_before_opening"] = f["date"] < opened
    f["is_store_closed"] = (store_day == 0) & ~f["is_before_opening"]

    # Local and regional holidays apply only to stores in that city or state
    local = holidays[(holidays["locale"] != "National") & ~holidays["transferred"]]
    city_h = local[local["locale"] == "Local"][["date", "locale_name"]].rename(columns={"locale_name": "city"})
    state_h = local[local["locale"] == "Regional"][["date", "locale_name"]].rename(columns={"locale_name": "state"})
    geo = f[["date", "store_nbr"]].drop_duplicates().merge(dim_store[["store_nbr", "city", "state"]], on="store_nbr")
    hit = pd.concat([geo.merge(city_h, on=["date", "city"]), geo.merge(state_h, on=["date", "state"])])
    hit = hit[["date", "store_nbr"]].drop_duplicates().assign(is_local_holiday=True)
    f = f.merge(hit, on=["date", "store_nbr"], how="left")
    f["is_local_holiday"] = f["is_local_holiday"].fillna(False).astype(bool)

    f["on_promotion"] = f["onpromotion"] > 0
    cols = ["date", "store_nbr", "family_id", "sales", "onpromotion", "on_promotion",
            "is_store_closed", "is_before_opening", "is_local_holiday", "row_added"]
    return f[cols].sort_values(["date", "store_nbr", "family_id"]).reset_index(drop=True)


def quality_checks(fact, dim_store, dim_family, dim_date):
    checks = {
        "one row per date, store and family": not fact.duplicated(["date", "store_nbr", "family_id"]).any(),
        "row count = days x stores x families": len(fact) == len(dim_date) * len(dim_store) * len(dim_family),
        "no negative sales": (fact["sales"] >= 0).all(),
        "every store key exists": fact["store_nbr"].isin(dim_store["store_nbr"]).all(),
        "every family key exists": fact["family_id"].isin(dim_family["family_id"]).all(),
        "every date key exists": fact["date"].isin(dim_date["date"]).all(),
        "no gaps in oil price": dim_date["oil_price"].notna().all(),
        "added rows are closed days only": fact.loc[fact["row_added"], "sales"].eq(0).all(),
    }
    for name, ok in checks.items():
        print(f"{'PASS' if ok else 'FAIL'}  {name}")
    assert all(checks.values()), "Data quality check failed"


def load(tables):
    PROCESSED.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        for name, df in tables.items():
            df.to_sql(name, con, if_exists="replace", index=False)
        con.executescript("""
            CREATE INDEX IF NOT EXISTS ix_fact_date ON fact_daily_sales(date);
            CREATE INDEX IF NOT EXISTS ix_fact_store_family ON fact_daily_sales(store_nbr, family_id);
        """)
    for name, df in tables.items():
        out = df.copy()
        for col in out.select_dtypes("datetime").columns:
            out[col] = out[col].dt.strftime("%Y-%m-%d")
        out.to_csv(PROCESSED / f"{name}.csv", index=False)
    print(f"Loaded {', '.join(f'{k} ({len(v):,})' for k, v in tables.items())}")


def main():
    train, stores, holidays, oil = extract()
    dim_family = build_dim_family(train)
    dim_store = build_dim_store(train, stores)
    dim_date = build_dim_date(holidays, oil)
    fact = build_fact(train, dim_store, dim_family, dim_date, holidays)
    quality_checks(fact, dim_store, dim_family, dim_date)
    load({"dim_date": dim_date, "dim_store": dim_store, "dim_family": dim_family,
          "fact_daily_sales": fact})


if __name__ == "__main__":
    main()
