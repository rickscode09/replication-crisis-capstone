# Paper notes

Jensen, Kelly and Pedersen (2023), "Is There a Replication Crisis in Finance?", *Journal of Finance* 78(5). Page numbers are the ones printed on the pages of the PDF (1 to 54). "Authors' code" is the GitHub repository `bkelly-lab/ReplicationCrisis`.

## 1. What counts as a replication

- **Classical:** the factor's CAPM alpha is positive and significant at 5% with a two-sided test (p. 25 and Fig. 4).
- **Bayesian:** the posterior mean is more than 1.96 posterior standard deviations above zero. Equivalently, the probability that the true alpha is not positive is below 2.5% (eq. 26 and 27, p. 18-19).
- **Rate:** replicated factors divided by the 119 factors that were significant in their original papers. The other 34 factors are excluded, because there is no claim to replicate (p. 3 and p. 25).

## 2. How the factors are built

- Stocks are sorted into three groups within each country, with cut-offs based on non-micro stocks (p. 23).
- Weights are "capped value weights": company size, capped at the NYSE 80th percentile (p. 23).
- The factor buys one end and sells the other, in the direction the original paper recommended (p. 23).
- Holding period is one month. Each leg needs 5 stocks and each factor 60 months (p. 23).
- 153 factors, 93 countries, 13 themes (p. 22-24).

## 3. The hierarchical Bayesian model

- **Alpha:** alpha_i = alpha_0 + c_j + s_n + w_i: overall, theme, signal and own part (eq. 21, p. 15).
- **Prior mean:** alpha_0 is fixed at zero and *not* estimated, to be conservative (p. 15-16).
- **Prior spread:** c, s and w are normal with standard deviations tau_c, tau_s and tau_w. With one region the signal layer is dropped (p. 16).
- **Estimating the taus:** maximum likelihood, using alpha-hat ~ N(0, Omega + Sigma/T) (p. 18 and p. 50).
- **Rescaling:** every factor is scaled to 10% yearly idiosyncratic volatility first (p. 23 and p. 51).
- **Noise covariance:** 10,000 bootstrap samples of whole months. Correlations are then averaged within pairs of themes ("block equicorrelation", p. 51).
- **Posterior:** Proposition 4, eq. 24 and 25 (p. 16).

## 4. In-sample and out-of-sample

In-sample is the period studied in the original paper. Out-of-sample is before it, after it, or both (Fig. 8, p. 32). We replicate the "after" version (Panel B). Both periods need at least 60 months.

## 5. Simplifications and differences

| What | Paper | Here | Why |
|---|---|---|---|
| Data vintage | 2021 version, ending in 2020 | 2026 version, cut at 2020 for the comparison | the old version is not public |
| Classical standard errors | bootstrap | ordinary regression | standard, and nearly identical |
| World market before 1985 | all available countries | US market | the public file starts in 1985 |
| Yearly re-estimation | 1,000 bootstrap samples (authors' code) | same | - |
| Marginal-factor test (Fig. 2) | 1990-2020, all months | months in which such factors exist (348) | some years have none |
| Marginal-factor test: units | factors scaled to 10% volatility (p. 23, "We scale all factors") | each year's returns hedged and scaled with the betas and scales estimated up to the previous December; CAPM alpha also reported | keeps the comparison with the paper's 0.35% (t = 5.1, p. 36) like for like |
| Marginal-factor test: when a factor enters | after its original sample ends (Fig. 2 caption, p. 8) | same | the test asks whether factors work on data their discoverers never used. The investment test asks what an investor could have done, so it waits for publication |
| Return correlation in the Bayesian optimal portfolio | correlation of returns | block-averaged correlation of the bootstrap alphas | a measured alpha is the average of the monthly returns, so the two correlations are the same with equal histories and close otherwise. It also keeps the portfolio consistent with the model, including the averaging by theme that removes noise (notebook section 6, "Two choices explained") |
| Themes | hierarchical clustering, Ward linkage, distance 1 - correlation of CAPM-residual returns, 13 clusters (p. 24) | the authors' published labels for all main results. Robustness check: re-clustered every December from past data, Ward on sqrt(2(1 - correlation)) | Ward is only well defined for Euclidean distances (SciPy documentation; Murtagh and Legendre 2014, the paper's own reference); sqrt(2(1 - correlation)) is Euclidean and ranks pairs the same way. It matches the authors' themes better on the full sample (table 26) |
| Not replicated | size groups, simulations (Fig. 3), unobserved factors (Fig. 10), tangency portfolio (Fig. 13-14) | left out | time; not needed for our question |

## 6. Where the original build plan and the paper differed

The paper was followed in each case.

- The plan listed Bonferroni and Benjamini-Hochberg. The paper's correction is **Benjamini-Yekutieli**. All are reported; BY is the one compared with the paper.
- The plan suggested Newey-West errors. The paper does not use them, so they are only a robustness check.
- The plan expected the replication rate to "collapse" under multiple testing. It falls, but not that far.

## 7. Two details worth knowing for the defense

- **Table I, three-region row.** The paper prints tau_w = 0.19 and tau_s = 0.10. We obtain the same three values; the labels for two of them appear swapped (ours: 0.18 for the signal part, 0.10 for the own part). The authors' table code renames the columns in a way that suits the one-region rows but not this one. It does not affect any result.
- **GLS weights in Fig. 8.** The text says the weights use Sigma/T, while the authors' code uses the posterior covariance. We follow the text and get a slope of 0.27 (paper: 0.26).
