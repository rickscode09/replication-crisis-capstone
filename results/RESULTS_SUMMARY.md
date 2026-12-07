# Results summary

Written automatically by `python replication.py`. Alphas are in percent per month, for factors scaled to 10% yearly volatility.

## Headline numbers

- Bayesian replication rate, US: 82.4% (paper: 82.4%); 85.7% with data to 2025.
- Alpha falls from 0.49% a month in the original samples to 0.26% afterwards.
- Factors accepted in 2020 earned 0.56% a month in 2021-2025 (t = 2.94).
- Spain: 22% replicate on Spanish data alone, against 86% in the US.
- Sharpe ratio before costs: equal weight 0.84, mean-variance without shrinkage 1.22, Bayesian optimal 1.21, ridge 1.24.
- With a holding cost of 1% a year: equal weight 0.46, mean-variance without shrinkage -2.19, Bayesian optimal 0.41, ridge 0.37.

## 1. Data

- Figure: `results/figures/fig01_factor_count.png`

**tab01_data_summary**

|  | value |
|---|---|
| factors | 153 |
| originally significant factors | 119 |
| first month | 1926-01 |
| last month | 2025-12 |
| shortest factor history (months) | 650 |
| median factor history (months) | 895 |
| median stocks in the smaller leg | 961 |

## 2. Replication

- Figure: `results/figures/fig02_replication_rates.png`

**tab02_classical_replication**

|  | Our data to 2020 | Our data to 2025 |
|---|---|---|
| Average return, all 153 factors | 56.2 | 59.5 |
| Average return, 119 factors | 62.2 | 66.4 |
| CAPM alpha | 83.2 | 84 |
| CAPM alpha, BH | 82.4 | 83.2 |
| CAPM alpha, BY | 75.6 | 77.3 |
| CAPM alpha, t > 3 | 70.6 | 75.6 |
| CAPM alpha, Bonferroni | 59.7 | 65.5 |
| CAPM alpha, Newey-West errors | 80.7 | 81.5 |

**tab03_replication_vs_paper**

|  | Paper | Our data to 2020 | Our data to 2025 |
|---|---|---|---|
| Average return (153 factors) | 55.6 | 56.2 | 59.5 |
| Average return (119 factors) | 61.3 | 62.2 | 66.4 |
| CAPM alpha | 82.4 | 83.2 | 84 |
| CAPM alpha BY-adjusted | 75.6 | 75.6 | 77.3 |
| Bayesian US | 82.4 | 82.4 | 85.7 |
| Bayesian world | 82.4 | 83.2 | - |

**tab04_model_parameters**

|  | Paper | Our data to 2020 | Our data to 2025 |
|---|---|---|---|
| tau theme (% a month) | 0.35 | 0.354 | 0.351 |
| tau own (% a month) | 0.21 | 0.21 | 0.204 |
| expected false discoveries (%) | - | 0.094 | 0.124 |

## 3. Themes

- Figure: `results/figures/fig03_shrinkage_by_theme.png`
- Figure: `results/figures/fig04_posterior_by_theme.png`

**tab05_themes**

| theme | factors | measured_alpha | posterior_alpha | replicated_% |
|---|---|---|---|---|
| Low Leverage | 4 | -0.15 | -0.1 | 0 |
| Size | 5 | 0.09 | 0.1 | 40 |
| Seasonality | 10 | 0.29 | 0.27 | 90 |
| Profitability | 10 | 0.34 | 0.3 | 80 |
| Value | 16 | 0.42 | 0.37 | 87.5 |
| Low Risk | 13 | 0.42 | 0.37 | 100 |
| Short-Term Reversal | 4 | 0.4 | 0.38 | 75 |
| Profit Growth | 7 | 0.41 | 0.39 | 71.43 |
| Momentum | 8 | 0.43 | 0.4 | 100 |
| Quality | 12 | 0.42 | 0.41 | 100 |
| Investment | 19 | 0.54 | 0.48 | 89.47 |
| Accruals | 6 | 0.52 | 0.5 | 100 |
| Debt Issuance | 5 | 0.69 | 0.65 | 100 |

## 4. After the original sample

- Figure: `results/figures/fig05_in_vs_out_of_sample.png`

**tab06_out_of_sample_regressions**

|  | average forecast | average alpha afterwards | intercept | slope | slope_se | slope_tstat | mean absolute error |
|---|---|---|---|---|---|---|---|
| Alpha in the original sample | 0.49 | 0.26 | 0.03 | 0.27 | 0.08 | 3.48 | 0.37 |
| Measured alpha at sample end | 0.46 | 0.26 | 0.02 | 0.31 | 0.09 | 3.56 | 0.34 |
| Bayesian alpha at sample end | 0.42 | 0.26 | 0.02 | 0.33 | 0.1 | 3.5 | 0.32 |

**tab07_marginal_factors**

|  | value |
|---|---|
| average return of the marginal factors (% a month) | 0.32 |
| t-statistic | 3.03 |
| CAPM alpha after removing remaining market exposure (% a month) | 0.38 |
| t-statistic of the CAPM alpha | 3.65 |
| information ratio (a year) | 0.56 |
| months | 348 |

## 5. New data 2021-2025

- Figure: `results/figures/fig06_theme_forecasts.png`

**tab08_extension_forecasts**

|  | average_forecast | average_realised | mean_absolute_error | rank_correlation |
|---|---|---|---|---|
| Measured alpha | 0.4 | 0.48 | 0.41 | 0.37 |
| Bayesian alpha | 0.37 | 0.48 | 0.43 | 0.33 |

**tab09_extension_groups**

|  | factors | alpha_before | posterior_forecast | alpha_after | tstat_after |
|---|---|---|---|---|---|
| Discovered by the model | 98 | 0.48 | 0.44 | 0.56 | 2.94 |
| Not discovered | 21 | 0.04 | 0.05 | 0.1 | 1.07 |

**tab10_theme_errors**

| theme | forecast | realised | error |
|---|---|---|---|
| Low Leverage | -0.06 | -0.87 | -0.81 |
| Size | 0.12 | -0.39 | -0.51 |
| Accruals | 0.53 | 0.03 | -0.51 |
| Short-Term Reversal | 0.41 | -0.07 | -0.48 |
| Quality | 0.43 | 0.27 | -0.16 |
| Profit Growth | 0.4 | 0.43 | 0.03 |
| Seasonality | 0.27 | 0.36 | 0.09 |
| Momentum | 0.4 | 0.5 | 0.11 |
| Low Risk | 0.38 | 0.52 | 0.14 |
| Debt Issuance | 0.66 | 0.81 | 0.15 |
| Investment | 0.47 | 0.72 | 0.25 |
| Value | 0.34 | 0.95 | 0.61 |
| Profitability | 0.27 | 0.91 | 0.64 |

## 6. Spain and other regions

- Figure: `results/figures/fig07_regions.png`

**tab11_spain_stocks**

|  | median stocks in the smaller leg |
|---|---|
| 1986-1995 | 12 |
| 1996-2005 | 31 |
| 2006-2015 | 32 |
| 2016-2025 | 41 |

**tab12_regions**

|  | months | factors | average_alpha | average_noise | classical_% | BY_adjusted_% | bayesian_% | tau_theme | tau_own | bayesian_joint_% |
|---|---|---|---|---|---|---|---|---|---|---|
| US | 1200 | 119 | 0.4 | 0.09 | 84.03 | 77.31 | 85.71 | 0.35 | 0.2 | 81.51 |
| Developed ex US | 480 | 119 | 0.34 | 0.14 | 67.23 | 41.18 | 66.39 | 0.27 | 0.19 | 78.99 |
| Emerging | 454 | 119 | 0.34 | 0.15 | 59.66 | 37.82 | 59.66 | 0.3 | 0.23 | 78.99 |
| World | 1200 | 119 | 0.43 | 0.09 | 83.19 | 76.47 | 84.03 | 0.38 | 0.23 | - |
| Spain | 480 | 119 | 0.15 | 0.14 | 30.25 | 5.88 | 21.85 | 0.13 | 0.13 | 60.5 |

**tab13_spain_forecasts**

|  | average_forecast | average_realised | mean_absolute_error | rank_correlation | mean_absolute_error_past_scaling |
|---|---|---|---|---|---|
| Data up to 2000: Measured alpha (no model) | 0.1 | 0.19 | 0.3 | 0.22 | 0.27 |
| Data up to 2000: Bayesian, own data only | 0.02 | 0.19 | 0.23 | 0.29 | 0.18 |
| Data up to 2000: Bayesian, own + US data | 0.31 | 0.19 | 0.25 | 0.05 | 0.23 |
| Data up to 2005: Measured alpha (no model) | 0.22 | 0.12 | 0.3 | 0.17 | 0.27 |
| Data up to 2005: Bayesian, own data only | 0.08 | 0.12 | 0.22 | 0.23 | 0.17 |
| Data up to 2005: Bayesian, own + US data | 0.35 | 0.12 | 0.31 | 0.07 | 0.28 |
| Data up to 2010: Measured alpha (no model) | 0.21 | 0.1 | 0.26 | 0.38 | 0.23 |
| Data up to 2010: Bayesian, own data only | 0.11 | 0.1 | 0.22 | 0.36 | 0.17 |
| Data up to 2010: Bayesian, own + US data | 0.32 | 0.1 | 0.31 | 0.25 | 0.28 |
| Data up to 2015: Measured alpha (no model) | 0.19 | 0.04 | 0.3 | 0.27 | 0.27 |
| Data up to 2015: Bayesian, own data only | 0.13 | 0.04 | 0.24 | 0.31 | 0.21 |
| Data up to 2015: Bayesian, own + US data | 0.31 | 0.04 | 0.34 | 0.26 | 0.31 |

**tab13b_spain_robustness**

|  | first_month | factors | bayesian_% | error_own_data | error_own_plus_US | dates_own_data_wins |
|---|---|---|---|---|---|---|
| Main analysis (5 stocks per leg) | 1986-01 | 119 | 21.849 | 0.227 | 0.304 | 4 of 4 |
| Starting in 1995 | 1995-01 | 119 | 18.487 | 0.243 | 0.314 | 3 of 4 |
| At least 20 stocks per leg | 1989-02 | 113 | 19.469 | 0.245 | 0.312 | 4 of 4 |

## 7. Investment test

- Figure: `results/figures/fig08_strategy_growth.png`
- Figure: `results/figures/fig09_cost_sensitivity.png`

**tab14_backtest_log**

| decision_year | known_factors | classical_selected | by_selected | bayesian_selected | complete_months | median_factor_months | ridge_penalty | tau_theme | tau_own |
|---|---|---|---|---|---|---|---|---|---|
| 2001 | 31 | 23 | 20 | 23 | 446 | 614 | 10 | 0.4 | 0.19 |
| 2002 | 33 | 24 | 21 | 24 | 458 | 626 | 3.16 | 0.39 | 0.21 |
| 2003 | 35 | 26 | 23 | 26 | 470 | 638 | 3.16 | 0.4 | 0.22 |
| 2004 | 42 | 32 | 29 | 32 | 482 | 650 | 3.16 | 0.45 | 0.22 |
| 2005 | 53 | 40 | 36 | 39 | 494 | 661 | 3.16 | 0.46 | 0.23 |
| 2006 | 65 | 52 | 47 | 50 | 422 | 668 | 10 | 0.45 | 0.22 |
| 2007 | 69 | 53 | 51 | 53 | 434 | 680 | 3.16 | 0.43 | 0.21 |
| 2008 | 85 | 70 | 64 | 71 | 446 | 698 | 3.16 | 0.42 | 0.19 |
| 2009 | 86 | 68 | 62 | 70 | 458 | 710 | 3.16 | 0.41 | 0.19 |
| 2010 | 87 | 70 | 62 | 71 | 470 | 722 | 3.16 | 0.4 | 0.19 |
| 2011 | 96 | 80 | 69 | 79 | 482 | 734 | 3.16 | 0.41 | 0.2 |
| 2012 | 98 | 81 | 71 | 80 | 494 | 746 | 3.16 | 0.41 | 0.19 |
| 2013 | 99 | 82 | 74 | 82 | 506 | 758 | 3.16 | 0.41 | 0.19 |
| 2014 | 101 | 84 | 76 | 84 | 518 | 770 | 10 | 0.41 | 0.19 |
| 2015 | 103 | 86 | 78 | 85 | 530 | 782 | 10 | 0.4 | 0.19 |
| 2016 | 109 | 90 | 82 | 91 | 542 | 794 | 10 | 0.41 | 0.19 |
| 2017 | 111 | 93 | 84 | 93 | 554 | 806 | 10 | 0.41 | 0.19 |
| 2018 | 115 | 97 | 89 | 97 | 566 | 818 | 10 | 0.41 | 0.19 |
| 2019 | 117 | 99 | 92 | 99 | 578 | 830 | 10 | 0.41 | 0.19 |
| 2020 | 119 | 99 | 91 | 100 | 590 | 842 | 10 | 0.4 | 0.19 |
| 2021 | 119 | 99 | 92 | 99 | 602 | 854 | 10 | 0.4 | 0.18 |
| 2022 | 119 | 101 | 92 | 102 | 614 | 866 | 10 | 0.4 | 0.18 |
| 2023 | 119 | 100 | 94 | 102 | 626 | 878 | 10 | 0.4 | 0.18 |
| 2024 | 119 | 100 | 92 | 102 | 638 | 890 | 10 | 0.4 | 0.18 |

**tab15_strategy_performance**

|  | return_% | volatility_% | sharpe | max_drawdown_% | calmar | hit_rate_% | turnover_per_year | exposure | breakeven_bps | breakeven_holding_cost_% |
|---|---|---|---|---|---|---|---|---|---|---|
| Equal weight | 9.62 | 11.41 | 0.84 | -35.07 | 0.27 | 66.67 | 0.81 | 4.41 | 1192.19 | 2.18 |
| Classical t-test | 9.27 | 11.46 | 0.81 | -34.63 | 0.27 | 65.28 | 0.71 | 3.55 | 1310.85 | 2.61 |
| BY selection | 9.35 | 11.4 | 0.82 | -34.09 | 0.27 | 66.32 | 0.69 | 3.47 | 1354.01 | 2.7 |
| Bayesian selection | 9.45 | 11.37 | 0.83 | -33.68 | 0.28 | 65.62 | 0.73 | 3.64 | 1285.46 | 2.59 |
| Optimal, no shrinkage | 12.39 | 13.52 | 0.92 | -37.19 | 0.33 | 62.5 | 11.27 | 41.03 | 109.93 | 0.3 |
| Mean-variance, sample cov | 15.96 | 13.11 | 1.22 | -23.83 | 0.67 | 65.28 | 11.39 | 46.71 | 140.09 | 0.34 |
| Mean-variance, theme cov | 13.14 | 11.01 | 1.19 | -21.55 | 0.61 | 67.36 | 1.92 | 8.79 | 685.91 | 1.49 |
| Mean-variance, sample cov, posterior alphas | 15.59 | 13.36 | 1.17 | -27.53 | 0.57 | 64.24 | 11.63 | 48.02 | 134.11 | 0.32 |
| Bayesian optimal | 13.28 | 11.01 | 1.21 | -19.96 | 0.67 | 68.4 | 1.95 | 8.76 | 681.22 | 1.52 |
| Ridge (ML) | 13.41 | 10.77 | 1.24 | -24.31 | 0.55 | 65.62 | 2.5 | 9.37 | 535.97 | 1.43 |
| US stock market | 9.02 | 15.52 | 0.58 | -52.52 | 0.17 | 63.54 | - | - | - | - |

**tab16_sharpe_differences**

|  | difference | low_95 | high_95 | pvalue | family | holm_pvalue |
|---|---|---|---|---|---|---|
| Classical t-test minus Equal weight | -0.034 | -0.125 | 0.051 | 0.528 | against equal weight | 1 |
| BY selection minus Equal weight | -0.023 | -0.124 | 0.072 | 0.739 | against equal weight | 1 |
| Bayesian selection minus Equal weight | -0.012 | -0.109 | 0.077 | 0.88 | against equal weight | 1 |
| Optimal, no shrinkage minus Equal weight | 0.074 | -0.345 | 0.49 | 0.714 | against equal weight | 1 |
| Mean-variance, sample cov minus Equal weight | 0.375 | -0.165 | 0.867 | 0.164 | against equal weight | 1 |
| Mean-variance, theme cov minus Equal weight | 0.35 | -0.127 | 0.828 | 0.147 | against equal weight | 1 |
| Mean-variance, sample cov, posterior alphas minus Equal weight | 0.324 | -0.259 | 0.855 | 0.266 | against equal weight | 1 |
| Bayesian optimal minus Equal weight | 0.364 | -0.108 | 0.842 | 0.126 | against equal weight | 1 |
| Ridge (ML) minus Equal weight | 0.402 | 0.077 | 0.709 | 0.015 | against equal weight | 0.137 |
| Bayesian selection minus Classical t-test | 0.022 | 0.004 | 0.044 | 0.011 | diagnostic | 0.076 |
| Bayesian selection minus BY selection | 0.011 | -0.029 | 0.049 | 0.593 | diagnostic | 1 |
| Mean-variance, sample cov minus Optimal, no shrinkage | 0.301 | -0.026 | 0.628 | 0.068 | diagnostic | 0.41 |
| Bayesian optimal minus Mean-variance, sample cov | -0.011 | -0.405 | 0.381 | 0.921 | diagnostic | 1 |
| Bayesian optimal minus Optimal, no shrinkage | 0.29 | -0.133 | 0.674 | 0.169 | diagnostic | 0.844 |
| Mean-variance, theme cov minus Mean-variance, sample cov | -0.024 | -0.423 | 0.373 | 0.87 | diagnostic | 1 |
| Ridge (ML) minus Bayesian optimal | 0.039 | -0.24 | 0.308 | 0.762 | diagnostic | 1 |

**tab17_rebalancing_costs**

|  | 0 bps | 10 bps | 25 bps | 50 bps |
|---|---|---|---|---|
| Equal weight | 0.84 | 0.83 | 0.82 | 0.8 |
| Classical t-test | 0.81 | 0.8 | 0.79 | 0.77 |
| BY selection | 0.82 | 0.81 | 0.8 | 0.79 |
| Bayesian selection | 0.83 | 0.82 | 0.81 | 0.79 |
| Optimal, no shrinkage | 0.92 | 0.83 | 0.68 | 0.45 |
| Mean-variance, sample cov | 1.22 | 1.11 | 0.95 | 0.68 |
| Mean-variance, theme cov | 1.19 | 1.18 | 1.15 | 1.1 |
| Mean-variance, sample cov, posterior alphas | 1.17 | 1.07 | 0.91 | 0.64 |
| Bayesian optimal | 1.21 | 1.19 | 1.16 | 1.11 |
| Ridge (ML) | 1.24 | 1.22 | 1.18 | 1.11 |

**tab18_holding_costs**

| cost_%_a_year | Equal weight | Classical t-test | BY selection | Bayesian selection | Optimal, no shrinkage | Mean-variance, sample cov | Mean-variance, theme cov | Mean-variance, sample cov, posterior alphas | Bayesian optimal | Ridge (ML) |
|---|---|---|---|---|---|---|---|---|---|---|
| 0.0 | 0.84 | 0.81 | 0.82 | 0.83 | 0.92 | 1.22 | 1.19 | 1.17 | 1.21 | 1.24 |
| 0.25 | 0.75 | 0.73 | 0.74 | 0.75 | 0.16 | 0.33 | 0.99 | 0.27 | 1.01 | 1.03 |
| 0.5 | 0.65 | 0.65 | 0.67 | 0.67 | -0.59 | -0.56 | 0.79 | -0.62 | 0.81 | 0.81 |
| 0.75 | 0.55 | 0.58 | 0.59 | 0.59 | -1.3 | -1.4 | 0.59 | -1.47 | 0.61 | 0.59 |
| 1.0 | 0.46 | 0.5 | 0.52 | 0.51 | -1.97 | -2.19 | 0.39 | -2.27 | 0.41 | 0.37 |
| 1.25 | 0.36 | 0.42 | 0.44 | 0.43 | -2.59 | -2.91 | 0.19 | -2.99 | 0.21 | 0.16 |
| 1.5 | 0.26 | 0.34 | 0.36 | 0.35 | -3.15 | -3.56 | 0 | -3.64 | 0.01 | -0.06 |

**tab24_weighting_decomposition**

|  | what changes | sharpe | exposure | turnover_per_year | sharpe_25bps_rebalancing | sharpe_1%_holding_cost |
|---|---|---|---|---|---|---|
| Optimal, no shrinkage | starting point: alphas and covariance from complete months only | 0.92 | 41.03 | 11.27 | 0.68 | -1.97 |
| Mean-variance, sample cov | alphas from each factor's full history | 1.22 | 46.71 | 11.39 | 0.95 | -2.19 |
| Mean-variance, theme cov | theme-averaged instead of sample covariance | 1.19 | 8.79 | 1.92 | 1.15 | 0.39 |
| Bayesian optimal | Bayesian (shrunk) alphas and their uncertainty | 1.21 | 8.76 | 1.95 | 1.16 | 0.41 |
| Mean-variance, sample cov, posterior alphas | (side step) sample covariance with Bayesian alphas | 1.17 | 48.02 | 11.63 | 0.91 | -2.27 |
| Ridge (ML) | (comparison) ridge penalty on the weights | 1.24 | 9.37 | 2.5 | 1.18 | 0.37 |
| Equal weight | (comparison) no optimisation at all | 0.84 | 4.41 | 0.81 | 0.82 | 0.46 |

## 8. Robustness


**tab19_periods_and_weighting**

|  | months | factors | average_alpha | average_noise | classical_% | BY_adjusted_% | bayesian_% | tau_theme | tau_own |
|---|---|---|---|---|---|---|---|---|---|
| 1926-1999 | 888 | 119 | 0.47 | 0.11 | 78.15 | 63.03 | 77.31 | 0.44 | 0.29 |
| 2000-2025 | 312 | 119 | 0.33 | 0.16 | 58.82 | 25.21 | 36.97 | 0.18 | 0.14 |
| 1926-2007 | 984 | 119 | 0.45 | 0.11 | 80.67 | 73.95 | 81.51 | 0.4 | 0.24 |
| 2008-2025 | 216 | 119 | 0.26 | 0.2 | 31.93 | 0 | 19.33 | 0.12 | 0.18 |
| Equal-weighted factors, 1926-2025 | 1200 | 119 | 0.57 | 0.09 | 89.08 | 78.15 | 88.24 | 0.52 | 0.31 |

**tab20_prior_sensitivity**

|  | tau_theme | tau_own | bayesian_% | average_posterior_alpha |
|---|---|---|---|---|
| 0.5 x estimated taus | 0.175 | 0.102 | 86.555 | 0.284 |
| 1.0 x estimated taus | 0.351 | 0.204 | 85.714 | 0.33 |
| 2.0 x estimated taus | 0.702 | 0.409 | 85.714 | 0.346 |

**tab21_strategy_periods**

|  | 2002-2008 | 2009-2020 | 2021-2025 | full period, looser rule |
|---|---|---|---|---|
| Equal weight | 0.41 | 0.83 | 1.29 | 0.91 |
| Classical t-test | 0.25 | 0.85 | 1.28 | 0.86 |
| BY selection | 0.26 | 0.85 | 1.32 | 0.86 |
| Bayesian selection | 0.27 | 0.88 | 1.3 | 0.89 |
| Optimal, no shrinkage | 0.87 | 0.77 | 1.32 | 0.86 |
| Mean-variance, sample cov | 1.13 | 1.04 | 1.79 | 0.97 |
| Mean-variance, theme cov | 1.1 | 1.22 | 1.25 | 1.18 |
| Mean-variance, sample cov, posterior alphas | 1.2 | 1 | 1.63 | 0.97 |
| Bayesian optimal | 1.15 | 1.22 | 1.26 | 1.2 |
| Ridge (ML) | 0.85 | 1.32 | 1.54 | 1.29 |

**tab22_largest_errors**

| factor | theme | forecast_2020 | realised_2021_2025 | error | shrinkage |
|---|---|---|---|---|---|
| age | Low Leverage | -0.11 | -1.28 | -1.17 | -0.04 |
| corr_1260d | Seasonality | 0.3 | -0.62 | -0.91 | 0.02 |
| oaccruals_at | Accruals | 0.68 | -0.12 | -0.81 | 0.04 |
| z_score | Low Leverage | 0.03 | -0.75 | -0.79 | -0.04 |
| ret_1_0 | Short-Term Reversal | 0.35 | -0.41 | -0.76 | 0.01 |
| ocf_me | Value | 0.43 | 1.25 | 0.81 | 0.05 |
| o_score | Profitability | 0.25 | 1.14 | 0.89 | 0.04 |
| dolvol_var_126d | Profitability | -0.08 | 0.83 | 0.91 | 0.01 |
| turnover_var_126d | Profitability | -0.12 | 0.88 | 1 | 0 |
| dbnetis_at | Seasonality | 0.37 | 1.44 | 1.06 | 0.04 |

**tab23_most_shrunk**

| factor | theme | forecast_2020 | realised_2021_2025 | error | shrinkage |
|---|---|---|---|---|---|
| noa_gr1a | Investment | 0.84 | 1.2 | 0.36 | 0.08 |
| ocf_at | Profitability | 0.69 | 1.3 | 0.61 | 0.08 |
| nncoa_gr1a | Investment | 0.74 | 1.29 | 0.55 | 0.08 |
| inv_gr1 | Investment | 0.72 | 0.53 | -0.19 | 0.07 |
| ncoa_gr1a | Investment | 0.72 | 1.08 | 0.35 | 0.07 |
| mispricing_mgmt | Investment | 0.72 | 1.18 | 0.47 | 0.07 |
| noa_at | Debt Issuance | 0.81 | 0.29 | -0.52 | 0.07 |
| netis_at | Value | 0.46 | 1.22 | 0.76 | 0.07 |

**tab25_real_time_themes**

|  | sharpe_authors_themes | sharpe_real_time_themes | exposure_authors_themes | exposure_real_time_themes | turnover_authors_themes | turnover_real_time_themes | sharpe_1%_cost_authors_themes | sharpe_1%_cost_real_time_themes |
|---|---|---|---|---|---|---|---|---|
| Bayesian selection | 0.83 | 0.82 | 3.64 | 3.62 | 0.73 | 0.76 | 0.51 | 0.5 |
| Mean-variance, theme cov | 1.19 | 1.23 | 8.79 | 8.97 | 1.92 | 3.04 | 0.39 | 0.43 |
| Mean-variance, sample cov, posterior alphas | 1.17 | 1.15 | 48.02 | 48.31 | 11.63 | 12.52 | -2.27 | -2.29 |
| Bayesian optimal | 1.21 | 1.25 | 8.76 | 8.96 | 1.95 | 3.02 | 0.41 | 0.45 |
| Ridge (ML) | 1.24 | 1.24 | 9.37 | 9.37 | 2.5 | 2.5 | 0.37 | 0.37 |

**tab26_theme_agreement**

|  | adjusted_rand_index |
|---|---|
| full sample to 2020 | 0.71 |
| full sample to 2020, distance 1 - correlation | 0.66 |
| full sample to 2025 | 0.78 |
| full sample to 2025, distance 1 - correlation | 0.64 |
| real time, lowest year | 0.61 |
| real time, average over years | 0.72 |
| real time, highest year | 0.85 |
