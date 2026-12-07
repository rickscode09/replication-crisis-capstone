# Learning guide

Read this next to `notebooks/01_main.ipynb`. Each step names the notebook section it belongs to.

## Step 1. What is a factor? (Section 1)

A factor is a trading rule. The "value" factor buys cheap stocks and sells expensive ones. If cheap stocks do better, it earns money whether the whole market goes up or down. Researchers have published hundreds of such rules.

The worry is simple: try enough rules on the same data and some will look good by luck. If most published factors are luck, finance has a "replication crisis".

## Step 2. What is alpha? (Section 2)

Some factors earn money just because they move with the market, and you can get that from an index fund. **Alpha** is what is left after removing market exposure. **Beta** measures that exposure.

Example: the market returns 1%, the factor's beta is 0.5 and the factor returns 0.8%. The market explains 0.5%, so 0.3% is left over.

## Step 3. Is the alpha luck? (Section 2)

A t-statistic divides alpha by its typical error. Above about 2, luck is an unlikely explanation. With 119 factors, though, a few will pass by luck alone, so corrections ask for stronger evidence.

## Step 4. The Bayesian idea (Section 3)

A friend flips a coin 10 times and gets 8 heads. You probably do not conclude it lands heads 80% of the time. You know most coins are fair, so you settle somewhere between 50% and 80%. That is **shrinkage**: combining what you saw with what you believed before.

The model does this for factors:

- Before seeing data, every alpha is believed to be zero on average (the **prior**).
- Factors of the same theme inform each other.
- The result after seeing data is the **posterior**.
- How strong the prior should be is learned from the data. That is called **empirical Bayes**.

## Step 5. A worked example by hand

Three made-up factors in two themes:

| Factor | Theme | Measured alpha |
|---|---|---|
| A | Value | 0.6 |
| B | Value | 0.2 |
| C | Momentum | 0.6 |

Assume the theme part has a spread of 0.3, the factor's own part 0.2, and the measurement error is 0.2 (independent between factors).

**The prior.** Variances are the spreads squared: 0.3² = 0.09 and 0.2² = 0.04.

- Each factor's prior variance is 0.09 + 0.04 = 0.13.
- A and B share a theme, so their prior covariance is 0.09. C shares nothing.

**Factor C (alone).** The measurement's noise variance is 0.2² = 0.04.

- Weight = 0.13 / (0.13 + 0.04) = 0.765
- Belief = 0.765 × 0.6 = **0.459**

**Factors A and B (together).** Add the noise to the variances: 0.13 + 0.04 = 0.17, with covariance 0.09. Solve

- 0.17 x + 0.09 y = 0.6
- 0.09 x + 0.17 y = 0.2

which gives x = 4.038 and y = -0.962. Then multiply by the prior:

- Belief in A = 0.13 × 4.038 + 0.09 × (-0.962) = **0.438**
- Belief in B = 0.09 × 4.038 + 0.13 × (-0.962) = **0.238**

**What to notice.** A and C measured the same 0.6, but A ends lower because its sibling B did poorly. B *rises* from 0.2 to 0.238 because its sibling A did well. The project does this with 153 factors. A test (`tests/test_replication.py`) checks these exact numbers.

## Step 6. What we found when replicating (Section 3)

The model's estimates match the paper almost exactly (0.354 and 0.210 against 0.35 and 0.21), and so does the replication rate (82.4%). With up to 100 years of US data the shrinkage is small.

## Step 7. Do factors keep working? (Section 4)

Yes, but less. Alpha roughly halves after the original sample, from 0.49% to 0.26% a month. In 2021-2025, which the paper never saw, the factors the model accepted earned 0.56% a month.

## Step 8. Spain (Section 5)

Only 22% of factors replicate with Spanish data. If the model also learns from US data, the rate jumps to 61%. But forecasts made that way were too optimistic at every date we tried. (The dates overlap, since every test runs to 2025, so they are not independent checks.) Sharing information helps only when the two markets are really alike.

Careful with one tempting argument: Spain's factors look exactly as "noisy" as other developed markets'. That is automatic, because every factor is scaled to the same 10% volatility, so its noise depends only on how many months it has. Thin Spanish portfolios show up as a smaller alpha per unit of risk instead.

## Step 9. Does it make money? (Section 6)

Ten strategies decide every December with past data only.

- **Choosing** factors: the method hardly matters. Equal weight, t-test, BY and Bayesian selection have Sharpe ratios of 0.81 to 0.84.
- **Weighting** factors: optimising helps before costs (1.17 to 1.24 against 0.84), but the gain is not statistically significant once we correct for making many comparisons.
- **Shrinkage adds little to the return.** A plain mean-variance portfolio, with each alpha measured over its full history, reaches 1.22, the same as Bayesian optimal (1.21). The first unshrunk benchmark looked weak (0.92) only because it used fewer months: those in which every factor exists.
- **But shrinkage makes the portfolio tradable.** Without it, the portfolio holds 41 to 48 dollars of factors per dollar and trades 11 times its capital a year, so small costs wipe out the gain. With it, about 9 dollars and 2 trades.
- **Ridge** is a machine-learning regression that penalises large weights. It is a close relative of the Bayesian approach, and the results tie.
- **Costs:** the shrunk portfolios still hold about twice as much as equal weight. Between 0.75% and 1% a year per dollar held, equal weight catches up, and above that it wins.

The **Sharpe ratio** is return per unit of risk. **Drawdown** is the worst fall from a peak.

## Step 10. How solid is it? (Section 7)

The main caveat: using only data from 2008 on, just 19% of factors pass the Bayesian test. Alphas have become smaller, and short samples are noisy.

Another worry is that the themes were built by the authors with the whole sample, which a 2002 investor could not have done. So we rebuild them every December from past data only, with the same method: **hierarchical clustering**, an unsupervised-learning method that repeatedly merges the two most similar groups of factors (Ward's rule) until 13 groups are left. The investment results stay the same or get slightly better (table 25).

## How the code is organised

All the code is in one file, `replication.py`, split into numbered sections. The contents are listed at the top of the file.

| Section of `replication.py` | What it does |
|---|---|
| 1. Settings | settings in one place |
| 2. Downloading the data | gets the raw data and checks it has not changed |
| 3. Loading the data | turns raw files into clean tables |
| 4. Classical tests | t-tests and multiple-testing corrections |
| 5. The Bayesian model | the Bayesian model, in five steps |
| 6. Out-of-sample tests | tests on later data |
| 7. Investment test | the investment test |
| 8. Robustness checks | regions, periods, sensitivity and Spain |
| 9. Figures and tables | figures and tables |
| 10. Results summary | collects results in one file |
| 11. Running everything | what `python replication.py` does |

**To prepare for the defense,** start with section 5. Read `fit_model` at the end of it first: it calls the five steps in order.
