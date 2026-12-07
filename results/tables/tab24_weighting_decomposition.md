|  | what changes | sharpe | exposure | turnover_per_year | sharpe_25bps_rebalancing | sharpe_1%_holding_cost |
|---|---|---|---|---|---|---|
| Optimal, no shrinkage | starting point: alphas and covariance from complete months only | 0.92 | 41.03 | 11.27 | 0.68 | -1.97 |
| Mean-variance, sample cov | alphas from each factor's full history | 1.22 | 46.71 | 11.39 | 0.95 | -2.19 |
| Mean-variance, theme cov | theme-averaged instead of sample covariance | 1.19 | 8.79 | 1.92 | 1.15 | 0.39 |
| Bayesian optimal | Bayesian (shrunk) alphas and their uncertainty | 1.21 | 8.76 | 1.95 | 1.16 | 0.41 |
| Mean-variance, sample cov, posterior alphas | (side step) sample covariance with Bayesian alphas | 1.17 | 48.02 | 11.63 | 0.91 | -2.27 |
| Ridge (ML) | (comparison) ridge penalty on the weights | 1.24 | 9.37 | 2.5 | 1.18 | 0.37 |
| Equal weight | (comparison) no optimisation at all | 0.84 | 4.41 | 0.81 | 0.82 | 0.46 |
