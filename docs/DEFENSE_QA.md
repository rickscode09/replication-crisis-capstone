# Defense questions and answers

All numbers come from `results/RESULTS_SUMMARY.md`.

## The project

**1. What did you do, in one minute?**
I replicated a paper asking whether published stock-market factors are real. I got the same answer: 82.4% of US factors hold up. I then tested them on newer data, on Spain, and in an investment strategy. Factors kept working, and Spain showed the method's limits. For an investor, no method significantly beats equal weight: optimised weights earn more before costs, but the gain does not come from shrinking the alphas and is not significant. What shrinkage buys is tradability, about 9 dollars of positions per dollar instead of 41 to 48, and that decides whether an optimised portfolio survives trading costs.

**2. Why does this matter to an investor?**
An investor can choose among more than 100 published factors. Trusting false ones loses money, and rejecting true ones gives up returns. I measure both with the returns of real-time portfolios.

**3. What is new compared with the paper?**
Five things: data for 2021-2025, a test on Spain alone, a comparison with machine learning in a real-time strategy (including a step-by-step breakdown of where the gain from optimised weights comes from), an analysis of trading costs, and themes rebuilt every year from past data with hierarchical clustering.

**4. Where is the AI in this project?**
The hierarchical model learns its own prior from the data. Ridge regression is supervised learning with a penalty tuned by time-series cross-validation (with a one-month gap between training and validation months). Both are regularisation, which is the main defence against overfitting in machine learning. There is also unsupervised learning: in a robustness check I rebuild the paper's 13 themes every December with hierarchical clustering (Ward's method) on past returns only.

## The method

**5. Why a Bayesian model and not just t-tests?**
A t-test judges each factor alone. The Bayesian model uses the fact that similar factors inform each other, and it handles multiple testing through its sceptical prior. In the US the two give similar answers, because the samples are long.

**6. Where does the prior come from? Isn't it subjective?**
The prior mean is zero, which is the CAPM and is conservative. The prior spread is estimated from the data by maximum likelihood. Halving or doubling it changes the replication rate by less than one point.

**7. What is shrinkage?**
Pulling a noisy estimate towards a sensible starting point. The noisier the estimate, the stronger the pull. Here alphas are pulled towards zero and towards the average of their theme.

**8. Why do you use the bootstrap?**
To measure how uncertain the alphas are and how their errors move together. I redraw whole months, so the relationships between factors are kept. It also deals naturally with factors that start in different years.

**9. Why average the correlations within themes?**
There are 153 factors and over 11,000 correlations, too many to estimate reliably. Averaging within pairs of themes leaves fewer than 100 numbers. This is the paper's approach.

**10. Why CAPM alpha and not Fama-French alpha?**
Fama-French already contains value, size, profitability and investment, which are factors I want to test. The CAPM only removes market risk. The cost is that a factor may look new while overlapping with others.

**11. What is the link between ridge and Bayes?**
Ridge adds a penalty on squared weights. That gives the same solution as assuming beforehand that weights are normally distributed around zero. So it is no surprise that their Sharpe ratios are almost equal, 1.24 and 1.21, and that both hold about 9 dollars of factors per dollar.

**12. Why not a neural network or random forest?**
There are only a few hundred monthly observations and very noisy returns, so flexible models would overfit easily. Ridge fits the size of the data and can be explained. I did not test more complex models, so I cannot say how they would do.

## Data and look-ahead bias

**13. How do you avoid look-ahead bias?**
Each December I re-estimate everything with past data only, and I use a factor only after its paper was published. The remaining issue is the themes, which the authors built from the full sample. Ridge does not use themes, and it performs just as well. Replacing the theme-averaged covariance by the sample covariance changes the Sharpe ratio by only 0.02 (1.19 against 1.22); what the themes do change is leverage, 9 dollars against 47. That matters after costs, so the full-sample labels could have flattered the after-cost result. I checked it twice: ridge reaches 9.4 dollars without any themes, and when I rebuild the themes every December from past data only, with the paper's clustering method, Bayesian optimal still holds 9.0 dollars and its Sharpe ratio at a 1% holding cost is 0.45, against 0.41 with the authors' themes. Separately, the yearly fits in section 4 learn the prior from factors not yet published at that date. I refitted three years with published factors only: the taus change, but the Bayesian alphas hardly do.

**14. How do you handle missing data?**
I leave missing months empty and never fill them in. The bootstrap gives factors with short histories more uncertainty. The ridge regression and the sample covariance use only months in which all their factors exist. That matters: "Optimal, no shrinkage" estimated its alphas from those months too (590 at the end of 2020, against a median of 842 per factor), and that is why it looked weak.

**15. Is there survivorship bias?**
The database includes companies that were later delisted, with their delisting returns. Outside the US, a return of -30% is assumed for bad delistings. There is another form: only published factors are in the sample, and I did not correct for unpublished ones.

**16. Are returns stationary?**
Not fully: average alpha was 0.45% before 2008 and 0.26% after. I scale factors to the same volatility, re-estimate every year and report sub-periods. The model itself still assumes a constant alpha, which is a limitation.

## The results

**17. How close is your replication?**
The prior parameters are 0.354 and 0.210, against 0.35 and 0.21. The Bayesian replication rate is 82.4% in both. The slope of later on earlier alpha is 0.27, against 0.26.

**18. So is there a replication crisis?**
Not in the US over the full history. Even the strictest correction leaves about 60% of factors. But alphas roughly halve after the original sample, and recent data alone would support far fewer factors.

**19. Why do alphas fall after publication?**
Three reasons: some luck in the original result, investors trading on it, and some data mining. Shrinkage predicts a slope of about 0.9 and we find 0.27, so luck alone is not enough. I cannot separate the other two.

**20. What did you learn from Spain?**
Only 22% of factors replicate, because average alpha is less than half that of other developed markets (0.15% against 0.34% a month). I do not argue that Spanish data are "as clean" because their noise looks the same: every factor is scaled to 10% volatility, so its noise depends almost only on its number of months. Thin portfolios show up as a lower return per unit of risk instead. Adding US data raises the rate to 61%, but its forecasts were too high at all four test dates. Those dates overlap, because every test window runs to 2025, so they are not four independent checks. The result also holds when starting in 1995 or requiring 20 stocks per leg. The lesson is to check borrowed information before trusting it.

**21. Does the Bayesian method make more money?**
Not for choosing factors: Bayesian selection has 0.83, against 0.82 for BY, 0.81 for t-tests and 0.84 for equal weight. Bayesian optimal weights reach 1.21 against 0.84, but that gap could be luck (95% interval -0.11 to 0.84), and none of the gains over equal weight survives the Holm correction for testing nine methods against it (the closest, ridge, has p = 0.015 on its own and 0.14 after Holm). The gain also does not come from the Bayesian part: a plain mean-variance portfolio with alphas from full histories gets 1.22. What the Bayesian model adds is smaller positions: about 9 dollars per dollar instead of 47.

**22. What about transaction costs?**
Rebalancing costs little for the shrunk portfolios, but at 25 basis points per trade the unshrunk mean-variance portfolio drops from 1.22 to 0.95. Trading inside factors is not observed, so I ask what would happen at different costs. Between 0.75% and 1% a year per dollar held, equal weight catches up with the shrunk optimised portfolios, and above that it wins.

**23. Isn't the leverage unrealistic?**
It is high: about 4 dollars of factors per dollar of capital for equal weight, and about 9 for the shrunk optimised portfolios. Factors offset each other, so reaching 10% volatility takes large positions. Without shrinkage of the covariance or the weights it is 41 to 48, which is impossible in practice. Shrinking only the alphas does not help (48). This is the main practical benefit of shrinkage in this project.

## Limitations

**24. Didn't you add strategies after seeing the results?**
Yes, and I say so. "Optimal, no shrinkage" was added after the first run, and four more (BY selection and three mean-variance portfolios) after an external review pointed out that the unshrunk benchmark used fewer months. I present those four as diagnostics, not as candidates: each changes one ingredient to explain where the gain comes from. They overturned my own earlier claim that shrinkage drives the gain. Nothing was dropped or re-tuned. Because there are now many comparisons, the Sharpe tests use a Holm correction.

**25. What is the biggest weakness?**
Trading costs inside factors are unknown, and they could reverse the investment conclusion. Next comes the short new sample of five years. The full-sample themes were a concern, but rebuilding them in real time did not weaken the results. The real-time themes are my reconstruction of the authors' method, not their exact groups.

**26. What would you do next?**
Estimate real trading costs per factor, let alphas change over time, and use the real-time themes in every part of the analysis, not only the investment test. I would also test more small markets to see whether Spain is typical.
