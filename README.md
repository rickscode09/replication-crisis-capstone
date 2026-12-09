# Is there a replication crisis in finance?

Replication and extension of Jensen, Kelly and Pedersen (2023), *Journal of Finance*. Capstone project for AI for Finance.

## Run it in 3 steps

1. Install the packages (once): `pip install -r requirements.txt`
2. Open `replication.py` in VS Code and press the ▶ Run Python File button, or type `python replication.py`.
3. The key results print in the terminal, and a dashboard with the headline numbers, key tables and all figures opens in your browser (`results/dashboard.html`, a single file that also works offline).

To skip opening the browser, run `python replication.py --no-open` (or set `REPLICATION_NO_OPEN=1`). Full setup instructions are under [Run it](#run-it).

**Question.** Do published equity factors survive replication and new data, and does a Bayesian view of the evidence lead to better investment decisions than t-tests or machine learning?

**Investor's objective.** Decide which factors to trust and how to weight them. Success is measured by replication rate, alpha kept after publication, and Sharpe ratio, drawdown and costs of the resulting portfolios.

## Run it

You need Python 3.10 or newer. No account, API key or internet connection is needed after installing the packages.

```
python -m venv .venv
```

Activate it with `.venv\Scripts\activate` on Windows or `source .venv/bin/activate` on macOS and Linux. Then:

```
python -m pip install -r requirements.txt
python replication.py
python -m pytest
```

`python replication.py` reproduces every figure and table in about a minute. To run only the notebook:

```
jupyter nbconvert --to notebook --execute --inplace notebooks/01_main.ipynb
```

## Where to find things

| Folder or file | Content |
|---|---|
| `replication.py` | all the code, in one file. Numbered sections: 1 settings, 2 downloading, 3 loading, 4 classical tests, 5 Bayesian model, 6 out-of-sample tests, 7 investment test, 8 robustness, 9 figures and tables, 10 results summary, 11 running everything, 12 terminal summary and dashboard |
| `notebooks/01_main.ipynb` | the full analysis with explanations |
| `results/` | everything the code produces: `figures/` and `tables/` (numbered; `tab14_backtest_log` is a diagnostic log of each yearly decision), `RESULTS_SUMMARY.md` with every key number, and `dashboard.html`, a one-page summary to open in a browser |
| `docs/LEARNING_GUIDE.md` | the project in plain language |
| `docs/DEFENSE_QA.md` | likely questions with answers |
| `docs/paper_notes.md` | the paper's method and our simplifications |
| `docs/AI_USE_STATEMENT.md` | how generative AI was used in the project |
| `tests/` | checks of the model, the performance and cost measures, the diagnostic strategies, the theme clustering, and that the investment test never uses future data (on simulated and real data) |

## Data

- **Factor and market returns:** Global Factor Data, [jkpfactors.com](https://jkpfactors.com), downloaded on the date in `data/raw/MANIFEST.json`. The authors license their data as [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/): sharing is allowed for non-commercial use with credit. The files are unchanged.
- **Market return:** `ret` in the market files is already an excess return (above the risk-free rate, in US dollars), so the code does not subtract the risk-free rate again. Source: [jkpfactors.com/data](https://jkpfactors.com/data), "Returns are excess returns in USD".
- **Themes and factor details:** the authors' repository [bkelly-lab/ReplicationCrisis](https://github.com/bkelly-lab/ReplicationCrisis).

Please cite: Jensen, T. I., Kelly, B. T., and Pedersen, L. H. (2023). Is There a Replication Crisis in Finance? *Journal of Finance*, 78(5), 2465-2518.

The snapshot is frozen, so results do not change when the authors update their data. The code stops if a file has been altered.

## Packages

numpy and pandas (data), scipy (optimisation and hierarchical clustering), statsmodels (regressions and test corrections), scikit-learn (ridge, time-series cross-validation and the adjusted Rand index), matplotlib (figures), openpyxl (reads the authors' Excel file), nbformat, nbconvert and ipykernel (run the notebook), pytest (tests).
