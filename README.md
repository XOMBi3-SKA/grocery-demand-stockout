# Grocery Demand and Stock-out Analysis

What should a grocery store order, when, and which promotions are worth running?

This project takes five years of daily sales from 54 Corporación Favorita grocery stores in Ecuador and turns them into decisions a store manager could act on next week. It follows the same pipeline as my [Pizza Place Sales project](https://github.com/XOMBi3-SKA/pizza-sales-bi-pipeline): raw CSVs go through a Python ETL into a SQLite star schema, then into a Power BI report. The new work is the analysis in between: forecasting, reorder points and promotion uplift.

**Status:** in progress. Data explored; ETL next.

## Business questions

| # | Question | Answer shown as |
|---|---|---|
| 1 | How much of each product family will each store sell over the next 4 weeks? | Forecast with a range, by store and family |
| 2 | When should each store reorder, and how much safety stock does it need? | Reorder point and stock-out risk per family |
| 3 | Do promotions lift sales, or just shift them from other days? | Promotion uplift, net of the dip after |
| 4 | Which holidays and paydays drive the biggest swings? | Demand calendar with the top 10 spike days |

Each answer ends with one recommendation and the number behind it.

## First look at the data

From [`notebooks/01_explore.ipynb`](notebooks/01_explore.ipynb), run on all 3 million rows:

- The top 10 of 33 product families make up 93% of sales, so the model keeps those 10.
- Stores close on Christmas Day and barely trade on 1 January, and some stores shut for days at a time. These are flagged as closed so the reorder logic never reads them as zero demand.
- Sales roughly doubled for a week after the April 2016 earthquake. That week is flagged as a shock and kept out of the baseline.
- Weekends carry the week: Sunday runs 29% above an average day and Thursday 21% below.

## Pipeline

```
Kaggle CSVs -> Python ETL (clean, fix types, fill gaps) -> SQLite star schema -> analysis (forecast, reorder, uplift) -> Power BI report
```

Star schema: `fact_daily_sales`, `dim_store`, `dim_family`, `dim_date`.

## Repository layout

| Folder | What goes in it |
|---|---|
| `data/raw/` | The Kaggle CSVs (not committed, see below) |
| `data/processed/` | Cleaned extracts and the SQLite database (not committed) |
| `notebooks/` | Exploration and analysis notebooks |
| `src/` | ETL and analysis code |
| `sql/` | Schema and query files |
| `powerbi/` | The .pbix report and screenshots |
| `docs/` | ER diagram and notes |

## Run it yourself

1. Install Python 3.11 or later, then `pip install -r requirements.txt`.
2. Sign in to Kaggle, join the [Store Sales: Time Series Forecasting](https://www.kaggle.com/competitions/store-sales-time-series-forecasting) competition and download the data.
3. Unzip the CSVs into `data/raw/`.
4. Open `notebooks/01_explore.ipynb` and run all cells.

## Data credit

Data: Corporación Favorita, via the Kaggle competition [Store Sales: Time Series Forecasting](https://www.kaggle.com/competitions/store-sales-time-series-forecasting). The raw files are subject to the competition rules, so this repository does not redistribute them.

## Tools

Python (pandas, statsmodels), SQLite, SQL, Power BI, GitHub.

Built by **Shahriar Kabir Adib**, Master of Business Informatics (Business Analytics), Yoobee Colleges, Auckland.
