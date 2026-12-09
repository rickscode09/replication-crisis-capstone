"""All the code of the project, in one file.

Replication and extension of Jensen, Kelly and Pedersen (2023), "Is There a
Replication Crisis in Finance?", Journal of Finance 78(5).

Reproduce every number, table and figure with one command (or the Run button
in VS Code):

    python replication.py              add --no-open to skip opening the browser

It checks the data, runs notebooks/01_main.ipynb from top to bottom (about a minute),
collects the key results in results/RESULTS_SUMMARY.md, prints a short summary in
the terminal and opens results/dashboard.html in the browser. The notebook imports
this file with `import replication as rp`.

Contents (search for the numbered headings)
--------------------------------------------
 1. Settings                 folders, random seed and research choices
 2. Downloading the data     gets the raw files once and checks they never change
 3. Loading the data         turns raw files into clean tables
 4. Classical tests          t-tests and multiple-testing corrections
 5. The Bayesian model       the paper's hierarchical model, in five steps
 6. Out-of-sample tests      do factors keep working on later data?
 7. Investment test          ten ways of building a portfolio, year by year
 8. Robustness checks        regions, periods, prior, Spain
 9. Figures and tables       one consistent style, saved in results/
10. Results summary          writes results/RESULTS_SUMMARY.md
11. Running everything       what `python replication.py` does
12. Terminal summary and     shows the key results in the terminal and in a
    dashboard                one-page web dashboard (results/dashboard.html)

Convention used everywhere: returns are in PERCENT PER MONTH, one row per month
and one column per factor.

How the pieces fit together
---------------------------
The notebook tells the story; this file does the work. A typical path through it:

    load_factor_returns / load_market      raw files -> tables of monthly returns
    hedge_and_scale                        remove market risk, put factors on one scale
    fit_model                              the Bayesian model: what each factor's
                                           alpha really is, and how sure we can be
    run_backtest                           each December, every method picks weights
                                           using only the past; we record what they earn
    performance_table, save_table, ...     turn results into the numbered tables/figures
"""
import argparse
import base64
import datetime
import hashlib
import html
import json
import os
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

# The packages below are not part of Python itself; requirements.txt lists them.
# If one is missing, print one clear line instead of a long error message.
try:
    import matplotlib.pyplot as plt
    import numpy as np
    import pandas as pd
    import statsmodels.api as sm
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.optimize import minimize
    from scipy.spatial.distance import squareform
    from scipy.stats import norm
    from sklearn.linear_model import Ridge
    from sklearn.metrics import adjusted_rand_score
    from sklearn.model_selection import TimeSeriesSplit
    from statsmodels.stats.multitest import multipletests
except ModuleNotFoundError as missing:
    # A few packages are imported under a different name than they are installed.
    INSTALL_NAMES = {"sklearn": "scikit-learn"}
    package = (missing.name or "?").split(".")[0]
    raise SystemExit(f"Missing package {INSTALL_NAMES.get(package, package)} "
                     f"— run: pip install -r requirements.txt") from None


# ======================================================================================
# 1. SETTINGS
# ======================================================================================
# Settings shared by every section: folders, random seed and research choices.
#
# Keeping them in one place means a choice is made once, is easy to find, and
# cannot silently differ between two parts of the project.

# ---- Folders -----------------------------------------------------------------
# Path(__file__) is this file, so the project works wherever the folder is placed.
PROJECT_DIR = Path(__file__).resolve().parent
RAW_DIR = PROJECT_DIR / "data" / "raw"
RESULTS_DIR = PROJECT_DIR / "results"          # everything the code produces
FIGURE_DIR = RESULTS_DIR / "figures"
TABLE_DIR = RESULTS_DIR / "tables"

# ---- Reproducibility ---------------------------------------------------------
# Every random draw (the bootstraps) starts from this seed, so each run gives
# exactly the same numbers.
SEED = 1

# ---- Sample choices ----------------------------------------------------------
PAPER_END = "2020-12-31"        # last month in the paper's figures (Fig. 2 and 14)
MIN_STOCKS_PER_LEG = 5          # paper p. 23: at least 5 stocks in each leg
MIN_MONTHS = 60                 # paper p. 23: at least 60 monthly observations

# ---- Model choices -----------------------------------------------------------
# Volatility grows with the square root of time, so 10% a year is 10 / sqrt(12),
# about 2.89% a month.
TARGET_VOL = 10 / 12 ** 0.5     # 10% a year, as % per month (paper p. 23 and p. 51)
CRITICAL_Z = 1.96               # significance cut-off (paper eq. 26)
N_THEMES = 13                   # number of themes (clusters), paper p. 24
N_BOOTSTRAP = 10_000            # paper p. 51
N_BOOTSTRAP_YEARLY = 1_000      # authors' own code uses 1,000 for yearly re-estimation

# ---- Investment test ---------------------------------------------------------
MIN_KNOWN_FACTORS = 30          # start investing once 30 factors have been published
COSTS_BPS = [0, 10, 25, 50]     # assumed cost per unit of turnover, in basis points


# ======================================================================================
# 2. DOWNLOADING AND CHECKING THE RAW DATA
# ======================================================================================
# Download the raw data once and record exactly what was downloaded.
#
# The files are stored in data/raw/ and shipped with the project, so normally this
# step has nothing to do. It only downloads files that are missing.

JKP_URL = "https://jkpfactors-data.s3.amazonaws.com/public/"

# The theme labels and factor details come from the authors' GitHub repository.
# The long code is a commit id: it pins one exact version of the files.
GITHUB_URL = (
    "https://raw.githubusercontent.com/bkelly-lab/ReplicationCrisis/"
    "67174c7f170bf8b952b3c86876f187fd9970b5ba/GlobalFactors/"
)


def jkp_file_url(region, selector, weighting):
    """Build the web address of one JKP file (%5B and %5D are square brackets)."""
    # Example result: .../%5Busa%5D_%5Ball_factors%5D_%5Bmonthly%5D_%5Bvw_cap%5D.zip
    parts = [region, selector, "monthly", weighting]
    return JKP_URL + "_".join(f"%5B{part}%5D" for part in parts) + ".zip"


def list_of_files():
    """Return a dictionary {local file name: web address} of all raw files."""
    files = {}
    for region in ["usa", "esp", "developed", "emerging", "world"]:
        # Factor returns: capped value weights, the paper's main choice.
        files[f"{region}_factors_vw_cap.zip"] = jkp_file_url(region, "all_factors", "vw_cap")
        # Market return: ordinary value weights, as in the authors' code.
        files[f"{region}_market_vw.zip"] = jkp_file_url(region, "mkt", "vw")
    # Equal-weighted US factors, used only as a robustness check.
    files["usa_factors_ew.zip"] = jkp_file_url("usa", "all_factors", "ew")
    files["factor_details.xlsx"] = GITHUB_URL + "Factor%20Details.xlsx"
    files["cluster_labels.csv"] = GITHUB_URL + "Cluster%20Labels.csv"
    return files


def sha256(path):
    """Return the file's SHA-256 hash: a fingerprint that changes if the file does."""
    # Changing even one byte of the file gives a completely different hash, so
    # comparing hashes is a reliable way to check a file is unchanged.
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download_missing_files():
    """Download files that are not in data/raw/ yet and update MANIFEST.json."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = RAW_DIR / "MANIFEST.json"
    # MANIFEST.json records, for every file, where it came from, when it was
    # downloaded, its size and its hash. Start from the existing record, if any.
    manifest = {}
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    for file_name, url in list_of_files().items():
        path = RAW_DIR / file_name
        if path.exists():
            continue                    # already there: never download it again
        print("Downloading", file_name)
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                path.write_bytes(response.read())
        except OSError as error:
            raise RuntimeError(
                f"Could not download {file_name}. Download it by hand from {url} "
                f"and save it as {path}"
            ) from error
        # Record the new file, and save the record straight away so a later failure
        # does not lose it.
        manifest[file_name] = {
            "url": url,
            "downloaded": datetime.date.today().isoformat(),
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
        }
        manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def verify_files():
    """Stop if any raw file differs from the one the results were produced with."""
    manifest = json.loads((RAW_DIR / "MANIFEST.json").read_text(encoding="utf-8"))
    # Recompute each file's hash and compare it with the one recorded at download.
    for file_name in list_of_files():
        if sha256(RAW_DIR / file_name) != manifest[file_name]["sha256"]:
            raise RuntimeError(f"{file_name} has changed since the snapshot was taken.")
    print(f"All {len(manifest)} raw data files match the frozen snapshot.")


# ======================================================================================
# 3. LOADING THE DATA
# ======================================================================================
# Load the raw files and turn them into clean tables.
#
# Convention used in the whole project: returns are in PERCENT PER MONTH, one row
# per month and one column per factor.

def load_factor_returns(region="usa", weighting="vw_cap", min_stocks=MIN_STOCKS_PER_LEG):
    """Return a table of monthly factor returns in percent (months x factors).

    A month is left empty (NaN) when a factor did not exist yet or had fewer than
    `min_stocks` stocks on one side (5 in the paper). Nothing is filled in: an
    invented return would be a made-up observation. Factors with under 60 months
    are dropped (paper p. 23).
    """
    # The file is "long": one row per (month, factor) pair, with the return in
    # column "ret" as a decimal (0.01 = 1%). pandas reads the zip file directly.
    data = pd.read_csv(RAW_DIR / f"{region}_factors_{weighting}.zip")
    data["date"] = pd.to_datetime(data["date"])

    # Country files report the number of stocks per leg. Regional files are
    # averages of countries, where the authors already applied these screens.
    if "n_stocks_min" in data.columns:
        data = data[data["n_stocks_min"] >= min_stocks]

    # pivot turns the long file into a "wide" table: one row per month, one column
    # per factor. Months a factor did not exist become NaN. "* 100" gives percent.
    returns = data.pivot(index="date", columns="name", values="ret") * 100
    # notna().sum() counts the months with data in each column.
    enough_history = returns.notna().sum() >= MIN_MONTHS
    return returns.loc[:, enough_history].sort_index()


def load_market(region="usa"):
    """Return the market's monthly return above the risk-free rate, in percent.

    The `ret` column of the market file is ALREADY an excess return (in US dollars), so
    we do not subtract the risk-free rate again. Source: the JKP download page
    (jkpfactors.com/data) says "Returns are excess returns in USD".
    """
    # One row per month: put the dates in the index and keep the return, in percent.
    data = pd.read_csv(RAW_DIR / f"{region}_market_vw.zip")
    data["date"] = pd.to_datetime(data["date"])
    market = data.set_index("date")["ret"].sort_index().rename("market") * 100
    if region == "world":
        # The world market file starts in 1985. Before that the world factors are
        # essentially US factors, so the US market is the matching benchmark.
        # combine_first keeps the world value where it exists and fills the
        # earlier, missing months with the US value.
        market = market.combine_first(load_market("usa"))
    return market


def load_stock_counts(region):
    """Return the number of stocks in the smaller leg, per month and factor."""
    data = pd.read_csv(RAW_DIR / f"{region}_factors_vw_cap.zip")
    data["date"] = pd.to_datetime(data["date"])
    return data.pivot(index="date", columns="name", values="n_stocks_min").sort_index()


def load_factor_info():
    """Return one row per factor: theme, sign, original sample and publication year.

    Columns
    -------
    theme             : one of the authors' 13 themes
    direction         : +1 or -1, the side the original paper said to buy
    significant       : True if the original paper found a significant effect
    sample_start/end  : years studied in the original paper
    known_from        : first year-end at which an investor could know the factor
    """
    # The authors' Excel file has one row per factor; "abr_jkp" is the short factor
    # name used in the return files. Rows without it are not in the JKP data.
    details = pd.read_excel(RAW_DIR / "factor_details.xlsx")
    details = details[details["abr_jkp"].notna()].set_index("abr_jkp")
    # The theme ("cluster") of each factor, from the authors' repository.
    themes = pd.read_csv(RAW_DIR / "cluster_labels.csv").set_index("characteristic")

    # Build the table column by column; pandas lines rows up by factor name.
    info = pd.DataFrame(index=details.index)
    info.index.name = "factor"
    info["description"] = details["name_new"]
    info["theme"] = themes["cluster"]
    info["direction"] = details["direction"].astype(int)
    info["significant"] = details["significance"] == 1

    # Periods are text such as "1963 - 1990": take the first and last 4-digit year.
    period = details["in-sample period"].astype(str)
    # r"(\d{4})" finds the first group of four digits; r"(\d{4})\s*$" the one at the end.
    info["sample_start"] = period.str.extract(r"(\d{4})")[0].astype(int)
    info["sample_end"] = period.str.extract(r"(\d{4})\s*$")[0].astype(int)

    # The publication year is inside the citation: "Sloan (1996)".
    published = details["cite"].str.extract(r"((?:19|20)\d{2})")[0].astype(float)
    # A few factors have no citation. For them we add the typical delay between
    # the end of the sample and publication.
    typical_delay = (published - info["sample_end"]).median()
    published = published.fillna(info["sample_end"] + typical_delay)
    # A factor cannot be known before its own sample has ended.
    # combine(..., max) takes, factor by factor, the later of the two years.
    info["known_from"] = published.combine(info["sample_end"], max).astype(int)
    return info.sort_index()


# ======================================================================================
# 4. CLASSICAL (FREQUENTIST) TESTS
# ======================================================================================
# Classical (frequentist) replication tests: one separate t-test per factor.
#
# Question asked for each factor: "if its true average return (or alpha) were zero,
# how surprising would our data be?"

def run_test(factor_returns, market=None, newey_west_lags=None):
    """Regress one factor on a constant (and the market) and return the constant.

    Without a market the constant is the average return. With a market it is the
    CAPM alpha (paper eq. 1): the return NOT explained by market exposure.

    newey_west_lags: if given, use standard errors that stay valid when returns
    are correlated from month to month. The paper does not do this, so it is only
    a robustness check here.
    """
    # Use only the months in which the factor exists.
    observed = factor_returns.dropna()
    # A column of ones: its coefficient in the regression is the intercept (alpha).
    constant = pd.Series(1.0, index=observed.index, name="constant")
    if market is None:
        explanatory = constant.to_frame()
    else:
        explanatory = pd.concat([constant, market.loc[observed.index]], axis=1)

    # Ordinary least squares: return_t = alpha + beta x market_t + noise_t.
    model = sm.OLS(observed, explanatory)
    if newey_west_lags is None:
        result = model.fit()
    else:
        result = model.fit(cov_type="HAC", cov_kwds={"maxlags": newey_west_lags})
    # t-statistic = estimate / standard error; the p-value is how often a t this
    # large would appear by luck if the true alpha were zero.
    return {
        "estimate": result.params["constant"],
        "tstat": result.tvalues["constant"],
        "pvalue": result.pvalues["constant"],
        "months": len(observed),
    }


def run_tests_for_all_factors(returns, market=None, newey_west_lags=None):
    """Run run_test on every column and return one row per factor."""
    rows = {}
    for factor in returns.columns:
        rows[factor] = run_test(returns[factor], market, newey_west_lags)
    # DataFrame(rows) has one COLUMN per factor; .T turns that into one row per factor.
    return pd.DataFrame(rows).T


def significant_after_adjustment(tests, method):
    """Return True/False per factor: positive AND significant under `method`.

    method is one of
      "none"       : ordinary 5% two-sided test
      "bonferroni" : makes even ONE false discovery unlikely (very strict)
      "bh"         : Benjamini-Hochberg, limits the SHARE of false discoveries
      "by"         : Benjamini-Yekutieli, same but valid for correlated tests
                     (this is the one the paper uses)
      "t3"         : the simple Harvey-Liu-Zhu rule, t-statistic above 3
    """
    # Only a POSITIVE significant alpha counts as a replication: a factor that
    # significantly loses money does not confirm the original paper.
    positive = tests["estimate"] > 0
    if method == "none":
        return positive & (tests["pvalue"] < 0.05)
    if method == "t3":
        return tests["tstat"] > 3
    # statsmodels' names for the corrections. multipletests makes every p-value
    # stricter, taking into account how many tests were run; [1] picks the
    # adjusted p-values out of the tuple it returns.
    names = {"bonferroni": "bonferroni", "bh": "fdr_bh", "by": "fdr_by"}
    adjusted_pvalues = multipletests(tests["pvalue"], method=names[method])[1]
    return positive & (adjusted_pvalues < 0.05)


def replication_rate(is_significant, info):
    """Percent of originally significant factors that are still significant.

    Factors the original paper itself found insignificant are left out: there is
    no claim to replicate (paper p. 3 and p. 25, 119 factors remain).
    """
    # reindex lines the "significant in the original paper" flags up with the
    # factors tested. The mean of True/False values is the share that is True.
    claimed = info["significant"].reindex(is_significant.index)
    return 100 * is_significant[claimed].mean()


def mean_with_tstat(values):
    """Average of a return series and its t-statistic (used for portfolios)."""
    values = values.dropna()
    # The uncertainty of an average shrinks with the square root of the sample size.
    standard_error = values.std() / np.sqrt(len(values))
    return values.mean(), values.mean() / standard_error


# ======================================================================================
# 5. THE HIERARCHICAL BAYESIAN MODEL
# ======================================================================================
# The paper's hierarchical empirical Bayes model, written out step by step.
#
# The idea in one paragraph
# -------------------------
# Each factor's measured alpha is its true alpha plus luck. The model first assumes
# (the "prior") that true alphas are zero on average, that factors of the same theme
# share part of their alpha, and that each factor also has something of its own. It
# then combines this assumption with the data. Noisy measurements are pulled
# ("shrunk") towards zero and towards their theme; precise ones hardly move.
#
# Notation (code name -> paper symbol)
# ------------------------------------
# alpha_ols     -> alpha-hat   measured alphas
# noise_cov     -> Sigma / T   how uncertain the measured alphas are
# prior_cov     -> Omega       how much true alphas are believed to vary
# tau_theme     -> tau_c       spread of the part shared within a theme
# tau_signal    -> tau_s       spread of the part shared across regions
# tau_own       -> tau_w       spread of the factor's own part

# ---- Step 1: measured alphas ---------------------------------------------------
def hedge_and_scale(returns, market):
    """Remove market exposure from each factor and scale it to 10% yearly volatility.

    Returns the hedged and scaled returns, the betas and the scaling numbers.
    After this step the average of a column is that factor's CAPM alpha. Scaling
    makes factors comparable: 0.5% a month means the same for a calm factor as for
    a wild one (paper p. 23 and Appendix B).
    """
    # Empty tables to fill, with the same months and factors as the input.
    hedged = pd.DataFrame(index=returns.index, columns=returns.columns, dtype=float)
    betas = pd.Series(index=returns.columns, dtype=float)
    for factor in returns.columns:
        # Each factor uses only its own months (factors start in different years).
        observed = returns[factor].dropna()
        market_then = market.loc[observed.index]
        # beta = cov(factor, market) / var(market): the slope of a regression of
        # the factor on the market.
        betas[factor] = observed.cov(market_then) / market_then.var()
        # Subtract the part of the return that the market explains. What is left
        # has no market exposure, and its average is the CAPM alpha.
        hedged[factor] = observed - betas[factor] * market_then
    # One number per factor: multiply by it and the factor's volatility becomes
    # exactly 10% a year. A calm factor is scaled up, a wild one down.
    scales = TARGET_VOL / hedged.std()
    return hedged * scales, betas, scales


# ---- Step 2: how noisy are the measured alphas? --------------------------------
def bootstrap_noise_covariance(scaled, n_bootstrap, seed=SEED):
    """Estimate the covariance matrix of the measured alphas with the bootstrap.

    We re-draw the months at random (with replacement) many times, recompute all
    alphas each time, and look at how much they move together. Whole months are
    drawn, so factors keep their true co-movement, and factors with short histories
    automatically come out as noisier (paper Appendix B).
    """
    random = np.random.default_rng(seed)
    n_months = len(scaled)
    # draws[b, t] = how many times month t appears in bootstrap sample b.
    draws = random.multinomial(n_months, np.full(n_months, 1 / n_months), size=n_bootstrap)
    draws = draws.astype(float)

    # has_data[t, i] = 1 if factor i exists in month t, else 0.
    has_data = scaled.notna().to_numpy(dtype=float)
    values = scaled.fillna(0.0).to_numpy()      # zeros are ignored through has_data
    # Matrix products do all samples at once: sums[b, i] adds up factor i's returns
    # over the months drawn in sample b (each counted as often as it was drawn), and
    # counts[b, i] counts how many of those months factor i existed in.
    sums = draws @ values
    counts = draws @ has_data
    # One row per bootstrap sample, one column per factor: that sample's alphas.
    bootstrap_alphas = sums / counts
    # How the alphas vary and move together across samples = their noise covariance.
    return np.cov(bootstrap_alphas, rowvar=False)


def block_average_correlation(correlation, blocks):
    """Replace each correlation by the average for its pair of blocks (themes).

    With 153 factors there are over 11,000 correlations, far too many to estimate
    well one by one. Averaging within theme pairs is the paper's remedy ("block
    equicorrelation", Appendix B).
    """
    blocks = np.asarray(blocks)
    averaged = np.eye(len(blocks))
    # Visit every pair of themes (a, b), including a theme with itself.
    for block_a in np.unique(blocks):
        for block_b in np.unique(blocks):
            # Positions of the factors in theme a (rows) and theme b (columns).
            rows = np.where(blocks == block_a)[0]
            columns = np.where(blocks == block_b)[0]
            # np.ix_ cuts out the rectangle of correlations between the two themes.
            part = correlation[np.ix_(rows, columns)]
            if block_a == block_b:
                # Leave out the diagonal: a factor's correlation with itself is 1.
                n = len(rows)
                average = (part.sum() - n) / (n * (n - 1)) if n > 1 else 0.0
            else:
                average = part.mean()
            # Every pair of factors from these two themes gets the same correlation.
            averaged[np.ix_(rows, columns)] = average
    np.fill_diagonal(averaged, 1.0)
    return averaged


# ---- Step 3: the prior -----------------------------------------------------------
def same_group_matrix(labels):
    """Matrix with 1 where two factors share a label, else 0 (paper: M M' or Z Z')."""
    labels = np.asarray(labels)
    # labels[:, None] is a column and labels[None, :] a row; comparing them gives
    # a square table that is True where row label equals column label.
    return (labels[:, None] == labels[None, :]).astype(float)


def prior_covariance(tau_theme, tau_own, same_theme, tau_signal=0.0, same_signal=None):
    """Covariance of TRUE alphas implied by the taus (paper eq. 23)."""
    # Two factors in the same theme share the theme part, so their true alphas
    # co-vary by tau_theme^2. Each factor's own part adds tau_own^2, but only on the
    # diagonal (np.eye), because it is not shared with anyone.
    covariance = tau_theme ** 2 * same_theme + tau_own ** 2 * np.eye(len(same_theme))
    if same_signal is not None:
        covariance = covariance + tau_signal ** 2 * same_signal
    return covariance


# ---- Step 4: learn the taus from the data ----------------------------------------
def negative_log_likelihood(log_taus, alpha_ols, noise_cov, same_theme, same_signal=None):
    """How badly a choice of taus explains the measured alphas (lower is better).

    If the model is right, alpha-hat ~ Normal(0, Omega + Sigma/T) (paper p. 18).
    """
    taus = np.exp(log_taus)         # working with logs guarantees positive taus
    tau_signal = taus[2] if same_signal is not None else 0.0
    # Measured alpha = true alpha + noise, and the two are independent, so the
    # total spread of the measured alphas is prior covariance + noise covariance.
    total = noise_cov + prior_covariance(
        taus[0], taus[1], same_theme, tau_signal, same_signal
    )
    # The formula for the log-density of a multivariate normal distribution:
    # a penalty for a large total spread (the log-determinant) ...
    sign, log_determinant = np.linalg.slogdet(total)
    # ... plus how far the measured alphas are from zero, in units of that spread.
    # solve(total, x) computes total^-1 x without inverting the matrix.
    squared_distance = alpha_ols @ np.linalg.solve(total, alpha_ols)
    n = len(alpha_ols)
    return 0.5 * (log_determinant + squared_distance + n * np.log(2 * np.pi))


def estimate_taus(alpha_ols, noise_cov, same_theme, same_signal=None):
    """Find the taus that make the measured alphas most likely ("empirical Bayes").

    The search starts from several points; if they all end in the same place we can
    trust that it is the best one. Returns the best taus and a table of all starts.
    """
    n_taus = 2 if same_signal is None else 3
    attempts = []
    for start in [0.05, 0.2, 0.5]:
        # minimize moves the taus step by step downhill on the negative
        # log-likelihood until it cannot improve any more (L-BFGS-B algorithm).
        result = minimize(
            negative_log_likelihood,
            x0=np.log(np.full(n_taus, start)),
            args=(alpha_ols, noise_cov, same_theme, same_signal),
            method="L-BFGS-B",
            # Between 0.0001% and 10% a month: wide enough never to matter.
            bounds=[(np.log(1e-4), np.log(10.0))] * n_taus,
        )
        # result.x holds the log-taus found; np.exp turns them back into taus.
        attempts.append([start, result.success, result.fun, *np.exp(result.x)])
    names = ["tau_theme", "tau_own", "tau_signal"][:n_taus]
    attempts = pd.DataFrame(attempts, columns=["start", "converged", "neg_loglik", *names])
    # Keep the start that reached the lowest value (the best fit).
    best = attempts.loc[attempts["neg_loglik"].idxmin(), names].astype(float)
    return best, attempts


# ---- Step 5: combine prior and data ----------------------------------------------
def posterior(alpha_ols, noise_cov, prior_cov):
    """Posterior mean and covariance of the true alphas (paper Proposition 4).

    "weight" says how much of the evidence to believe: close to 1 when the data are
    precise compared with the prior, close to 0 when they are noisy. This is the
    paper's eq. 24-25 rearranged so that no near-singular matrix is inverted.
    """
    # weight = prior_cov x (prior_cov + noise_cov)^-1, computed with solve. In one
    # dimension this is tau^2 / (tau^2 + se^2): near 1 when the noise is small.
    weight = np.linalg.solve(prior_cov + noise_cov, prior_cov).T
    # Belief = weight x measurement. The weight matrix also lets each factor
    # borrow from its theme siblings (the off-diagonal entries).
    mean = weight @ alpha_ols
    # What is still uncertain after seeing the data: the prior spread minus the
    # part the data explained.
    covariance = prior_cov - weight @ prior_cov
    # Averaging with the transpose removes tiny rounding asymmetries.
    return mean, (covariance + covariance.T) / 2


# ---- All steps together ----------------------------------------------------------
def fit_model(panels, info, n_bootstrap=N_BOOTSTRAP, taus=None, seed=SEED):
    """Fit the model to one region or several regions together.

    panels : dictionary {region name: (factor returns, market return)}
    info   : factor information, used for the theme labels
    taus   : give these to skip estimation and impose a prior instead

    With one region the model has two layers (theme, own). With several regions a
    third layer is added for what the same signal has in common across regions.

    Returns a dictionary; its "factors" entry is a table with one row per factor.
    """
    scaled_parts, beta_parts, scale_parts = [], [], []
    for region, (returns, market) in panels.items():
        enough_history = returns.notna().sum() >= MIN_MONTHS
        scaled, betas, scales = hedge_and_scale(returns.loc[:, enough_history], market)
        # Label columns "region|factor" so the same factor can appear in each region.
        labels = [f"{region}|{factor}" for factor in scaled.columns]
        scaled.columns = betas.index = scales.index = labels
        scaled_parts.append(scaled)
        beta_parts.append(betas)
        scale_parts.append(scales)
    # Put all regions side by side in one wide table (months x region|factor).
    scaled = pd.concat(scaled_parts, axis=1).sort_index()

    # Split the "region|factor" labels back into their two parts, and find each
    # factor's theme. A "block" is a theme within one region.
    regions = [label.split("|")[0] for label in scaled.columns]
    signals = [label.split("|")[1] for label in scaled.columns]
    themes = info["theme"].reindex(signals).to_numpy()
    blocks = [f"{region}|{theme}" for region, theme in zip(regions, themes)]

    # Steps 1 and 2: measured alphas and their noise.
    # The average of each hedged, scaled column is that factor's measured alpha.
    alpha_ols = scaled.mean().to_numpy()
    raw_cov = bootstrap_noise_covariance(scaled, n_bootstrap, seed)
    # Standard errors are the square roots of the variances on the diagonal.
    standard_errors = np.sqrt(np.diag(raw_cov))
    # covariance = correlation x se_i x se_j, so dividing by np.outer(se, se)
    # gives the correlations. These are averaged within themes, then turned back
    # into a covariance with each factor's own standard error.
    raw_correlation = raw_cov / np.outer(standard_errors, standard_errors)
    correlation = block_average_correlation(raw_correlation, blocks)
    noise_cov = correlation * np.outer(standard_errors, standard_errors)

    # Steps 3 and 4: the prior, with its taus learned from the data.
    same_theme = same_group_matrix(themes)
    same_signal = same_group_matrix(signals) if len(panels) > 1 else None
    attempts = None
    # Learn the taus from the data, unless the caller imposes them (robustness).
    if taus is None:
        taus, attempts = estimate_taus(alpha_ols, noise_cov, same_theme, same_signal)
    prior_cov = prior_covariance(
        taus["tau_theme"], taus["tau_own"], same_theme,
        taus.get("tau_signal", 0.0), same_signal,
    )

    # Step 5: the posterior.
    posterior_mean, posterior_cov = posterior(alpha_ols, noise_cov, prior_cov)
    posterior_sd = np.sqrt(np.diag(posterior_cov))
    # Collect the betas and scales of all regions, in the same order as the columns.
    betas = pd.concat(beta_parts).reindex(scaled.columns)
    scales = pd.concat(scale_parts).reindex(scaled.columns)

    factors = pd.DataFrame({
        "region": regions,
        "factor": signals,
        "theme": themes,
        "originally_significant": info["significant"].reindex(signals).to_numpy(),
        "months": scaled.notna().sum().to_numpy(),
        "alpha_ols": alpha_ols,
        "se_ols": standard_errors,
        "alpha_post": posterior_mean,
        "sd_post": posterior_sd,
        # Probability that the true alpha is NOT positive (paper eq. 27).
        "prob_not_positive": norm.cdf(-posterior_mean / posterior_sd),
        # A "discovery": posterior mean more than 1.96 posterior sd above 0 (eq. 26).
        "discovered": posterior_mean / posterior_sd > CRITICAL_Z,
        # Market beta and scaling number, so later returns can be put in the same units.
        "beta": betas.to_numpy(),
        "scale": scales.to_numpy(),
    }, index=scaled.columns)

    return {
        "factors": factors, "taus": taus, "attempts": attempts, "scaled": scaled,
        "betas": betas, "scales": scales,
        "correlation": correlation, "noise_cov": noise_cov, "posterior_cov": posterior_cov,
    }


def bayesian_replication_rate(factors):
    """Percent of originally significant factors that the model "discovers"."""
    claimed = factors["originally_significant"].astype(bool)
    # Share of those factors whose "discovered" flag is True, in percent.
    return 100 * factors.loc[claimed, "discovered"].mean()


def bayesian_false_discovery_rate(factors):
    """Expected percent of discoveries that are false (paper Proposition 5)."""
    claimed = factors["originally_significant"].astype(bool)
    discoveries = factors[claimed & factors["discovered"]]
    # Each discovery is wrong with probability prob_not_positive; the average of
    # those probabilities is the expected share of wrong discoveries.
    return 100 * discoveries["prob_not_positive"].mean()


# ======================================================================================
# 6. OUT-OF-SAMPLE TESTS
# ======================================================================================
# Out-of-sample tests: do factors keep working on data nobody had seen?

def gls_regression(y, x, error_cov):
    """Regress y on a constant and x when the errors are correlated (GLS).

    Factor alphas are not independent: two value factors have similar luck.
    Ordinary regression would treat them as separate evidence and overstate its
    confidence. GLS uses their covariance to count the evidence properly.
    """
    # Columns of the regression: a column of ones (intercept) and x (slope).
    design = np.column_stack([np.ones(len(x)), x])
    # The GLS formula: coefficients = (X' W X)^-1 X' W y, where W is the inverse of
    # the error covariance. W gives less weight to noisy observations and does not
    # count correlated observations twice.
    inverse = np.linalg.inv(error_cov)
    bread = np.linalg.inv(design.T @ inverse @ design)
    coefficients = bread @ design.T @ inverse @ y
    # Scale the assumed covariance by how big the errors actually are ("feasible"
    # GLS), then read the standard errors off the diagonal.
    residuals = y - design @ coefficients
    error_scale = residuals @ inverse @ residuals / (len(y) - 2)
    standard_errors = np.sqrt(np.diag(error_scale * bread))
    return {
        "intercept": coefficients[0],
        "slope": coefficients[1],
        "slope_se": standard_errors[1],
        "slope_tstat": coefficients[1] / standard_errors[1],
    }


def in_and_out_of_sample_alphas(returns, market, info):
    """Alpha inside the original paper's sample and after it (paper Fig. 8, Panel B).

    Only originally significant factors with 60+ months in both periods are used.
    """
    # years is a column (one year per month) and start/end are rows (one per
    # factor), so comparing them gives a months x factors table of True/False.
    years = returns.index.year.to_numpy()[:, None]
    start = info["sample_start"].reindex(returns.columns).to_numpy()
    end = info["sample_end"].reindex(returns.columns).to_numpy()

    # where() keeps a return where the condition is True and blanks it elsewhere.
    inside = returns.where((years >= start) & (years <= end))
    after = returns.where(years > end)
    usable = (
        info["significant"].reindex(returns.columns)
        & (inside.notna().sum() >= MIN_MONTHS)
        & (after.notna().sum() >= MIN_MONTHS)
    )
    factors = returns.columns[usable]
    alphas = pd.DataFrame({
        "in_sample": hedge_and_scale(inside[factors], market)[0].mean(),
        "out_of_sample": hedge_and_scale(after[factors], market)[0].mean(),
    })
    return alphas.join(info[["theme", "sample_end"]])


def yearly_fits(returns, market, info, years):
    """Re-fit the model at the end of each year using only data up to that date."""
    fits = {}
    for year in years:
        # .loc[: date] keeps every month up to and including that date.
        history = returns.loc[: f"{year}-12-31"]
        enough_history = history.notna().sum() >= MIN_MONTHS
        panel = {"usa": (history.loc[:, enough_history], market.loc[: f"{year}-12-31"])}
        fits[year] = fit_model(panel, info, n_bootstrap=N_BOOTSTRAP_YEARLY)["factors"]
    return fits


def beliefs_at_sample_end(alphas, fits):
    """Add what each method believed when the factor's original sample ended."""
    alphas = alphas.copy()
    for factor, row in alphas.iterrows():
        # Look up the fit made in the December the factor's original sample ended.
        belief = fits[row["sample_end"]].loc[f"usa|{factor}"]
        alphas.loc[factor, "ols_then"] = belief["alpha_ols"]
        alphas.loc[factor, "posterior_then"] = belief["alpha_post"]
    return alphas


def marginal_factor_returns(returns, market, info, fits):
    """Monthly return of factors the Bayesian model accepts but the BY test rejects.

    If these factors make money afterwards, the strict classical test was throwing
    away useful factors (paper Fig. 2 and Section III.C.1).

    Timing rule: a factor may enter once its ORIGINAL SAMPLE HAS ENDED (sample_end),
    not once it is published (known_from). This is the paper's rule: the caption of
    Fig. 2 (p. 8) says "Factors are eligible for inclusion after the sample period in
    the original paper, so all returns are out-of-sample". The question here is
    statistical (do factors the strict test rejects keep earning on data their
    discoverers never used?), so any month after the original sample counts.
    The investment test in section 7 asks a different question (what could an
    investor really have done?), so it waits for publication instead.

    Units: like every alpha in the paper, the marginal factors are hedged and scaled
    to 10% yearly volatility (paper p. 23: "We scale all factors such that their
    monthly idiosyncratic volatility is 10%/sqrt(12)"). Each year's returns are
    hedged and scaled with the betas and scales estimated up to the previous
    December, so the portfolio is one an investor could have held, and its average
    return is directly comparable with the paper's 0.35% a month (p. 36).
    """
    monthly = []
    for year, factors in fits.items():
        # Only factors whose original sample had already ended (the paper's rule, see above).
        ended = info["sample_end"].reindex(factors["factor"]).to_numpy() <= year
        candidates = factors[ended & factors["originally_significant"].astype(bool)]
        if candidates.empty:
            continue
        # Build the classical test table from the same alphas and standard errors.
        tests = pd.DataFrame({
            "estimate": candidates["alpha_ols"],
            "tstat": candidates["alpha_ols"] / candidates["se_ols"],
        })
        tests["pvalue"] = two_sided_pvalue(tests["tstat"])
        # "Marginal": accepted by the Bayesian model AND (&) rejected (~ means NOT)
        # by the BY test.
        marginal = candidates["discovered"] & ~significant_after_adjustment(tests, "by")
        chosen = candidates[marginal]
        if chosen.empty:
            continue
        next_year = returns.loc[returns.index.year == year + 1, chosen["factor"]]
        # Hedge and scale next year's returns with THIS year's betas and scales.
        market_part = np.outer(market.loc[next_year.index], chosen["beta"])
        hedged = (next_year - market_part) * chosen["scale"].to_numpy()
        # Equal-weighted portfolio: the average across factors, month by month.
        monthly.append(hedged.mean(axis=1))
    # Stack the yearly pieces into one monthly series.
    return pd.concat(monthly)


def two_sided_pvalue(tstat):
    """Two-sided p-value of a t-statistic, using the normal distribution."""
    # norm.sf(t) is the chance of a value above t; doubling covers both tails.
    return 2 * norm.sf(np.abs(tstat))


def later_alphas(returns, market, start):
    """Alpha of every factor from `start` on, scaled to 10% yearly volatility.

    Betas and scales are RE-ESTIMATED on the later period itself. So if a factor
    becomes calmer or wilder, its alpha is re-expressed in the new risk units.
    Used for the Spanish forecast test (section 8). For the US 2021-2025 test we
    use realised_alphas_with_past_fit instead, which keeps the old units.
    """
    return hedge_and_scale(returns.loc[start:], market.loc[start:])[0].mean()


def hedged_with_past_fit(fit, returns, market, start):
    """Monthly returns from `start` on, hedged and scaled with an EARLIER fit.

    The betas and scales come from the fit (estimated before `start`), so these are
    returns an investor could really have earned, in the same units as the fit's
    forecasts. A change in volatility therefore shows up as a change in return,
    not as a change of units. Columns are factor names (without the region label).
    """
    factors = fit["factors"]
    later = returns.loc[start:, factors["factor"]]
    # np.outer(market, betas)[t, i] = market return in month t x beta of factor i:
    # the market part of every factor in every month, in one table.
    market_part = np.outer(market.loc[later.index], fit["betas"][factors.index])
    # Remove it, then apply the old scaling numbers (one per factor).
    hedged = (later - market_part) * fit["scales"][factors.index].to_numpy()
    return hedged


def realised_alphas_with_past_fit(fit, returns, market, start):
    """Average of hedged_with_past_fit per factor: realised alphas in the fit's units."""
    return hedged_with_past_fit(fit, returns, market, start).mean()


def forecast_errors(forecasts, realised):
    """Average absolute forecast error and typical bias of each alpha forecast."""
    rows = {}
    for name, forecast in forecasts.items():
        # pandas lines the two series up by factor name before subtracting.
        error = forecast - realised
        rows[name] = {
            "average_forecast": forecast.mean(),
            "average_realised": realised.mean(),
            "mean_absolute_error": error.abs().mean(),
            # Spearman correlation compares rankings: did the forecast at least put
            # the factors in the right order?
            "rank_correlation": forecast.corr(realised, method="spearman"),
        }
    return pd.DataFrame(rows).T


def group_performance(fit, returns, market, start):
    """Later performance of factors the model discovered versus those it did not.

    Betas and scales come from the earlier fit, so this is a return an investor
    could really have earned.
    """
    factors = fit["factors"]
    claimed = factors["originally_significant"].astype(bool)
    # Same definition as realised_alphas_with_past_fit (tables 8 and 10).
    hedged = hedged_with_past_fit(fit, returns, market, start)
    rows = {}
    groups = {
        "Discovered by the model": claimed & factors["discovered"],
        "Not discovered": claimed & ~factors["discovered"],
    }
    for name, members in groups.items():
        labels = factors.index[members]
        names = factors.loc[labels, "factor"]
        # Average across the group's factors each month, then over the months.
        average, tstat = mean_with_tstat(hedged[names].mean(axis=1))
        rows[name] = {
            "factors": len(labels),
            "alpha_before": factors.loc[labels, "alpha_ols"].mean(),
            "posterior_forecast": factors.loc[labels, "alpha_post"].mean(),
            "alpha_after": average,
            "tstat_after": tstat,
        }
    return pd.DataFrame(rows).T


# ---- Themes built from past data only (robustness check for section 7) -----------
def cluster_themes(hedged, n_clusters=N_THEMES, euclidean=True):
    """Group factors into themes with hierarchical clustering, as the paper does.

    Paper p. 24: agglomerative clustering with Ward's linkage, on the correlations
    of the factors' market-hedged (CAPM-residual) returns, cut into 13 clusters.

    Ward's method is only well defined for Euclidean distances (SciPy's linkage
    documentation; Murtagh and Legendre 2014, the paper's reference). So the
    distance between two factors is sqrt(2 x (1 - correlation)): the Euclidean
    distance between their standardised return series. It ranks pairs exactly as
    1 - correlation does. On the full sample it reproduces the authors' themes best
    (notebook section 7, table 26).

    euclidean=False uses 1 - correlation directly, as the paper's text words it;
    it is kept only for that comparison.

    Returns one label per factor ("cluster 1", "cluster 2", ...). The numbers mean
    nothing on their own: the model only uses whether two factors share a label.
    """
    correlation = hedged.corr()                 # pairwise, uses the months both exist
    if euclidean:
        distance = np.sqrt(2 * (1 - correlation).clip(lower=0)).to_numpy()
    else:
        distance = (1 - correlation).to_numpy()
    np.fill_diagonal(distance, 0.0)
    distance = (distance + distance.T) / 2      # remove rounding asymmetry
    # squareform turns the square distance table into the compact list SciPy wants.
    # linkage starts with every factor alone and repeatedly merges the two groups
    # whose merger increases the within-group spread least (Ward's rule), until one
    # group is left. The result is a tree of merges.
    tree = linkage(squareform(distance, checks=False), method="ward")
    # Cut the tree at the height that leaves 13 groups.
    labels = fcluster(tree, t=n_clusters, criterion="maxclust")
    return pd.Series([f"cluster {label}" for label in labels], index=hedged.columns)


def theme_agreement(labels, info):
    """How closely clusters match the authors' themes (adjusted Rand index).

    1 means the same grouping, 0 means no more alike than random grouping.
    """
    # The index counts pairs of factors that both groupings put together (or both
    # keep apart), corrected for what random groupings would achieve by chance.
    return adjusted_rand_score(info["theme"].reindex(labels.index), labels)


# ======================================================================================
# 7. INVESTMENT TEST
# ======================================================================================
# Investment test: which way of judging factors leads to better portfolios?
#
# Rules that keep the test honest
# -------------------------------
# * Decisions are made each December using only data up to that December.
# * A factor can be used only after its original paper has been PUBLISHED.
# * The weights are then held for the following calendar year.
# * Everything (betas, scales, taus, ridge penalty) is re-estimated every year.

STRATEGIES = [
    # Choosing factors, then weighting them equally.
    "Equal weight", "Classical t-test", "BY selection", "Bayesian selection",
    # Weighting factors by their expected return and risk.
    "Optimal, no shrinkage",
    "Mean-variance, sample cov",
    "Mean-variance, theme cov",
    "Mean-variance, sample cov, posterior alphas",
    "Bayesian optimal", "Ridge (ML)",
]
# "BY selection" and the three "Mean-variance" portfolios are diagnostics, added
# after seeing the first results (following an external review). Each changes one
# ingredient, to find out WHY "Optimal, no shrinkage" did worse than "Bayesian
# optimal" (notebook section 6, "Where does the weighting gain come from?").


# ---- The ways of choosing weights ----------------------------------------------
def equal_weight(selected):
    """Same weight for every selected factor, zero for the others."""
    # True/False becomes 1/0; dividing by the number selected makes the weights
    # sum to 1. max(..., 1) avoids dividing by zero when nothing is selected.
    selected = np.asarray(selected, dtype=float)
    return selected / max(selected.sum(), 1.0)


def bayesian_optimal_weights(fit):
    """Best return-for-risk portfolio given the model's beliefs.

    weights = (return covariance + uncertainty about alpha)^-1 x posterior alpha.
    The second term makes the investor cautious about factors they know little about.
    """
    # Every factor has volatility TARGET_VOL, so covariance = correlation x vol^2.
    return_cov = fit["correlation"] * TARGET_VOL ** 2
    # Risk from returns moving around, plus risk from not knowing the true alphas.
    total_risk = return_cov + fit["posterior_cov"]
    return np.linalg.solve(total_risk, fit["factors"]["alpha_post"].to_numpy())


def mean_variance_weights(covariance, expected_alphas):
    """Classic mean-variance (Markowitz) weights: covariance^-1 x expected alpha.

    No shrinkage of any kind: the expected alphas and the covariance are taken at
    face value. Only the direction of the weights matters, because every strategy
    is scaled to 10% volatility afterwards (scale_to_target).
    """
    return np.linalg.solve(covariance, np.asarray(expected_alphas, dtype=float))


def by_selected(factors):
    """True for factors that pass the Benjamini-Yekutieli test (the paper's choice).

    The t-statistic is the measured alpha divided by its bootstrap standard error,
    as in marginal_factor_returns in section 6.
    """
    tests = pd.DataFrame({
        "estimate": factors["alpha_ols"],
        "tstat": factors["alpha_ols"] / factors["se_ols"],
    })
    tests["pvalue"] = two_sided_pvalue(tests["tstat"])
    return significant_after_adjustment(tests, "by")


def ridge_weights(history):
    """Machine-learning weights: ridge regression with a tuned penalty.

    Regressing the number 1 on factor returns gives the best return-for-risk
    portfolio (Britten-Jones 1999): the regression looks for a mix of factors that
    pays a steady positive amount every month. Without a penalty it overfits. Ridge
    adds a penalty on large weights, which is mathematically the same as a Bayesian
    prior that weights are normally distributed around zero.

    The penalty is chosen by time-series cross-validation: always train on earlier
    months and validate on later ones, never the other way round. A gap of one month
    is left between each training block and its validation block (gap=1), so the
    last training month never sits right next to the first validation month.
    """
    # Ridge needs a complete table, so keep only months in which every factor exists.
    complete = history.dropna().to_numpy()
    # 11 candidate penalties from 0.01 to 1000, evenly spaced on a log scale.
    penalties = np.logspace(-2, 3, 11)          # relative to the number of months
    scores = []
    for penalty in penalties:
        fold_sharpes = []
        # TimeSeriesSplit cuts the months into 5 folds that move forward in time:
        # train on months 1..k, validate on the next block, and so on.
        for train, validate in TimeSeriesSplit(n_splits=5, gap=1).split(complete):
            weights = fit_ridge(complete[train], penalty)
            # Returns of that portfolio in the validation months it never saw.
            portfolio = complete[validate] @ weights
            fold_sharpes.append(portfolio.mean() / portfolio.std())
        # A penalty's score is its average Sharpe ratio over the 5 validation blocks.
        scores.append(np.mean(fold_sharpes))
    # Pick the best-scoring penalty and refit on all the months.
    best_penalty = penalties[int(np.argmax(scores))]
    return fit_ridge(complete, best_penalty), best_penalty


def fit_ridge(history, penalty):
    """Ridge regression of 1 on factor returns, without an intercept."""
    # scikit-learn calls the penalty "alpha" (not to be confused with factor alpha).
    # Multiplying by the number of months keeps the penalty's strength comparable
    # as the history grows. The target is a column of ones.
    model = Ridge(alpha=penalty * len(history), fit_intercept=False)
    # coef_ holds one weight per factor.
    return model.fit(history, np.ones(len(history))).coef_


def scale_to_target(weights, history):
    """Scale weights so the portfolio would have had 10% volatility in the last 5 years."""
    # Returns the portfolio would have had over the last 60 months. Scaling the
    # weights by target / past volatility makes that volatility exactly 10% a year.
    recent = history.iloc[-MIN_MONTHS:].fillna(0.0).to_numpy() @ weights
    if recent.std() == 0:
        # No factor selected (all weights zero): stay in cash instead of dividing by 0.
        return weights
    return weights * TARGET_VOL / recent.std()


# ---- The yearly investment loop ------------------------------------------------
def run_backtest(returns, market, info, eligible_from="known_from", first_year=None,
                 real_time_themes=False):
    """Simulate the strategies and return their monthly returns and trading.

    eligible_from    : column of `info` saying from which year-end a factor may be used
    first_year       : first decision year (default: when 30 factors are known)
    real_time_themes : if True, replace the authors' themes (built with the full
                       sample) by themes clustered each December from past data only
    """
    # Only factors the original paper found significant, and that have returns.
    usable = info[info["significant"]]
    usable = usable.loc[usable.index.intersection(returns.columns)]
    if first_year is None:
        # Sort the availability years; the 30th is the first year with 30 factors.
        first_year = usable[eligible_from].sort_values().iloc[MIN_KNOWN_FACTORS - 1]

    monthly_returns, exposures, log = [], {}, []
    # One loop per December. The last decision is the year before the data end,
    # because its weights are held during the following year.
    for year in range(int(first_year), returns.index.year.max()):
        # 1. What is known at the end of this year?
        known = usable.index[usable[eligible_from] <= year]
        past = returns.loc[: f"{year}-12-31", known]
        past = past.loc[:, past.notna().sum() >= MIN_MONTHS]
        info_now = info
        if real_time_themes:
            # Cluster the known factors on their past hedged returns, and use those
            # labels instead of the authors' themes in this year's model.
            hedged_past = hedge_and_scale(past, market.loc[: f"{year}-12-31"])[0]
            labels = cluster_themes(hedged_past)
            info_now = info.copy()
            info_now.loc[labels.index, "theme"] = labels
        fit = fit_model(
            {"usa": (past, market.loc[: f"{year}-12-31"])}, info_now,
            n_bootstrap=N_BOOTSTRAP_YEARLY,
        )
        factors, history = fit["factors"], fit["scaled"]

        # 2. Let each method choose its weights.
        ridge, penalty = ridge_weights(history)
        tstats = factors["alpha_ols"] / factors["se_ols"]
        passes_by = by_selected(factors)
        # Two covariance matrices of the (scaled, hedged) factor returns:
        #   sample: estimated from the months in which every factor exists
        #   theme : the block-averaged correlation of the Bayesian model x volatility^2
        sample_cov = np.cov(history.dropna().to_numpy(), rowvar=False)
        theme_cov = fit["correlation"] * TARGET_VOL ** 2
        # Two estimates of expected alpha, both from each factor's FULL history:
        alpha_ols = factors["alpha_ols"].to_numpy()       # measured, no shrinkage
        alpha_post = factors["alpha_post"].to_numpy()     # the Bayesian posterior
        weights = {
            "Equal weight": equal_weight(np.ones(len(factors))),
            "Classical t-test": equal_weight(tstats > CRITICAL_Z),
            "BY selection": equal_weight(passes_by),
            "Bayesian selection": equal_weight(factors["discovered"]),
            # Same regression as ridge but with (almost) no penalty. It uses only the
            # months in which EVERY factor exists, for the covariance AND the alphas.
            "Optimal, no shrinkage": fit_ridge(history.dropna().to_numpy(), 1e-8),
            # The same idea, but with alphas measured over each factor's full history.
            "Mean-variance, sample cov": mean_variance_weights(sample_cov, alpha_ols),
            # As above, with the theme-averaged covariance of the Bayesian model.
            "Mean-variance, theme cov": mean_variance_weights(theme_cov, alpha_ols),
            # As "sample cov", with the shrunk (posterior) alphas instead.
            "Mean-variance, sample cov, posterior alphas":
                mean_variance_weights(sample_cov, alpha_post),
            "Bayesian optimal": bayesian_optimal_weights(fit),
            "Ridge (ML)": ridge,
        }

        # 3. Hold those weights during the next year, hedging market risk with the
        #    betas estimated in the past.
        next_year = returns.loc[returns.index.year == year + 1, past.columns]
        market_part = np.outer(market.loc[next_year.index], fit["betas"])
        # A factor with no return in a month contributes nothing (fillna(0)).
        hedged = (next_year - market_part).fillna(0.0) * fit["scales"].to_numpy()
        year_returns = {}
        for name, raw_weights in weights.items():
            final = scale_to_target(raw_weights, history)
            # (months x factors) @ (factors) = one portfolio return per month.
            year_returns[name] = hedged.to_numpy() @ final
            # Dollars held in each factor per dollar of capital.
            # A weight applies to the SCALED factor, so the dollars held in the raw
            # factor are weight x scale.
            exposures[(name, year + 1)] = pd.Series(
                final * fit["scales"].to_numpy(), index=past.columns
            )
        monthly_returns.append(pd.DataFrame(year_returns, index=next_year.index))
        log.append({
            "decision_year": year, "known_factors": len(factors),
            "classical_selected": int((tstats > CRITICAL_Z).sum()),
            "by_selected": int(passes_by.sum()),
            "bayesian_selected": int(factors["discovered"].sum()),
            # Months used by "Optimal, no shrinkage" (every factor present) against
            # the months behind a typical factor's alpha in the other strategies.
            "complete_months": len(history.dropna()),
            "median_factor_months": int(factors["months"].median()),
            # Only with real-time themes: agreement with the authors' themes.
            **({"theme_agreement": theme_agreement(labels, info)} if real_time_themes else {}),
            "ridge_penalty": penalty, **fit["taus"].to_dict(),
        })

    # Stack the yearly tables into one: months x strategies, before any costs.
    gross = pd.concat(monthly_returns)
    trading = trading_activity(exposures)
    return {"gross": gross, "trading": trading, "log": pd.DataFrame(log), "exposures": exposures}


def trading_activity(exposures):
    """Turnover and size of the positions, per strategy and year.

    turnover : sum of absolute changes in factor positions at the yearly rebalance
    exposure : sum of absolute factor positions (how much leverage is used)
    Trading INSIDE each factor (buying and selling stocks) is not observed.
    """
    rows = []
    for name in STRATEGIES:
        # Before the first year the strategy holds nothing, so its first turnover is
        # the whole position.
        previous = pd.Series(dtype=float)
        for year in sorted(year for strategy, year in exposures if strategy == name):
            current = exposures[(name, year)]
            # fill_value=0 treats a factor that is new (or dropped) as a position of 0.
            change = current.subtract(previous, fill_value=0.0).abs().sum()
            rows.append([name, year, change, current.abs().sum()])
            previous = current
    return pd.DataFrame(rows, columns=["strategy", "year", "turnover", "exposure"])


# ---- Measuring performance -----------------------------------------------------
def net_returns(backtest, cost_bps):
    """Subtract trading costs: turnover x cost, charged each January."""
    net = backtest["gross"].copy()
    # One row per (strategy, year): find that year's first month and charge there.
    for row in backtest["trading"].itertuples():
        january = net.index[net.index.year == row.year][0]
        net.loc[january, row.strategy] -= row.turnover * cost_bps / 100   # bps -> percent
    return net


def net_of_holding_costs(backtest, yearly_cost):
    """Subtract a yearly cost (in percent) for every dollar held in factors.

    A factor must constantly buy and sell stocks to stay up to date. We do not
    observe that trading, so we ask "what if it costs x% a year per dollar held?".
    """
    net = backtest["gross"].copy()
    for row in backtest["trading"].itertuples():
        months = net.index.year == row.year
        # A yearly cost is spread evenly: one twelfth in every month of that year.
        net.loc[months, row.strategy] -= row.exposure * yearly_cost / 12
    return net


def sharpe_ratio(monthly):
    """Yearly Sharpe ratio: average return per unit of risk."""
    # Monthly mean / monthly volatility, times sqrt(12) to express it per year
    # (the mean grows with 12, the volatility with sqrt(12)).
    return monthly.mean() / monthly.std() * np.sqrt(12)


def maximum_drawdown(monthly):
    """Largest fall from a previous peak, in percent."""
    # Value of 1 dollar over time: multiply the monthly growth factors together.
    wealth = (1 + monthly / 100).cumprod()
    # Highest value reached so far; at least the starting dollar.
    peak = wealth.cummax().clip(lower=1.0)
    # The deepest fall below a previous high.
    return 100 * (wealth / peak - 1).min()


def performance_table(returns, trading=None):
    """Standard performance measures, one row per strategy."""
    rows = {}
    for name in returns.columns:
        monthly = returns[name]
        drawdown = maximum_drawdown(monthly)
        rows[name] = {
            "return_%": 12 * monthly.mean(),
            "volatility_%": np.sqrt(12) * monthly.std(),
            "sharpe": sharpe_ratio(monthly),
            "max_drawdown_%": drawdown,
            "calmar": 12 * monthly.mean() / abs(drawdown),
            "hit_rate_%": 100 * (monthly > 0).mean(),
        }
        if trading is not None and name in trading["strategy"].unique():
            mine = trading[trading["strategy"] == name]
            rows[name]["turnover_per_year"] = mine["turnover"].mean()
            rows[name]["exposure"] = mine["exposure"].mean()
            # Cost per unit of turnover that would wipe out the whole profit.
            rows[name]["breakeven_bps"] = 100 * 12 * monthly.mean() / mine["turnover"].mean()
            # Yearly cost per dollar held in factors that would do the same.
            rows[name]["breakeven_holding_cost_%"] = 12 * monthly.mean() / mine["exposure"].mean()
    return pd.DataFrame(rows).T


def sharpe_difference_test(first, second, block=12, n_bootstrap=5_000, seed=SEED):
    """Is the Sharpe ratio of `first` really higher than that of `second`?

    Re-draws whole 12-month blocks (to keep month-to-month patterns), recomputes
    the difference each time and reports a 95% interval. If the interval contains
    0, luck alone could explain the difference.
    """
    random = np.random.default_rng(seed)
    # Keep the two strategies side by side, so each re-drawn month is the same
    # month for both (they share the same market conditions).
    data = np.column_stack([first, second])
    n_months = len(data)
    n_blocks = int(np.ceil(n_months / block))
    differences = np.empty(n_bootstrap)
    for i in range(n_bootstrap):
        # Random block starts; each block is 12 months in a row. "% n_months" wraps
        # around to the beginning, so a block starting near the end stays complete.
        starts = random.integers(0, n_months, n_blocks)
        rows = (starts[:, None] + np.arange(block)).ravel()[:n_months] % n_months
        sample = data[rows]
        sharpes = sample.mean(axis=0) / sample.std(axis=0, ddof=1) * np.sqrt(12)
        differences[i] = sharpes[0] - sharpes[1]
    observed = sharpe_ratio(first) - sharpe_ratio(second)
    # The middle 95% of the re-drawn differences is the 95% interval.
    low, high = np.percentile(differences, [2.5, 97.5])
    # Two-sided bootstrap p-value: twice the share of re-drawn differences on the
    # far side of zero. It is below 5% exactly when the 95% interval excludes 0.
    pvalue = min(1.0, 2 * min((differences <= 0).mean(), (differences >= 0).mean()))
    return {"difference": observed, "low_95": low, "high_95": high, "pvalue": pvalue}


def holm_adjusted(pvalues):
    """Holm correction for many comparisons at once (each p-value made stricter).

    With many Sharpe-ratio comparisons, one of them will look significant by luck
    sooner or later. Holm controls the chance of even one false "significant".
    """
    # Holm sorts the p-values; the smallest is multiplied by the number of tests,
    # the next by one less, and so on, keeping the order. [1] = adjusted p-values.
    return multipletests(pvalues, method="holm")[1]


# ======================================================================================
# 8. ROBUSTNESS CHECKS
# ======================================================================================
# Repeat the main analysis under different conditions to see if it still holds.

def replication_summary(returns, market, info, taus=None):
    """Replication rates (classical, BY-adjusted, Bayesian) for one dataset."""
    # The same dataset judged twice: factor by factor (classical) and jointly (Bayes).
    tests = run_tests_for_all_factors(returns, market)
    fit = fit_model({"data": (returns, market)}, info, taus=taus)
    factors = fit["factors"]
    claimed = factors["originally_significant"].astype(bool)
    return {
        "months": len(returns),
        "factors": int(claimed.sum()),
        "average_alpha": factors.loc[claimed, "alpha_ols"].mean(),
        "average_noise": factors.loc[claimed, "se_ols"].mean(),
        "classical_%": replication_rate(significant_after_adjustment(tests, "none"), info),
        "BY_adjusted_%": replication_rate(significant_after_adjustment(tests, "by"), info),
        "bayesian_%": bayesian_replication_rate(factors),
        "tau_theme": fit["taus"]["tau_theme"],
        "tau_own": fit["taus"]["tau_own"],
    }


def compare_regions(info, regions):
    """Replication rates per region, each region judged on its own data."""
    rows = {}
    for region in regions:
        rows[region] = replication_summary(load_factor_returns(region), load_market(region), info)
    return pd.DataFrame(rows).T


def joint_replication_rates(info, regions):
    """Replication rate per region when the regions learn from each other."""
    # One model for all regions together, so the signal layer links them.
    panels = {region: (load_factor_returns(region), load_market(region)) for region in regions}
    fit = fit_model(panels, info)
    rates = {}
    for region in regions:
        rates[region] = bayesian_replication_rate(
            fit["factors"][fit["factors"]["region"] == region]
        )
    return pd.Series(rates), fit


def compare_periods(returns, market, info, periods):
    """Replication rates when only part of the history is used."""
    rows = {}
    for label, (start, end) in periods.items():
        part = returns.loc[start:end]
        part = part.loc[:, part.notna().sum() >= MIN_MONTHS]
        rows[label] = replication_summary(part, market.loc[start:end], info)
    return pd.DataFrame(rows).T


def tau_sensitivity(returns, market, info, estimated, multipliers=(0.5, 1.0, 2.0)):
    """Replication rate when the estimated taus are halved or doubled."""
    rows = {}
    for multiplier in multipliers:
        # Impose the scaled taus instead of estimating them.
        fit = fit_model({"usa": (returns, market)}, info, taus=estimated * multiplier)
        rows[f"{multiplier} x estimated taus"] = {
            "tau_theme": fit["taus"]["tau_theme"],
            "tau_own": fit["taus"]["tau_own"],
            "bayesian_%": bayesian_replication_rate(fit["factors"]),
            "average_posterior_alpha": fit["factors"]["alpha_post"].mean(),
        }
    return pd.DataFrame(rows).T


def small_market_forecast_test(info, region="esp", split="2005-12-31", start=None,
                               min_stocks=MIN_STOCKS_PER_LEG):
    """Does learning from the US help to forecast alphas in a small market?

    All forecasts use data up to `split`; they are compared with the alphas that
    the small market produced afterwards. `start` and `min_stocks` restrict the
    small market's data (used in the Spain robustness check); the US data are
    never changed.
    """
    returns = load_factor_returns(region, min_stocks=min_stocks).loc[start:]
    market = load_market(region)
    us_returns, us_market = load_factor_returns("usa"), load_market("usa")
    past = returns.loc[:split]
    past = past.loc[:, past.notna().sum() >= MIN_MONTHS]
    small_panel = (past, market.loc[:split])
    us_panel = (us_returns.loc[:split], us_market.loc[:split])

    # Two forecasts from the same past data: Spain on its own, and Spain fitted
    # jointly with the US (keeping only the Spanish rows of the joint result).
    alone_fit = fit_model({region: small_panel}, info)
    alone = alone_fit["factors"]
    joint = fit_model({region: small_panel, "usa": us_panel}, info)["factors"]
    joint = joint[joint["region"] == region]

    first_test_month = pd.Timestamp(split) + pd.Timedelta(days=1)
    # Realised alphas re-scaled on the test period itself (later_alphas). The US
    # 2021-2025 test instead keeps the earlier fit's betas and scales. Both Spanish
    # fits scale Spain with the same Spanish data, so that definition would also be
    # possible here; the table also reports the error measured that way.
    realised = later_alphas(returns[past.columns], market, first_test_month)
    realised_past_units = realised_alphas_with_past_fit(alone_fit, returns, market,
                                                        first_test_month)
    claimed = alone.loc[alone["originally_significant"].astype(bool), "factor"]
    forecasts = {
        "Measured alpha (no model)": alone.set_index("factor")["alpha_ols"][claimed],
        "Bayesian, own data only": alone.set_index("factor")["alpha_post"][claimed],
        "Bayesian, own + US data": joint.set_index("factor")["alpha_post"][claimed],
    }
    table = forecast_errors(forecasts, realised[claimed])
    # The same error, with realised alphas in the units of the earlier fit.
    other = forecast_errors(forecasts, realised_past_units[claimed])
    table["mean_absolute_error_past_scaling"] = other["mean_absolute_error"]
    return table


def spain_robustness(info, variants, splits):
    """Repeat the Spanish analysis with stricter data rules.

    variants : {label: (first month or None, minimum stocks per leg)}
    splits   : the forecast dates of the main Spanish test

    For each variant: the Bayesian replication rate on Spanish data alone, and the
    forecast errors of "own data" against "own + US data", averaged over the dates.
    """
    rows = {}
    for label, (start, min_stocks) in variants.items():
        returns = load_factor_returns("esp", min_stocks=min_stocks).loc[start:]
        returns = returns.loc[:, returns.notna().sum() >= MIN_MONTHS]
        summary = replication_summary(returns, load_market("esp").loc[returns.index], info)

        own_errors, joint_errors = [], []
        for split in splits:
            test = small_market_forecast_test(info, "esp", split, start, min_stocks)
            own_errors.append(test.loc["Bayesian, own data only", "mean_absolute_error"])
            joint_errors.append(test.loc["Bayesian, own + US data", "mean_absolute_error"])
        # Arrays allow element-by-element comparison of the two lists of errors.
        own_errors, joint_errors = np.array(own_errors), np.array(joint_errors)

        rows[label] = {
            "first_month": returns.dropna(how="all").index[0].strftime("%Y-%m"),
            "factors": summary["factors"],
            "bayesian_%": summary["bayesian_%"],
            "error_own_data": own_errors.mean(),
            "error_own_plus_US": joint_errors.mean(),
            "dates_own_data_wins": f"{(own_errors < joint_errors).sum()} of {len(splits)}",
        }
    # .T mixes text and numbers in each column; infer_objects turns numbers back into numbers.
    return pd.DataFrame(rows).T.infer_objects()


# ======================================================================================
# 9. FIGURES AND TABLES
# ======================================================================================
# All figures, in one consistent style. Every function saves a PNG and shows it.

BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"
PURPLE = "#8e5bd6"
INK, GREY, LIGHT = "#191919", "#666666", "#e3e3e3"

# Matplotlib's default style for every figure made after this point.
plt.rcParams.update({
    "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight",
    "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
    "axes.titlelocation": "left", "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": GREY, "axes.labelcolor": GREY, "xtick.color": GREY,
    "ytick.color": GREY, "text.color": INK, "axes.grid": True, "grid.color": LIGHT,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "legend.frameon": False,
})


def save_figure(figure, name):
    """Save the figure in results/figures/ and display it."""
    FIGURE_DIR.mkdir(parents=True, exist_ok=True)
    figure.savefig(FIGURE_DIR / f"{name}.png")
    plt.show()


def format_cell(value):
    """Text of one table cell; a dash when there is no value."""
    if isinstance(value, float):
        return "-" if np.isnan(value) else f"{value + 0.0:g}"
    return str(value)


def save_table(table, name, decimals=2):
    """Save a table as CSV and as Markdown (easy to paste into the essay)."""
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    # Round numeric columns only; text columns are left as they are.
    rounded = table.copy()
    for column in rounded.columns:
        if pd.api.types.is_numeric_dtype(rounded[column]):
            rounded[column] = rounded[column].astype(float).round(decimals)
    rounded.to_csv(TABLE_DIR / f"{name}.csv", encoding="utf-8")

    # Markdown table: a header line, a separator line, then one line per row.
    header = [rounded.index.name or ""] + [str(column) for column in rounded.columns]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for label, row in rounded.iterrows():
        cells = [format_cell(value) for value in row]
        lines.append("| " + " | ".join([str(label)] + cells) + " |")
    (TABLE_DIR / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return rounded


def plot_factor_count(returns):
    """Number of factors with data in each month."""
    figure, axis = plt.subplots(figsize=(8, 3.2))
    axis.plot(returns.notna().sum(axis=1), color=BLUE, lw=2)
    axis.set_title("US factors with data, by month")
    axis.set_ylabel("Number of factors")
    axis.set_ylim(0)
    save_figure(figure, "fig01_factor_count")


def grouped_bars(table, colours, title, name, ylabel, size=(9, 4)):
    """Bars side by side: one group per row, one colour per column."""
    figure, axis = plt.subplots(figsize=size)
    # Each group of bars takes 80% of the space between groups; the bars of one
    # group are shifted left and right of the group's centre by "offset".
    width = 0.8 / len(table.columns)
    positions = np.arange(len(table))
    for i, column in enumerate(table.columns):
        offset = (i - (len(table.columns) - 1) / 2) * width
        bars = axis.bar(positions + offset, table[column], width * 0.94,
                        color=colours[i], label=column)
        labels = ["" if np.isnan(value) else f"{value:.0f}" for value in table[column]]
        axis.bar_label(bars, labels, padding=2, fontsize=8, color=INK)
    axis.margins(y=0.1)         # room for the numbers above the bars
    axis.set_xticks(positions, table.index)
    axis.grid(axis="x", visible=False)
    axis.set_title(title, pad=28)
    axis.set_ylabel(ylabel)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=len(table.columns))
    save_figure(figure, name)


def plot_shrinkage(factors):
    """OLS alpha against posterior alpha, one small panel per theme."""
    themes = sorted(factors["theme"].unique())
    figure, axes = plt.subplots(3, 5, figsize=(12, 7.2), sharex=True, sharey=True)
    low, high = factors["alpha_ols"].min() - 0.1, factors["alpha_ols"].max() + 0.1
    for axis, theme in zip(axes.flat, themes):
        mine = factors[factors["theme"] == theme]
        axis.plot([low, high], [low, high], color=GREY, lw=1, ls="--")
        axis.scatter(mine["alpha_ols"], mine["alpha_post"], s=26, color=BLUE,
                     edgecolor="white", lw=0.6)
        axis.set_title(theme, fontsize=10)
    # 15 panels for 13 themes: hide the unused ones.
    for axis in axes.flat[len(themes):]:
        axis.set_visible(False)
    figure.suptitle("Shrinkage: measured alpha against the model's estimate "
                    "(dashed line = no shrinkage)", x=0.07, ha="left", weight="bold")
    figure.supxlabel("Measured (OLS) alpha, % a month", color=GREY, fontsize=10)
    figure.supylabel("Posterior alpha, % a month", color=GREY, fontsize=10)
    figure.tight_layout()
    save_figure(figure, "fig03_shrinkage_by_theme")


def plot_posterior_by_theme(factors):
    """Posterior alpha and 95% credible interval of each factor, grouped by theme."""
    claimed = factors[factors["originally_significant"].astype(bool)]
    order = claimed.groupby("theme")["alpha_post"].median().sort_values().index
    figure, axis = plt.subplots(figsize=(12, 4.6))
    position, ticks = 0, []
    for theme in order:
        mine = claimed[claimed["theme"] == theme].sort_values("alpha_post")
        x = np.arange(position, position + len(mine))
        # Draw replicated factors in blue and the others in orange; the error bars
        # are +/- 1.96 posterior standard deviations (95% interval).
        for discovered, colour in [(True, BLUE), (False, ORANGE)]:
            keep = (mine["discovered"] == discovered).to_numpy()
            axis.errorbar(x[keep], mine["alpha_post"][keep], 1.96 * mine["sd_post"][keep],
                          fmt="o", ms=4, lw=1.4, color=colour)
        ticks.append(x.mean())          # theme label under the middle of its group
        position += len(mine) + 2       # leave a gap of 2 before the next theme
    axis.axhline(0, color=INK, lw=1)
    axis.set_xticks(ticks, order, rotation=35, ha="right")
    axis.grid(axis="x", visible=False)
    axis.set_ylabel("Posterior alpha, % a month")
    axis.set_title("Posterior alphas with 95% credible intervals", pad=26)
    axis.plot([], [], "o", color=BLUE, label="Replicated (interval above zero)")
    axis.plot([], [], "o", color=ORANGE, label="Not replicated")
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    save_figure(figure, "fig04_posterior_by_theme")


def plot_in_vs_out(alphas, regression):
    """In-sample against out-of-sample alpha with the GLS line."""
    figure, axis = plt.subplots(figsize=(6.2, 5))
    axis.scatter(alphas["in_sample"], alphas["out_of_sample"], s=30, color=BLUE,
                 edgecolor="white", lw=0.6)
    x = np.array([alphas["in_sample"].min(), alphas["in_sample"].max()])
    axis.plot(x, x, color=GREY, ls="--", lw=1, label="No decay")
    axis.plot(x, regression["intercept"] + regression["slope"] * x, color=ORANGE, lw=2,
              label=f"Fitted line, slope {regression['slope']:.2f}")
    axis.axhline(0, color=INK, lw=0.8)
    axis.set_xlabel("Alpha in the original paper's sample, % a month")
    axis.set_ylabel("Alpha afterwards, % a month")
    axis.set_title("Factors keep working, but less", pad=26)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    save_figure(figure, "fig05_in_vs_out_of_sample")


def plot_theme_forecasts(themes):
    """Forecast against realised alpha in 2021-2025, one row per theme."""
    themes = themes.sort_values("realised")
    figure, axis = plt.subplots(figsize=(8, 4.8))
    rows = np.arange(len(themes))
    # A grey line from forecast to outcome: the longer it is, the bigger the miss.
    axis.hlines(rows, themes["forecast"], themes["realised"], color=LIGHT, lw=3)
    axis.scatter(themes["forecast"], rows, s=50, color=BLUE, label="Forecast made in 2020", zorder=3)
    axis.scatter(themes["realised"], rows, s=50, color=ORANGE, label="Realised 2021-2025", zorder=3)
    axis.axvline(0, color=INK, lw=0.8)
    axis.set_yticks(rows, themes.index)
    axis.grid(axis="y", visible=False)
    axis.set_xlabel("Average alpha, % a month")
    axis.set_title("Which themes kept their promise?", pad=26)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2)
    save_figure(figure, "fig06_theme_forecasts")


# The figures show only the main strategies, so they stay readable. The tables list all.
LINE_COLOURS = {
    "Equal weight": BLUE, "Optimal, no shrinkage": ORANGE,
    "Mean-variance, sample cov": PURPLE,
    "Bayesian optimal": AQUA, "Ridge (ML)": YELLOW,
}


def plot_growth(gross):
    """Growth of 1 dollar (log scale) for the main strategies."""
    figure, axis = plt.subplots(figsize=(9, 4.4))
    # Value of 1 dollar invested at the start, for every strategy.
    wealth = (1 + gross / 100).cumprod()
    for name, colour in LINE_COLOURS.items():
        axis.plot(wealth[name], color=colour, lw=2, label=name)
    # On a log scale, equal slopes mean equal percentage growth.
    axis.set_yscale("log")
    axis.set_yticks([1, 2, 5, 10, 20, 40], ["1", "2", "5", "10", "20", "40"])
    # Leave a little room above the highest line shown.
    axis.set_ylim(0.9, 1.15 * wealth[list(LINE_COLOURS)].max().max())
    axis.minorticks_off()
    axis.set_ylabel("Value of 1 dollar (log scale)")
    axis.set_title("Growth before trading costs", pad=44)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3)
    save_figure(figure, "fig08_strategy_growth")


def plot_cost_sensitivity(sharpes):
    """Sharpe ratio as the assumed yearly holding cost rises."""
    figure, axis = plt.subplots(figsize=(8, 4.2))
    for name, colour in LINE_COLOURS.items():
        axis.plot(sharpes.index, sharpes[name], color=colour, lw=2, marker="o", ms=5, label=name)
    axis.axhline(0, color=INK, lw=0.8)
    axis.set_xlabel("Assumed cost, % a year per dollar held in factors")
    axis.set_ylabel("Sharpe ratio after costs")
    # The two strategies without any shrinkage hold over 40 dollars per dollar, so
    # they fall far below this range.
    axis.set_ylim(-1, 1.4)
    axis.set_title("The advantage depends on trading costs", pad=44)
    axis.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3)
    save_figure(figure, "fig09_cost_sensitivity")


# ======================================================================================
# 10. RESULTS SUMMARY
# ======================================================================================
# Collect the key results in results/RESULTS_SUMMARY.md.
#
# Every number is read from results/tables/, so the summary can never disagree with
# the code's output.

# (section title, figure files, table files)
SECTIONS = [
    ("1. Data", ["fig01_factor_count"], ["tab01_data_summary"]),
    ("2. Replication", ["fig02_replication_rates"],
     ["tab02_classical_replication", "tab03_replication_vs_paper", "tab04_model_parameters"]),
    ("3. Themes", ["fig03_shrinkage_by_theme", "fig04_posterior_by_theme"], ["tab05_themes"]),
    ("4. After the original sample", ["fig05_in_vs_out_of_sample"],
     ["tab06_out_of_sample_regressions", "tab07_marginal_factors"]),
    ("5. New data 2021-2025", ["fig06_theme_forecasts"],
     ["tab08_extension_forecasts", "tab09_extension_groups", "tab10_theme_errors"]),
    ("6. Spain and other regions", ["fig07_regions"],
     ["tab11_spain_stocks", "tab12_regions", "tab13_spain_forecasts", "tab13b_spain_robustness"]),
    ("7. Investment test", ["fig08_strategy_growth", "fig09_cost_sensitivity"],
     ["tab14_backtest_log", "tab15_strategy_performance", "tab16_sharpe_differences",
      "tab17_rebalancing_costs", "tab18_holding_costs", "tab24_weighting_decomposition"]),
    ("8. Robustness", [],
     ["tab19_periods_and_weighting", "tab20_prior_sensitivity", "tab21_strategy_periods",
      "tab22_largest_errors", "tab23_most_shrunk", "tab25_real_time_themes",
      "tab26_theme_agreement"]),
]


def read_table(name):
    """Read one saved result table."""
    return pd.read_csv(TABLE_DIR / f"{name}.csv", index_col=0)


def headline_numbers():
    """The numbers most likely to be needed for the abstract."""
    rates = read_table("tab03_replication_vs_paper")
    decay = read_table("tab06_out_of_sample_regressions").iloc[0]
    later = read_table("tab09_extension_groups").loc["Discovered by the model"]
    # The rows of tab12_regions are called "US", "Spain", ... because the notebook
    # renames the region codes ("usa", "esp", ...) before saving the table
    # (section 5, the cell that calls rp.compare_regions).
    regions = read_table("tab12_regions")
    sharpe = read_table("tab15_strategy_performance")["sharpe"]
    costs = read_table("tab18_holding_costs")
    bayes, ours = rates.loc["Bayesian US"], "Our data to 2020"
    # Each sentence fills in numbers read from the tables above.
    return [
        f"Bayesian replication rate, US: {bayes[ours]}% (paper: {bayes['Paper']}%); "
        f"{bayes['Our data to 2025']}% with data to 2025.",
        f"Alpha falls from {decay['average forecast']}% a month in the original samples to "
        f"{decay['average alpha afterwards']}% afterwards.",
        f"Factors accepted in 2020 earned {later['alpha_after']}% a month in 2021-2025 "
        f"(t = {later['tstat_after']}).",
        f"Spain: {regions.loc['Spain', 'bayesian_%']:.0f}% replicate on Spanish data alone, "
        f"against {regions.loc['US', 'bayesian_%']:.0f}% in the US.",
        f"Sharpe ratio before costs: equal weight {sharpe['Equal weight']}, mean-variance "
        f"without shrinkage {sharpe['Mean-variance, sample cov']}, Bayesian optimal "
        f"{sharpe['Bayesian optimal']}, ridge {sharpe['Ridge (ML)']}.",
        f"With a holding cost of 1% a year: equal weight {costs.loc[1.0, 'Equal weight']}, "
        f"mean-variance without shrinkage {costs.loc[1.0, 'Mean-variance, sample cov']}, "
        f"Bayesian optimal {costs.loc[1.0, 'Bayesian optimal']}, "
        f"ridge {costs.loc[1.0, 'Ridge (ML)']}.",
    ]


def write_results_summary():
    """Write the summary file."""
    lines = ["# Results summary", "",
             "Written automatically by `python replication.py`. Alphas are in percent per month, for "
             "factors scaled to 10% yearly volatility.", "", "## Headline numbers", ""]
    lines += [f"- {sentence}" for sentence in headline_numbers()]
    # Then each section: its figure file names and the full text of its tables.
    for title, figures, tables in SECTIONS:
        lines += ["", f"## {title}", ""]
        for figure in figures:
            lines.append(f"- Figure: `results/figures/{figure}.png`")
        for table in tables:
            text = (TABLE_DIR / f"{table}.md").read_text(encoding="utf-8")
            lines += ["", f"**{table}**", "", text.strip()]
    # Everything the code produces goes into results/. Create it if it is missing
    # (for example in a fresh copy of the project).
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    path = RESULTS_DIR / "RESULTS_SUMMARY.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ======================================================================================
# 11. RUNNING EVERYTHING
# ======================================================================================
# Reproduce every number, table and figure with one command:  python replication.py
# nbformat and nbconvert are imported only here, because only this step needs them.

# Packages needed to run the notebook, but not to import this file.
NOTEBOOK_PACKAGES = ["nbformat", "nbconvert", "ipykernel"]


def check_notebook_packages():
    """Stop with one clear line if a package needed to run the notebook is missing."""
    import importlib.util
    for package in NOTEBOOK_PACKAGES:
        # find_spec looks for a package without importing it; None means not installed.
        if importlib.util.find_spec(package) is None:
            raise SystemExit(f"Missing package {package} — run: pip install -r requirements.txt")


def show_progress(start):
    """Return a function that prints the title of each notebook section as it starts.

    The notebook's sections are its "## " headings ("## 3. The Bayesian model", ...).
    nbconvert calls the returned function just before each cell, so the terminal
    shows which part of the analysis is running and how many seconds have passed.
    It only prints: it does not change what the notebook computes.
    """
    def on_cell_start(cell, cell_index, **other):
        if cell.cell_type != "markdown":
            return
        for line in cell.source.splitlines():
            if line.startswith("## "):
                print(f"  [{time.time() - start:3.0f}s] {line[3:].strip()} ...", flush=True)
    return on_cell_start


def run_notebook(progress=None):
    """Execute the notebook and save it with its fresh output.

    progress, if given, is called before each cell (see show_progress).
    """
    import nbformat
    from nbconvert.preprocessors import ExecutePreprocessor

    path = PROJECT_DIR / "notebooks" / "01_main.ipynb"
    notebook = nbformat.read(path, as_version=4)
    # Start a fresh Python kernel and run every cell in order, as "Run all" does,
    # with the notebook's own folder as the working directory. Stop if a cell
    # fails or the whole run takes more than 30 minutes.
    executor = ExecutePreprocessor(timeout=1800, kernel_name="python3")
    if progress is not None:
        executor.on_cell_start = progress
    executor.preprocess(notebook, {"metadata": {"path": str(path.parent)}})
    # Save the notebook with the new outputs (tables, figures) inside it.
    nbformat.write(notebook, path)


def parse_arguments(argv=None):
    """Read the command-line options. There is one: --no-open."""
    parser = argparse.ArgumentParser(
        description="Reproduce every number, table and figure of the project.")
    parser.add_argument("--no-open", action="store_true",
                        help="do not open results/dashboard.html in the browser")
    return parser.parse_args(argv)


def main(argv=None):
    """Check the data, run the notebook, write the summary, then show the results."""
    options = parse_arguments(argv)
    check_notebook_packages()
    start = time.time()
    print("Reproducing every result of the project (about a minute).", flush=True)
    print("Checking the data files ...", flush=True)
    download_missing_files()
    verify_files()
    print("Running the notebook, section by section:", flush=True)
    run_notebook(progress=show_progress(start))
    print("Writing results/RESULTS_SUMMARY.md ...", flush=True)
    write_results_summary()
    show_results(open_browser=not options.no_open)
    print(f"Done in {time.time() - start:.0f} seconds. Everything is in {RESULTS_DIR}")


# ======================================================================================
# 12. TERMINAL SUMMARY AND DASHBOARD
# ======================================================================================
# Show the key results when the run is finished: a short summary printed in the
# terminal, and a one-page dashboard (results/dashboard.html) opened in the browser.
#
# Nothing here computes a result. Every number is read, as text, from the files that
# the notebook and section 10 have just written to results/, so the terminal and the
# dashboard show exactly what those files contain. The dashboard is a single file
# with the figures inside it, so it works offline and opens with a double-click.

DASHBOARD_PATH = RESULTS_DIR / "dashboard.html"
TERMINAL_WIDTH = 80                 # characters per line in a normal terminal

# Setting the environment variable REPLICATION_NO_OPEN=1 has the same effect as
# --no-open (useful for automatic runs).
NO_OPEN_VARIABLE = "REPLICATION_NO_OPEN"

# Shorter strategy names, used only in the terminal so the tables fit its width.
SHORT_NAMES = {
    "Mean-variance, sample cov, posterior alphas": "MV, sample cov, post. alphas",
    "Mean-variance, sample cov": "MV, sample cov",
    "Mean-variance, theme cov": "MV, theme cov",
}

# Every figure with its caption, in the order of the numbered files.
FIGURE_CAPTIONS = [
    ("fig01_factor_count",
     "Figure 1. Number of US factors with data in each month, 1926 to 2025."),
    ("fig02_replication_rates",
     "Figure 2. Replication rate at each step, from raw average returns to the Bayesian "
     "model: the paper's numbers next to ours, with data to 2020 and to 2025."),
    ("fig03_shrinkage_by_theme",
     "Figure 3. Measured (OLS) alpha against the model's posterior alpha, one panel per "
     "theme: how much the model shrinks each measured alpha."),
    ("fig04_posterior_by_theme",
     "Figure 4. Posterior alpha of every factor with its 95% credible interval, grouped "
     "by theme. Blue: interval above zero (replicated). Orange: not replicated."),
    ("fig05_in_vs_out_of_sample",
     "Figure 5. Alpha in the original paper's sample against alpha afterwards. The fitted "
     "line is flatter than the 'no decay' line: factors keep working, but less."),
    ("fig06_theme_forecasts",
     "Figure 6. For each theme, the average alpha the model forecast at the end of 2020 "
     "next to the average alpha realised in 2021 to 2025."),
    ("fig07_regions",
     "Figure 7. Replication rate by region: classical, BY-adjusted, Bayesian on the "
     "region's own data, and Bayesian learning from other regions."),
    ("fig08_strategy_growth",
     "Figure 8. Growth of one dollar in each strategy before trading costs (log scale)."),
    ("fig09_cost_sensitivity",
     "Figure 9. Sharpe ratio after a holding cost of x% a year per dollar held in factors."),
]

# The tables shown in the dashboard: (title, table file, one-line explanation).
DASHBOARD_TABLES = [
    ("Replication rates: the paper and our replication", "tab03_replication_vs_paper",
     "Percent of the originally significant factors that replicate under each method."),
    ("Model parameters", "tab04_model_parameters",
     "The Bayesian model's prior (the taus) and its expected share of false discoveries."),
    ("Strategy performance before costs", "tab15_strategy_performance",
     "Each strategy invests year by year using only past data; returns in % a year."),
    ("Sharpe-ratio differences with the Holm correction", "tab16_sharpe_differences",
     "Block-bootstrap tests; holm_pvalue corrects for testing many differences at once."),
    ("Sharpe ratio after holding costs", "tab18_holding_costs",
     "Sharpe ratio when holding a factor costs the given % a year per dollar of exposure."),
    ("Regions", "tab12_regions",
     "Replication rates and model parameters of each region, judged on its own data."),
    ("Spain: does US evidence improve forecasts?", "tab13_spain_forecasts",
     "Forecasts made with data up to each date, compared with what Spanish factors earned later."),
    ("Real-time themes against the authors' themes", "tab25_real_time_themes",
     "The investment test repeated with themes built only from past data."),
    ("Agreement between the two sets of themes", "tab26_theme_agreement",
     "Adjusted Rand index: 1 means identical themes, 0 means no more alike than chance."),
]


def read_text_table(name):
    """Read a saved result table as text, exactly as it is written in the CSV file."""
    # dtype=str keeps every cell as the text in the file (no rounding or reformatting);
    # keep_default_na=False keeps empty cells as "" instead of turning them into NaN.
    table = pd.read_csv(TABLE_DIR / f"{name}.csv", index_col=0, dtype=str,
                        keep_default_na=False)
    table.index = table.index.astype(str)
    return table


def as_number(text):
    """Write a number from a table without trailing zeros: "98.0" becomes "98"."""
    return f"{float(text):g}"


def short_name(text):
    """Shorten the long strategy names inside a piece of text (terminal only)."""
    # Longest names first, so "..., posterior alphas" is replaced before its start.
    for long in sorted(SHORT_NAMES, key=len, reverse=True):
        text = text.replace(long, SHORT_NAMES[long])
    return text


def headline_cards():
    """The key numbers: a list of dictionaries with title, value, detail and meaning."""
    rates = read_text_table("tab03_replication_vs_paper").loc["Bayesian US"]
    taus = read_text_table("tab04_model_parameters")
    decay = read_text_table("tab06_out_of_sample_regressions").iloc[0]
    groups = read_text_table("tab09_extension_groups")
    regions = read_text_table("tab12_regions")
    sharpe = read_text_table("tab15_strategy_performance")["sharpe"]
    tests = read_text_table("tab16_sharpe_differences")
    found, missed = groups.loc["Discovered by the model"], groups.loc["Not discovered"]
    spain, us = regions.loc["Spain"], regions.loc["US"]
    best = tests.loc["Bayesian optimal minus Equal weight"]
    return [
        {"title": "Replication rate, US",
         "value": f"{rates['Our data to 2020']}%",
         "detail": f"Paper: {rates['Paper']}%. With data to 2025: {rates['Our data to 2025']}%.",
         "meaning": "Share of the factors that were significant in their original papers "
                    "whose alpha the Bayesian model still finds above zero."},
        {"title": "Prior of the model (tau)",
         "value": f"{taus.loc['tau theme (% a month)', 'Our data to 2020']} / "
                  f"{taus.loc['tau own (% a month)', 'Our data to 2020']}",
         "detail": f"Paper: {taus.loc['tau theme (% a month)', 'Paper']} / "
                   f"{taus.loc['tau own (% a month)', 'Paper']} (% a month, theme / own).",
         "meaning": "How much true alphas differ between themes, and between factors "
                    "within a theme. Our estimates match the paper's."},
        {"title": "Alpha after publication",
         "value": f"{decay['average forecast']}% to {decay['average alpha afterwards']}%",
         "detail": "Average alpha a month: in the original samples, then afterwards.",
         "meaning": "Factors keep working after their original sample ends, but at "
                    "about half the strength."},
        {"title": "New data, 2021-2025",
         "value": f"{found['alpha_after']}% vs {missed['alpha_after']}%",
         "detail": f"Accepted in 2020: {as_number(found['factors'])} factors, "
                   f"t = {found['tstat_after']}. Rejected: {as_number(missed['factors'])} "
                   f"factors, t = {missed['tstat_after']}.",
         "meaning": "Alpha a month on data the paper never saw, for the factors the model "
                    "accepted at the end of 2020 and for those it rejected."},
        {"title": "Spain",
         "value": f"{float(spain['bayesian_%']):.0f}% vs {float(us['bayesian_%']):.0f}%",
         "detail": f"Average alpha {spain['average_alpha']}% a month in Spain, "
                   f"{us['average_alpha']}% in the US.",
         "meaning": "Share of factors that replicate on Spanish data alone, against the US. "
                    "Spanish alphas are smaller and noisier, so far fewer pass."},
        {"title": "Investment test",
         "value": f"{sharpe['Bayesian optimal']} vs {sharpe['Equal weight']}",
         "detail": f"Sharpe ratio before costs, Bayesian optimal vs equal weight. "
                   f"Holm p-value of the difference: {best['holm_pvalue']}.",
         "meaning": "Weighting factors with the Bayesian model raises the Sharpe ratio, "
                    "but the gain is not statistically significant after the Holm correction."},
    ]


def text_table(header, rows):
    """Lay out rows of text as aligned columns: the first on the left, the rest on the right."""
    everything = [header] + rows
    widths = [max(len(row[i]) for row in everything) for i in range(len(header))]
    lines = []
    for row in everything:
        cells = [row[0].ljust(widths[0])]
        cells += [cell.rjust(width) for cell, width in zip(row[1:], widths[1:])]
        lines.append(" ".join(cells).rstrip())
    # A line of dashes under the header.
    lines.insert(1, "-" * max(len(line) for line in lines))
    return lines


def dash_if_empty(text):
    """Show an empty cell as a dash, as the Markdown tables do."""
    return text if text != "" else "-"


def terminal_summary():
    """The text printed at the end of the run: headline numbers and three key tables."""
    rule = "=" * TERMINAL_WIDTH
    lines = ["", rule, "RESULTS".center(TERMINAL_WIDTH), rule, ""]

    # Headline numbers, one block per card.
    import textwrap
    for card in headline_cards():
        lines.append(f"{card['title']}: {card['value']}")
        lines += textwrap.wrap(card["detail"], TERMINAL_WIDTH, initial_indent="  ",
                               subsequent_indent="  ")

    # Strategy performance (table 15).
    performance = read_text_table("tab15_strategy_performance")
    columns = [("sharpe", "Sharpe"), ("return_%", "Ret %"), ("volatility_%", "Vol %"),
               ("max_drawdown_%", "MaxDD %"), ("exposure", "Expos."),
               ("breakeven_bps", "BE bps"), ("breakeven_holding_cost_%", "BE hold %")]
    rows = [[short_name(name)] + [dash_if_empty(row[column]) for column, _ in columns]
            for name, row in performance.iterrows()]
    lines += ["", "Strategy performance before costs (% a year)", ""]
    lines += text_table(["Strategy"] + [label for _, label in columns], rows)
    lines += textwrap.wrap(
        "MaxDD = maximum drawdown. Expos. = average sum of absolute factor positions. "
        "BE = break-even cost: per unit of turnover in basis points, or a holding cost "
        "in % a year. MV = mean-variance.", TERMINAL_WIDTH, break_on_hyphens=False)

    # Sharpe-ratio differences with the Holm correction (table 16), in its two families.
    tests = read_text_table("tab16_sharpe_differences")
    for family, title in [("against equal weight", "Sharpe ratio minus equal weight"),
                          ("diagnostic", "Diagnostic comparisons (A minus B)")]:
        rows = []
        for name, row in tests[tests["family"] == family].iterrows():
            if family == "against equal weight":
                name = name.replace(" minus Equal weight", "")
            rows.append([short_name(name).replace(" minus ", " - ")]
                        + [row[c] for c in ["difference", "low_95", "high_95", "pvalue",
                                            "holm_pvalue"]])
        lines += ["", title, ""]
        lines += text_table(["Comparison", "Diff", "Low 95", "High 95", "p", "Holm p"], rows)

    # Holding costs (table 18), turned on its side: one row per strategy.
    costs = read_text_table("tab18_holding_costs")
    header = ["Strategy"] + [f"{as_number(cost)}%" for cost in costs.index]
    rows = [[short_name(name)] + [costs.loc[cost, name] for cost in costs.index]
            for name in costs.columns]
    lines += ["", "Sharpe ratio after a holding cost of x% a year", ""]
    lines += text_table(header, rows)
    lines += ["", rule]
    return "\n".join(lines)


def html_table(table):
    """A result table as an HTML table (every cell escaped, so text shows as text)."""
    escape = html.escape
    # <wbr> marks where a long column name may break onto a new line (after "_" or
    # ", "), so wide tables fit the page; it does not change the text shown.
    names = [table.index.name or ""] + list(table.columns)
    header = "".join(
        "<th>" + escape(str(name)).replace("_", "_<wbr>").replace(", ", ", <wbr>") + "</th>"
        for name in names)
    body = []
    for name, row in table.iterrows():
        cells = "".join(f"<td>{escape(dash_if_empty(value))}</td>" for value in row)
        body.append(f"<tr><th>{escape(name)}</th>{cells}</tr>")
    return (f'<div class="scroll"><table><thead><tr>{header}</tr></thead>'
            f"<tbody>{''.join(body)}</tbody></table></div>")


def embedded_image(path):
    """A PNG file as text that can sit inside the HTML page (base64 encoding)."""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


# Inline style sheet of the dashboard: plain colours, readable widths, no web fonts.
DASHBOARD_CSS = """
body { font-family: -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; color: #191919;
       background: #f6f7f9; margin: 0; line-height: 1.45; }
main { max-width: 1100px; margin: 0 auto; padding: 32px 24px 64px; }
h1 { font-size: 28px; margin: 0 0 4px; }
h2 { font-size: 20px; margin: 40px 0 8px; border-bottom: 1px solid #e3e3e3; padding-bottom: 6px; }
h3 { font-size: 16px; margin: 28px 0 2px; }
.muted { color: #666666; font-size: 14px; }
.cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 16px;
         margin-top: 24px; }
.card { background: white; border: 1px solid #e3e3e3; border-radius: 10px; padding: 16px 18px; }
.card .title { font-size: 13px; text-transform: uppercase; letter-spacing: .04em; color: #666666; }
.card .value { font-size: 30px; font-weight: 700; color: #257de0; margin: 4px 0; }
.card .detail { font-size: 14px; }
.card .meaning { font-size: 14px; color: #666666; margin-top: 8px; }
.scroll { overflow-x: auto; background: white; border: 1px solid #e3e3e3; border-radius: 8px;
          margin-top: 8px; }
table { border-collapse: collapse; font-size: 13px; width: 100%; }
th, td { padding: 6px 10px; border-bottom: 1px solid #eeeeee; white-space: nowrap; }
td { text-align: right; font-variant-numeric: tabular-nums; }
th { text-align: left; font-weight: 600; }
thead th { background: #f0f2f5; white-space: normal; vertical-align: bottom; min-width: 48px; }
thead th:not(:first-child) { text-align: right; }
figure { background: white; border: 1px solid #e3e3e3; border-radius: 8px; margin: 16px 0;
         padding: 16px; }
figure img { max-width: 100%; height: auto; display: block; margin: 0 auto; }
figcaption { font-size: 14px; color: #444444; margin-top: 8px; }
ul.files { font-size: 13px; color: #444444; columns: 2; }
"""


def dashboard_html():
    """The whole dashboard page as one string of HTML."""
    escape = html.escape
    generated = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    manifest = json.loads((RAW_DIR / "MANIFEST.json").read_text(encoding="utf-8"))

    parts = ["<!DOCTYPE html>", '<html lang="en"><head><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             "<title>Is there a replication crisis in finance? Results dashboard</title>",
             f"<style>{DASHBOARD_CSS}</style></head><body><main>",
             "<h1>Is there a replication crisis in finance?</h1>",
             '<p class="muted">Replication and extension of Jensen, Kelly and Pedersen (2023), '
             "<i>Journal of Finance</i> 78(5). Alphas are in percent per month, for factors "
             "scaled to 10% yearly volatility.</p>",
             f'<p class="muted">Generated on {escape(generated)} by '
             "<code>python replication.py</code>. Every number below is read from "
             "<code>results/tables/</code>.</p>"]

    # Headline cards.
    parts.append('<div class="cards">')
    for card in headline_cards():
        parts.append(
            f'<div class="card"><div class="title">{escape(card["title"])}</div>'
            f'<div class="value">{escape(card["value"])}</div>'
            f'<div class="detail">{escape(card["detail"])}</div>'
            f'<div class="meaning">{escape(card["meaning"])}</div></div>')
    parts.append("</div>")

    # Key tables.
    parts.append("<h2>Key tables</h2>")
    for title, name, explanation in DASHBOARD_TABLES:
        parts.append(f"<h3>{escape(title)}</h3>")
        parts.append(f'<p class="muted">{escape(explanation)} '
                     f"(<code>results/tables/{escape(name)}.csv</code>)</p>")
        parts.append(html_table(read_text_table(name)))

    # Figures, embedded in the page so it needs no other file.
    parts.append("<h2>Figures</h2>")
    for name, caption in FIGURE_CAPTIONS:
        parts.append(f'<figure><img src="{embedded_image(FIGURE_DIR / f"{name}.png")}" '
                     f'alt="{escape(caption)}"><figcaption>{escape(caption)} '
                     f"(<code>results/figures/{escape(name)}.png</code>)</figcaption></figure>")

    # Where the numbers come from.
    parts.append("<h2>Data files</h2>")
    parts.append('<p class="muted">Raw files in <code>data/raw/</code>, checked against '
                 "their recorded SHA-256 fingerprints before every run. Factor and market "
                 "returns: Global Factor Data (jkpfactors.com), CC BY-NC 4.0. Themes and "
                 "factor details: the authors' repository bkelly-lab/ReplicationCrisis.</p>")
    parts.append('<ul class="files">')
    for file_name, record in manifest.items():
        parts.append(f"<li><code>{escape(file_name)}</code>, downloaded "
                     f"{escape(record['downloaded'])}</li>")
    parts.append("</ul></main></body></html>")
    return "\n".join(parts) + "\n"


def write_dashboard(path=DASHBOARD_PATH):
    """Write the dashboard page and return where it was written."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(dashboard_html(), encoding="utf-8")
    return path


def browser_allowed():
    """False when no one is there to look at a browser: tests, Colab, or the variable."""
    if os.environ.get(NO_OPEN_VARIABLE, "").strip().lower() in ("1", "true", "yes"):
        return False
    if "pytest" in sys.modules or "PYTEST_CURRENT_TEST" in os.environ:
        return False
    if "google.colab" in sys.modules:
        return False
    return True


def show_results(open_browser=True, dashboard_path=DASHBOARD_PATH):
    """Print the terminal summary, write the dashboard and, if allowed, open it."""
    print(terminal_summary())
    path = write_dashboard(dashboard_path)
    print(f"Dashboard: {path}")
    if open_browser and browser_allowed():
        # as_uri() turns the path into a file:// address (spaces become %20).
        try:
            opened = webbrowser.open(path.resolve().as_uri())
        except webbrowser.Error:
            opened = False
        if not opened:
            print("Could not open a browser. Double-click the file above to see it.")


# This block runs only when the file is started as "python replication.py" (or with
# the Run button), not when the notebook or the tests import it.
if __name__ == "__main__":
    main()
