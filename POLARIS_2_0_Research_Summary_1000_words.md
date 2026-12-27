# POLARIS 2.0 — Research Summary

**Policy-Oriented Language Analysis and Regime-Informed Securities Modelling**  
**Approximate length: 1,000 words**

## Research question and motivation

POLARIS 2.0 investigates whether the language of Federal Open Market Committee (FOMC) communications contains useful information for forecasting daily changes in U.S. Treasury yields beyond information already available from market and macroeconomic variables. Treasury yields reflect expectations about monetary policy, inflation, economic activity, and interest-rate risk. FOMC statements can influence those expectations by communicating policy decisions and the Federal Reserve’s assessment of economic conditions. Their wording may therefore contain predictive information that is not fully captured by numerical market indicators.

The project treats this as a forecasting question rather than a causal identification exercise. A relationship between statement language and subsequent yield changes does not establish that the language caused those changes. FOMC communications are endogenous to the economic environment and may describe information that market participants already partly anticipate.

## Data and empirical design

The study uses daily U.S. Treasury constant-maturity yields for four maturities: 2-year (DGS2), 5-year (DGS5), 10-year (DGS10), and 30-year (DGS30). The broader historical panel begins on January 3, 1994. The prediction target is the next available trading-day change in each yield series. Market and macroeconomic predictors are combined with engineered FOMC communication features and text-derived representations.

The communication corpus was reconciled into a canonical registry of 319 communications: 313 FOMC statements, four liquidity announcements, one administrative communication, and one supplementary communication. Of these, 241 records are attributed to official sources and 78 to GitHub sources. Features were constructed at document, communication-date, and event levels, including role counts, engineered language variables, and TF-IDF representations.

The feature-ablation design compares market-only and market-plus-macro specifications with configurations that add engineered NLP features, reduced NLP feature sets, TF-IDF representations, and hybrid combinations. The evaluated model families are LightGBM, XGBoost, and CatBoost. Each maturity is modeled separately. Root mean squared error (RMSE) is the primary forecasting metric, with mean absolute error (MAE) and directional accuracy used as complementary diagnostics. A training-mean forecast and a zero-change forecast provide simple benchmarks.

Each prediction date is the forecast origin; its target is the next available trading-day yield change. This alignment was checked against the market panel across 143,492 prediction rows, with discrepancies below \(10^{-16}\).

## Forecast comparisons and ensemble analysis

Forecast performance varies by maturity, algorithm, and feature configuration. No single model family or feature set is uniformly best. In a separate chronological diagnostic exercise, selected model configurations show statistically significant improvements over a training-mean benchmark after Holm correction. These findings suggest that some configurations contain useful predictive signal. However, the magnitude and consistency of the gains matter: statistical significance alone does not establish practical or economic value.

The ensemble analysis finds high residual correlations (approximately 0.79–0.98), indicating substantial dependence among model errors. Diversity in predictions therefore does not necessarily provide independent error information, and improvements over the best individual model are modest.

Constrained nonnegative least-squares (NNLS) produces the lowest displayed diagnostic RMSE for each maturity: 0.021110 for DGS2, 0.034464 for DGS5, 0.040175 for DGS10, and 0.043098 for DGS30. Yet the training-mean benchmark has the same displayed diagnostic RMSE as NNLS for DGS5, DGS10, and DGS30, and differs by only 0.000005 for DGS2. Thus, the ensemble results do not establish a substantial practical advantage over a simple historical-mean forecast.

The ensemble exercise uses 865 calibration and 372 diagnostic observations. It remains exploratory because the broader validation period had already been used during model development.

## Market-extremeness analysis

A central follow-up question was whether the models perform disproportionately well during unusually large yield movements. To investigate this, market regimes were defined using absolute daily yield changes and thresholds estimated exclusively from the training period ending December 30, 2016. The 75th, 90th, and 95th percentiles divide observations into normal, elevated, extreme, and tail regimes. These are realized-outcome categories, not official monetary-policy regimes and not information available to the forecaster at the forecast origin.

The results do not support systematic extreme-event specialization. Across four maturities, four regimes, and 27 configurations, only 8 of 432 comparisons (1.85%) beat the training-mean benchmark on RMSE. No configuration wins in the normal regime for any maturity, and DGS10 has no wins in any regime. The few DGS2, DGS5, and DGS30 exceptions are isolated.

Mean RMSE improvement is negative in every maturity-regime cell, indicating broad underperformance against the training-mean forecast. Larger errors in extreme regimes are expected when realized movements are larger and do not alone demonstrate bias. Tail samples are small, and the 432 comparisons reuse dates and related configurations; the win count is descriptive, not 432 independent tests.

## Financial evaluation

The project also evaluates illustrative strategies that translate yield-change forecasts into duration-based return proxies. A first-order approximation relates bond-price returns to yield changes through \(R_t \approx -D\Delta y_t\). Strategy outcomes are heterogeneous across maturity, model, and feature configuration. A DGS30 market-TF-IDF LightGBM strategy remains positive across the displayed transaction-cost multipliers, with approximately 2.75% cumulative return at three times the baseline cost. A DGS10 reduced-NLP XGBoost strategy falls from approximately 4.24% before costs to approximately -0.50% at three times costs. Several other DGS10 and DGS5 configurations become negative at lower cost multipliers, while DGS2 strategies are generally weak.

These results show variation in cost resilience, not broad profitability. The backtests use constant-maturity yield changes and duration multipliers rather than executable bond prices; they omit carry, coupon income, convexity, roll-down, financing, and market microstructure costs. They are duration-proxy simulations, not realized Treasury portfolio returns.

## Overall conclusion and next steps

POLARIS 2.0 establishes an integrated framework for combining FOMC communication features with market and macroeconomic information in multi-maturity Treasury yield forecasting. The evidence suggests that selected configurations can improve on simple benchmarks in some comparisons, but performance is inconsistent. High residual dependence limits the value of forecast combinations, and the regime analysis does not support a claim of systematic extreme-event specialization. Most importantly, improvements in forecast metrics do not reliably translate into robust economic performance.

The strongest conclusion is therefore a distinction between statistical forecast skill and economic utility. A confirmatory extension should freeze the model and feature-selection protocol before evaluating a genuinely untouched later chronological holdout. It should also conduct paired date-level loss-differential inference with serial-dependence-aware uncertainty, distinguish ex-ante volatility states from realized shock regimes, and evaluate strategies using actual bond total-return data, executable prices, and more complete transaction-cost assumptions.
