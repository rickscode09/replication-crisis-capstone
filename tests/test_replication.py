"""Tests that check the code is right.  Run with:  python -m pytest

The first group checks the Bayesian model, the second the performance and cost
measures, the third the diagnostic strategies, then the look-ahead checks (on
simulated and on the real data) and the real-time theme clustering. The last group
checks the reporting code (section 12): the terminal summary, the dashboard, the
--no-open option and the message shown when a package is missing.
"""
import csv
import os
import subprocess
import sys
import webbrowser
from html.parser import HTMLParser

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

import replication as rp

# Each test builds a small situation whose right answer is known (by hand, by
# simulation, or from another library) and checks that the code gives that answer.
# pytest runs every function whose name starts with "test_"; an assert that fails
# makes that test fail.


# ---- The Bayesian model --------------------------------------------------------
def test_recovers_known_taus():
    """Simulate alphas with known taus; the estimates must come out close."""
    random = np.random.default_rng(0)
    themes = np.repeat(np.arange(200), 10)      # many themes, so luck averages out
    true_theme, true_own, noise_sd = 0.35, 0.20, 0.10
    # True alpha = a theme part (shared by the 10 factors of a theme; [themes]
    # copies each theme's draw to its members) + an own part for every factor.
    alphas = (random.normal(0, true_theme, 200)[themes]
              + random.normal(0, true_own, len(themes)))
    # What we "measure" is the true alpha plus independent noise.
    measured = alphas + random.normal(0, noise_sd, len(themes))

    # The noise is known exactly here, so give the model its true covariance.
    noise_cov = noise_sd ** 2 * np.eye(len(themes))
    taus, _ = rp.estimate_taus(measured, noise_cov, rp.same_group_matrix(themes))
    assert abs(taus["tau_theme"] - true_theme) < 0.05
    assert abs(taus["tau_own"] - true_own) < 0.02


def test_wide_prior_gives_ols_and_narrow_prior_gives_zero():
    """A prior that knows nothing trusts the data; a dogmatic prior ignores it."""
    measured = np.array([0.6, 0.2, -0.1])
    noise_cov = 0.04 * np.eye(3)
    same_theme = rp.same_group_matrix(["value", "value", "momentum"])
    # Huge taus (1000) = "alphas could be anything"; tiny taus = "alphas are zero".
    wide, _ = rp.posterior(measured, noise_cov, rp.prior_covariance(1e3, 1e3, same_theme))
    narrow, _ = rp.posterior(measured, noise_cov, rp.prior_covariance(1e-4, 1e-4, same_theme))
    assert np.allclose(wide, measured, atol=1e-4)
    assert np.allclose(narrow, 0, atol=1e-4)


def test_noisier_factor_is_shrunk_more():
    """Two factors with the same measured alpha: the noisier one is believed less."""
    measured = np.array([0.5, 0.5])
    noise_cov = np.diag([0.1 ** 2, 0.4 ** 2])        # second factor 4 times noisier
    prior = rp.prior_covariance(0.35, 0.2, rp.same_group_matrix(["a", "b"]))
    mean, _ = rp.posterior(measured, noise_cov, prior)
    assert mean[1] < mean[0] < 0.5


def test_posterior_matches_paper_formula():
    """Our rearranged formula must equal the paper's eq. 24 and 25."""
    random = np.random.default_rng(1)
    # root x root' is always a valid covariance matrix; adding a little to the
    # diagonal makes sure it can be inverted, as the paper's formula requires.
    root = random.normal(size=(6, 6))
    noise_cov = root @ root.T / 100 + 0.01 * np.eye(6)
    measured = random.normal(size=6)
    prior = rp.prior_covariance(0.3, 0.2, rp.same_group_matrix([0, 0, 0, 1, 1, 2]))
    mean, covariance = rp.posterior(measured, noise_cov, prior)

    # The paper's version: posterior precision = prior precision + data precision.
    paper_covariance = np.linalg.inv(np.linalg.inv(prior) + np.linalg.inv(noise_cov))
    paper_mean = paper_covariance @ np.linalg.inv(noise_cov) @ measured
    assert np.allclose(mean, paper_mean)
    assert np.allclose(covariance, paper_covariance)


def test_worked_example_in_learning_guide():
    """The numbers worked out by hand in docs/LEARNING_GUIDE.md."""
    prior = rp.prior_covariance(0.3, 0.2, rp.same_group_matrix(["V", "V", "M"]))
    mean, _ = rp.posterior(np.array([0.6, 0.2, 0.6]), 0.04 * np.eye(3), prior)
    assert np.allclose(mean, [0.438, 0.238, 0.459], atol=0.001)


def test_alpha_matches_statsmodels():
    """Both our routes to the CAPM alpha must agree with a plain regression."""
    random = np.random.default_rng(2)
    dates = pd.date_range("2000-01-31", periods=240, freq="ME")
    market = pd.Series(random.normal(0.5, 4, 240), index=dates, name="market")
    # A factor with true alpha 0.3 and beta 0.4, plus noise.
    factor = 0.3 + 0.4 * market + pd.Series(random.normal(0, 2, 240), index=dates)
    expected = sm.OLS(factor, sm.add_constant(market)).fit().params["const"]

    # Route 1: the regression in run_test.
    assert np.isclose(rp.run_test(factor, market)["estimate"], expected)
    # Route 2: hedge and scale, then undo the scaling to get back to percent.
    scaled, betas, scales = rp.hedge_and_scale(factor.to_frame("f"), market)
    assert np.isclose(scaled["f"].mean() / scales["f"], expected)


# ---- Performance and costs -------------------------------------------------------
def test_maximum_drawdown_by_hand():
    """+10%, -20%, +5%, -10%: wealth 1.10, 0.88, 0.924, 0.8316.

    The peak is 1.10, the lowest point after it 0.8316, so the drawdown is
    0.8316 / 1.10 - 1 = -24.4%.
    """
    assert np.isclose(rp.maximum_drawdown(pd.Series([10.0, -20.0, 5.0])), -20.0)
    assert np.isclose(rp.maximum_drawdown(pd.Series([10.0, -20.0, 5.0, -10.0])), -24.4)
    # A loss in the first month counts from the starting value of 1.
    assert np.isclose(rp.maximum_drawdown(pd.Series([-10.0, 5.0])), -10.0)


def tiny_backtest():
    """A fake backtest: one strategy, two years of zero returns, known trading."""
    months = pd.date_range("2001-01-31", periods=24, freq="ME")
    gross = pd.DataFrame({"A": 0.0}, index=months)
    trading = pd.DataFrame({
        "strategy": ["A", "A"], "year": [2001, 2002],
        "turnover": [2.0, 0.5], "exposure": [3.0, 4.0],
    })
    return {"gross": gross, "trading": trading}


def test_rebalancing_cost_is_charged_once_each_january():
    """Turnover 2.0 at 25 bps costs 0.5% in January 2001; 0.5 costs 0.125% in 2002."""
    net = rp.net_returns(tiny_backtest(), cost_bps=25)["A"]
    assert np.isclose(net["2001-01"].iloc[0], -0.5)
    assert np.isclose(net["2002-01"].iloc[0], -0.125)
    assert np.isclose(net.sum(), -0.625)            # nothing charged in other months


def test_holding_cost_is_charged_every_month():
    """Exposure 3 at 1.2% a year costs 0.3% a month in 2001; exposure 4 costs 0.4%."""
    net = rp.net_of_holding_costs(tiny_backtest(), yearly_cost=1.2)["A"]
    assert np.allclose(net["2001"], -0.3)
    assert np.allclose(net["2002"], -0.4)


def test_sharpe_ratio_by_hand():
    """Returns 1%, 2%, 3%: average 2, standard deviation 1 (dividing by n - 1 = 2).

    Monthly Sharpe ratio 2 / 1 = 2; yearly: 2 x sqrt(12) = 6.928.
    """
    assert np.isclose(rp.sharpe_ratio(pd.Series([1.0, 2.0, 3.0])), 2 * np.sqrt(12))


# ---- Diagnostic strategies -----------------------------------------------------------
def test_mean_variance_weights_by_hand():
    """Two uncorrelated factors with variances 4 and 1 and alphas 0.4 and 0.2.

    weights = covariance^-1 x alpha = (0.4 / 4, 0.2 / 1) = (0.1, 0.2).
    """
    weights = rp.mean_variance_weights(np.diag([4.0, 1.0]), [0.4, 0.2])
    assert np.allclose(weights, [0.1, 0.2])


def test_by_selection_is_stricter_than_t_test():
    """BY demands more evidence than t > 1.96, never less."""
    random = np.random.default_rng(4)
    factors = pd.DataFrame({"alpha_ols": random.normal(0.2, 0.2, 100), "se_ols": 0.1})
    # 100 factors with t-statistics around 2: many pass t > 1.96, fewer pass BY.
    passes_by = rp.by_selected(factors)
    passes_t = factors["alpha_ols"] / factors["se_ols"] > rp.CRITICAL_Z
    assert passes_by.sum() < passes_t.sum()
    assert not (passes_by & ~passes_t).any()       # nothing passes BY but fails the t-test


def test_holm_is_stricter_than_raw_pvalues():
    """Holm by hand for p = 0.01, 0.04, 0.03: sorted 0.01, 0.03, 0.04 times 3, 2, 1.

    0.01 x 3 = 0.03; 0.03 x 2 = 0.06; 0.04 x 1 = 0.04, raised to 0.06 so the order is kept.
    """
    assert np.allclose(rp.holm_adjusted([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])


def test_every_strategy_exists_and_is_finite():
    """The real backtest contains every name in STRATEGIES, with finite returns every month."""
    info, returns, market = rp.load_factor_info(), rp.load_factor_returns(), rp.load_market()
    gross = rp.run_backtest(returns, market, info)["gross"]
    # Same names in the same order, and no NaN or infinite return anywhere.
    assert list(gross.columns) == rp.STRATEGIES
    for name in rp.STRATEGIES:
        assert np.isfinite(gross[name]).all(), name


# ---- No look-ahead -----------------------------------------------------------------
def test_backtest_does_not_use_future_returns():
    """Change every return after 1999. Everything decided up to 1999 must stay identical."""
    random = np.random.default_rng(3)
    months = pd.date_range("1985-01-31", "2003-12-31", freq="ME")
    names = [f"f{i}" for i in range(36)]
    # Strong alphas (0.5% to 1.5% a month), so every strategy selects some factors.
    alphas = random.uniform(0.5, 1.5, len(names))
    returns = pd.DataFrame(alphas + random.normal(0, 3, (len(months), len(names))),
                           index=months, columns=names)
    market = pd.Series(random.normal(0.5, 4, len(months)), index=months)
    # Every factor counts as significant and published by 1990, so the test is
    # about timing only.
    info = pd.DataFrame({
        "theme": [f"theme{i % 4}" for i in range(len(names))],
        "significant": True,
        "known_from": 1990,
    }, index=names)

    original = rp.run_backtest(returns, market, info)
    assert original["gross"].notna().all().all()      # otherwise the comparison is empty
    changed_returns = returns.copy()
    # Turn every future return upside down and triple it: any use of the future
    # would change the earlier results.
    changed_returns.loc["2000":] = -3 * changed_returns.loc["2000":]
    changed = rp.run_backtest(changed_returns, market, info)

    # Returns earned up to 1999 come from decisions made with data up to 1998.
    pd.testing.assert_frame_equal(original["gross"].loc[:"1999"], changed["gross"].loc[:"1999"])
    # Decisions made in December 1999 (positions held in 2000) use data up to 1999 only.
    log_until_1999 = original["log"]["decision_year"] <= 1999
    pd.testing.assert_frame_equal(original["log"][log_until_1999], changed["log"][log_until_1999])
    for (strategy, year), exposure in original["exposures"].items():
        if year <= 2000:
            pd.testing.assert_series_equal(exposure, changed["exposures"][(strategy, year)])


# Zero returns after 2010 make some calculations for LATER years divide 0 by 0. Those
# years are not compared, so their warnings are expected and hidden here.
@pytest.mark.filterwarnings("ignore::RuntimeWarning")
def test_backtest_does_not_use_future_data():
    """On the real data: changing returns after 2010 must not change anything up to 2010.

    Two checks. (1) Returns earned up to 2010 stay identical. (2) The positions
    chosen in December 2010 and held during 2011 stay identical, because they may
    only use data up to 2010. Check (1) alone would miss a leak of one year: a
    December-2009 decision that peeked at 2010 would still see unchanged data.
    """
    info, r, m = rp.load_factor_info(), rp.load_factor_returns(), rp.load_market()
    original = rp.run_backtest(r, m, info)
    # Wipe out everything from 2011 on, in the factors and in the market.
    r2, m2 = r.copy(), m.copy()
    r2.loc["2011":] = 0.0
    m2.loc["2011":] = 0.0
    changed = rp.run_backtest(r2, m2, info)
    assert np.allclose(original["gross"].loc[:"2010"], changed["gross"].loc[:"2010"])
    for (strategy, year), exposure in original["exposures"].items():
        if year <= 2011:
            assert np.allclose(exposure, changed["exposures"][(strategy, year)]), (strategy, year)


# ---- Real-time themes ----------------------------------------------------------------
def test_clustering_recovers_obvious_groups():
    """Three groups of four factors, each group driven by its own common shock.

    Factors inside a group are highly correlated and groups are independent, so
    asking for 3 clusters must give back exactly the 3 groups.
    """
    random = np.random.default_rng(5)
    months = pd.date_range("2000-01-31", periods=240, freq="ME")
    columns = {}
    for group in range(3):
        shock = random.normal(0, 1, len(months))
        for member in range(4):
            # Mostly the group's shock, plus a little noise of its own.
            columns[f"g{group}_{member}"] = shock + 0.3 * random.normal(0, 1, len(months))
    labels = rp.cluster_themes(pd.DataFrame(columns, index=months), n_clusters=3)
    for group in range(3):
        members = labels[[f"g{group}_{member}" for member in range(4)]]
        assert members.nunique() == 1                 # one group, one cluster
    assert labels.nunique() == 3


def test_real_time_themes_do_not_use_future_returns():
    """With themes re-clustered each year, decisions up to 1999 ignore later returns."""
    random = np.random.default_rng(3)
    months = pd.date_range("1985-01-31", "2003-12-31", freq="ME")
    names = [f"f{i}" for i in range(36)]
    returns = pd.DataFrame(random.uniform(0.5, 1.5, len(names))
                           + random.normal(0, 3, (len(months), len(names))),
                           index=months, columns=names)
    market = pd.Series(random.normal(0.5, 4, len(months)), index=months)
    # The authors' themes are replaced by clusters, so "theme" is never used here.
    info = pd.DataFrame({"theme": "unused", "significant": True, "known_from": 1990},
                        index=names)
    original = rp.run_backtest(returns, market, info, real_time_themes=True)
    changed_returns = returns.copy()
    changed_returns.loc["2000":] = -3 * changed_returns.loc["2000":]
    changed = rp.run_backtest(changed_returns, market, info, real_time_themes=True)
    pd.testing.assert_frame_equal(original["gross"].loc[:"1999"], changed["gross"].loc[:"1999"])
    for (strategy, year), exposure in original["exposures"].items():
        if year <= 2000:
            pd.testing.assert_series_equal(exposure, changed["exposures"][(strategy, year)])


# ---- Reporting: terminal summary and dashboard (section 12) ------------------------
# These tests read the result tables saved in results/tables/ and never run the
# analysis again, so they are quick.

def raw_cell(table, row, column):
    """One cell of a saved table, exactly as written in its CSV file."""
    with open(rp.TABLE_DIR / f"{table}.csv", encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    return rows[[r[0] for r in rows].index(row)][rows[0].index(column)]


def key_numbers():
    """Numbers that the terminal and the dashboard must both show."""
    return [
        raw_cell("tab03_replication_vs_paper", "Bayesian US", "Our data to 2020"),
        raw_cell("tab03_replication_vs_paper", "Bayesian US", "Paper"),
        raw_cell("tab04_model_parameters", "tau theme (% a month)", "Our data to 2020"),
        raw_cell("tab04_model_parameters", "tau own (% a month)", "Our data to 2020"),
        raw_cell("tab06_out_of_sample_regressions", "Alpha in the original sample",
                 "average alpha afterwards"),
        raw_cell("tab09_extension_groups", "Discovered by the model", "alpha_after"),
        raw_cell("tab09_extension_groups", "Not discovered", "alpha_after"),
        f"{float(raw_cell('tab12_regions', 'Spain', 'bayesian_%')):.0f}%",
        raw_cell("tab15_strategy_performance", "Bayesian optimal", "sharpe"),
        raw_cell("tab16_sharpe_differences", "Ridge (ML) minus Equal weight", "holm_pvalue"),
    ]


class TagCollector(HTMLParser):
    """Records every tag and attribute of an HTML page, and which tags are left open."""

    def __init__(self):
        super().__init__()
        self.tags, self.open = [], []

    def handle_starttag(self, tag, attributes):
        self.tags.append((tag, dict(attributes)))
        if tag not in ("meta", "img", "br", "wbr", "link"):   # tags with no end tag
            self.open.append(tag)

    def handle_endtag(self, tag):
        assert self.open and self.open[-1] == tag, f"</{tag}> does not close the last open tag"
        self.open.pop()


def test_dashboard_is_self_contained_and_shows_headline_numbers(tmp_path):
    """One offline HTML file: no outside scripts, styles or images; all key numbers."""
    path = rp.write_dashboard(tmp_path / "dashboard.html")
    page = path.read_text(encoding="utf-8")
    assert page.startswith("<!DOCTYPE html>")

    collector = TagCollector()
    collector.feed(page)
    collector.close()
    assert collector.open == []                          # every tag was closed
    tags = [tag for tag, _ in collector.tags]
    assert "script" not in tags and "link" not in tags   # no code or style files
    # Nothing is loaded from the internet: every src/href is inside the file itself.
    for tag, attributes in collector.tags:
        for name in ("src", "href"):
            address = attributes.get(name, "")
            assert not address.startswith(("http:", "https:", "//")), (tag, address)
    assert "url(" not in page and "@import" not in page   # nothing loaded by the CSS
    # All nine figures are embedded as base64 PNG images.
    images = [attributes["src"] for tag, attributes in collector.tags if tag == "img"]
    assert len(images) == 9
    assert all(src.startswith("data:image/png;base64,") for src in images)
    for number in key_numbers():
        assert number in page, number


def test_terminal_summary_shows_key_numbers_and_fits_the_terminal():
    """The printed summary contains the key numbers and no line is too wide."""
    text = rp.terminal_summary()
    for number in key_numbers():
        assert number in text, number
    for title in ["Strategy performance", "Sharpe ratio minus equal weight", "Holm p",
                  "holding cost"]:
        assert title in text
    assert max(len(line) for line in text.splitlines()) <= rp.TERMINAL_WIDTH


def test_no_open_never_calls_the_browser(monkeypatch, tmp_path):
    """With --no-open the browser is never called; without it, it is called once."""
    calls = []
    monkeypatch.setattr(webbrowser, "open", lambda address, *a, **k: calls.append(address) or True)
    # Pretend we are not inside a test, so only the option decides.
    monkeypatch.setattr(rp, "browser_allowed", lambda: True)

    options = rp.parse_arguments(["--no-open"])
    rp.show_results(open_browser=not options.no_open, dashboard_path=tmp_path / "d.html")
    assert calls == []
    # Check the fake browser really is the one that would be used.
    options = rp.parse_arguments([])
    rp.show_results(open_browser=not options.no_open, dashboard_path=tmp_path / "d.html")
    assert len(calls) == 1 and calls[0].startswith("file://")


def test_browser_is_not_allowed_in_tests_colab_or_with_the_variable(monkeypatch):
    """Tests, Colab and REPLICATION_NO_OPEN=1 each prevent opening a browser."""
    assert not rp.browser_allowed()                     # we are inside pytest now
    # Hide pytest for a moment to check each of the other reasons on its own.
    monkeypatch.delitem(sys.modules, "pytest")
    monkeypatch.delenv("PYTEST_CURRENT_TEST", raising=False)
    monkeypatch.delenv(rp.NO_OPEN_VARIABLE, raising=False)
    assert rp.browser_allowed()
    monkeypatch.setenv(rp.NO_OPEN_VARIABLE, "1")
    assert not rp.browser_allowed()
    monkeypatch.delenv(rp.NO_OPEN_VARIABLE)
    monkeypatch.setitem(sys.modules, "google.colab", object())
    assert not rp.browser_allowed()


def test_missing_package_gives_one_friendly_line():
    """If a package is not installed, one clear line is printed instead of a traceback."""
    # Setting sys.modules["sklearn"] to None makes "import sklearn" fail as if it
    # were not installed; then run replication.py as the Run button does.
    script = ("import sys, runpy; sys.modules['sklearn'] = None; "
              f"runpy.run_path({str(rp.PROJECT_DIR / 'replication.py')!r}, run_name='__main__')")
    result = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True,
                            encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert result.returncode == 1
    assert result.stderr.strip() == ("Missing package scikit-learn "
                                     "— run: pip install -r requirements.txt")
    assert "Traceback" not in result.stdout + result.stderr


def test_missing_notebook_package_gives_one_friendly_line(monkeypatch):
    """The same for the packages that are needed only to run the notebook."""
    import importlib.util
    real_find_spec = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec",
                        lambda name, *a: None if name == "nbconvert" else real_find_spec(name, *a))
    with pytest.raises(SystemExit) as stop:
        rp.check_notebook_packages()
    assert str(stop.value) == "Missing package nbconvert — run: pip install -r requirements.txt"
