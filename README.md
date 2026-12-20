# POLARIS 2.0
## Policy-Oriented Language Analysis and Regime-Informed Securities Modelling

**YEL Computational Finance Research Project**

> A regime-conditioned NLP–tabular framework for studying monetary policy communication, Treasury yield-curve transmission, and bond portfolio optimization.

---

## 1. Project Overview

POLARIS 2.0 investigates how information embedded in Federal Reserve monetary policy communications relates to movements in the U.S. Treasury yield curve, and whether incorporating this information alongside conventional macroeconomic and financial indicators can improve financial modelling and bond portfolio decision-making.

Financial markets respond not only to changes in monetary policy rates but also to how policymakers communicate their expectations, assessments of economic conditions, and forward guidance. However, translating qualitative policy communication into measurable financial information presents several methodological challenges.

This project develops a framework combining:

- Natural Language Processing (NLP) for extracting information from Federal Reserve communications.
- Financial econometrics for examining yield-curve dynamics and monetary policy transmission.
- Machine learning for modelling nonlinear relationships and evaluating incremental predictive information.
- Regime-conditioned analysis for investigating whether relationships vary across different market environments.
- Fixed-income valuation and portfolio optimization for evaluating the practical financial relevance of the findings.

The central objective is to investigate whether monetary policy communication contains information about Treasury market movements beyond what is already captured by conventional market and macroeconomic variables.

POLARIS is designed as an empirical research framework rather than a trading system. Predictive performance, economic interpretation, statistical validity, and financial relevance are evaluated separately.

---

## 2. Research Question

**To what extent does semantic information in Federal Reserve monetary policy communications improve the modelling and interpretation of Treasury yield movements beyond conventional macroeconomic and market indicators, and can this information contribute to improved duration-based bond portfolio construction?**

The investigation is organized around six research hypotheses.

| Hypothesis | Research proposition |
|---|---|
| H1 — Incremental NLP Information | NLP-derived communication features provide additional information beyond conventional market and macroeconomic variables. |
| H2 — Maturity-Specific Transmission | Monetary policy communication has heterogeneous relationships with short-, intermediate-, and long-term Treasury yields. |
| H3 — Regime Dependence | The relationship between policy communication and yield movements varies across market regimes. |
| H4 — Policy–Market Disagreement | Differences between communicated policy information and market-implied expectations contain information about subsequent yield adjustments or volatility. |
| H5 — Econometric Transmission | NLP-derived information contributes to the explanation of monetary policy transmission through the yield curve. |
| H6 — Portfolio Relevance | Communication-informed modelling can improve selected risk-adjusted bond portfolio outcomes relative to appropriate benchmark strategies. |

These are hypotheses to be tested, not established findings.

---

## 3. Research Scope

POLARIS covers five interconnected research components.

### 3.1 Federal Reserve Communication Analysis

The first component transforms policy documents into structured, quantitative representations.

The primary communication corpus consists of Federal Open Market Committee (FOMC) statements, supplemented by relevant Federal Reserve communications and event metadata.

The planned multidimensional Policy Communication Decomposition (MPCD) framework examines:

- **Policy stance:** Hawkish and dovish language.
- **Inflation:** References to inflationary conditions and price stability.
- **Economic growth:** Language concerning economic activity and growth.
- **Labor market:** Employment-related assessments and labor market conditions.
- **Forward guidance:** Communication about the expected future direction of monetary policy.
- **Uncertainty:** Language reflecting economic, policy, or forecast uncertainty.
- **Semantic change:** Changes in communication relative to previous statements.
- **Communication intensity:** Document length, sentence counts, and normalized feature frequencies.

The project distinguishes document-level information from communication-date-level aggregates.

Lexical features provide an initial interpretable baseline. More advanced contextual NLP representations and semantic-change measures are planned extensions requiring independent validation.

### 3.2 Monetary Policy and Market Disagreement

The second component introduces the proposed **Policy–Market Disagreement Index (PMDI)**.

The motivation is that policymakers' communicated assessments and financial markets' expectations do not necessarily move together.

PMDI is intended to quantify disagreement between comparable representations of:

1. Information communicated by the Federal Reserve.
2. Market-implied expectations and policy surprises.

The framework will investigate both the signed disagreement across individual dimensions and the magnitude of overall disagreement.

Potential applications include examining whether disagreement is associated with:

- Subsequent Treasury yield adjustments.
- Changes in yield-curve slope and curvature.
- Conditional volatility.
- Differences in transmission across maturities and market regimes.

PMDI remains a proposed research contribution. Its construction, calibration, and empirical validity must be established before it is interpreted as an economically meaningful index.

### 3.3 Treasury Yield-Curve Modelling

The third component investigates the behavior of the U.S. Treasury yield curve.

The primary maturity series are:

- 2-year Treasury yield (DGS2).
- 5-year Treasury yield (DGS5).
- 10-year Treasury yield (DGS10).
- 30-year Treasury yield (DGS30).

Derived representations include:

- Yield-curve level.
- 10-year minus 2-year slope.
- 2s–5s–10s curvature.
- 2s–10s–30s curvature.

The modelling framework will investigate:

- Daily yield changes.
- Cross-maturity dependence.
- Volatility clustering and heteroskedasticity.
- Nonlinear relationships.
- Regime-dependent yield transmission.
- Differences between ordinary trading days and monetary policy announcement periods.

Potential econometric extensions include principal component analysis, Nelson–Siegel representations, local projections, and regime-switching models.

The project distinguishes descriptive statistical relationships, predictive relationships, and causal claims. These are not treated as interchangeable.

### 3.4 Machine Learning and Predictive Evaluation

The fourth component evaluates whether combining communication-derived features with conventional financial indicators improves predictive modelling.

Three broad feature configurations will be investigated:

| Configuration | Feature composition |
|---|---|
| Market-only | Yield-curve and conventional market information. |
| Market + Macro | Market indicators and macroeconomic variables. |
| Market + NLP | Market indicators and policy communication features. |
| Market + Macro + NLP | Integrated market, macroeconomic, and communication information. |
| Full configuration | All eligible engineered features and interactions. |

The initial modelling focus is next-trading-day Treasury yield changes across the four maturity series.

Candidate model families include:

- Ridge and Elastic Net regression.
- LightGBM.
- XGBoost.
- CatBoost.
- Random Forest and other tree-based benchmarks.
- Optional neural-network extensions where justified by empirical performance.

LightGBM, XGBoost, and CatBoost will be evaluated as independent teacher models for feature-importance and feature-elimination experiments.

The project prioritizes robustness and out-of-sample performance over leaderboard optimization.

Feature importance will be examined through multiple approaches, including:

- Mutual information.
- Validation-set permutation importance.
- Importance stability across chronological folds.
- Cross-model feature-importance agreement.
- Feature-family ablation experiments.
- Surrogate-model analysis.

No feature will be removed solely because one model assigns it low importance.

### 3.5 Fixed-Income Valuation and Portfolio Optimization

The fifth component translates empirical findings into a fixed-income financial application.

The project will investigate the relationship between model-informed yield scenarios and bond valuation.

Planned financial calculations include:

- Present value and discounted cash-flow valuation.
- Yield to maturity (YTM).
- Spot-rate discounting.
- Macaulay duration.
- Modified duration.
- Convexity.
- Dollar value of a basis point (DV01).
- Interest-rate sensitivity.
- Scenario and stress analysis.

The portfolio component will investigate duration-based allocation and optimization under explicit risk constraints.

Potential evaluation criteria include:

- Portfolio return.
- Volatility.
- Maximum drawdown.
- Sharpe ratio.
- Turnover.
- Transaction costs.
- Duration exposure.
- Performance across different market regimes.

An important distinction is maintained throughout the project: FRED constant-maturity Treasury yields are yield observations, not directly traded bond prices. A separate valuation framework is therefore necessary for the portfolio application.

---

## 4. Data Sources

The project combines daily financial observations, macroeconomic indicators, monetary policy documents, and event-level financial market data.

### 4.1 Federal Reserve Economic Data (FRED)

FRED provides the primary daily Treasury yield and macroeconomic series.

The current data inventory includes:

| Series | Description |
|---|---|
| DGS2 | 2-year Treasury constant maturity rate |
| DGS5 | 5-year Treasury constant maturity rate |
| DGS10 | 10-year Treasury constant maturity rate |
| DGS30 | 30-year Treasury constant maturity rate |
| DFF | Effective federal funds rate |
| DFEDTARU | Federal funds target upper bound |
| T10Y2Y | 10-year minus 2-year Treasury spread |
| CPIAUCSL | Consumer Price Index |
| UNRATE | Civilian unemployment rate |
| GDPC1 | Real gross domestic product |
| VIXCLS | CBOE Volatility Index |

The current downloaded period begins in January 1994 and extends through December 2026, subject to individual series observation calendars.

Macroeconomic release timing and data vintages require particular attention to prevent look-ahead bias.

### 4.2 Federal Reserve Communications

The communication corpus incorporates:

- Official Federal Reserve FOMC statement archives.
- Historical statement records from the FOMC statements repository.
- Document-level provenance and reconciliation records.
- Document classification and role-review metadata.

The document pipeline distinguishes canonical policy statements from supplementary, administrative, and other communications.

Historical source differences, document corrections, duplicate content, and uncertain document classifications are tracked rather than silently discarded.

### 4.3 U.S. Monetary Policy Event Database (USMPD)

The USMPD dataset provides event-level monetary policy surprises and associated financial market responses.

The project uses its available event categories:

- FOMC statements.
- Press conferences.
- Monetary policy events.
- FOMC minutes.

The dataset contains event-window information for several market instruments, including federal funds futures, Eurodollar/SOFR-related contracts, overnight index swaps, Treasury securities, TIPS, equities, and foreign exchange.

The event-level dataset complements daily FRED observations but represents a different measurement horizon.

Event timestamps are maintained in their original Eastern Time context. Intraday event-window observations are not treated as interchangeable with daily yield changes.

---

## 5. Current Data Engineering Status

The initial data ingestion, source reconciliation, and feature-engineering pipeline have been implemented.

### Existing pipeline components

| Component | Current status |
|---|---|
| FRED series ingestion | Implemented |
| Treasury yield-curve construction | Implemented |
| FOMC statement corpus collection | Implemented |
| Official-source reconciliation | Implemented |
| Document provenance and deduplication | Implemented |
| Document role classification framework | Implemented |
| USMPD ingestion and auditing | Implemented |
| Initial lexical feature extraction | Implemented |
| Communication-date aggregation | Implemented |
| Daily modelling panel | Implemented |
| Initial exploratory data analysis | Implemented |
| Initial feature-elimination experiments | In progress |
| LightGBM teacher evaluation | In progress |
| XGBoost teacher evaluation | In progress |
| CatBoost teacher evaluation | In progress |
| PMDI construction and validation | Planned |
| Advanced contextual NLP | Planned |
| Regime-conditioned modelling | Planned |
| Econometric transmission analysis | Planned |
| Bond valuation and portfolio optimization | Planned |

### Current feature-engineering outputs

The V2 feature-engineering pipeline produces:

- `document_features_v2.csv`
- `communication_date_features_v2.csv`
- `event_features_v2.csv`
- `daily_modeling_panel_v2.csv`
- `document_role_counts_by_date_v2.csv`
- `feature_dictionary_v2.csv`
- `feature_engineering_audit_v2.json`

The daily panel combines Treasury yield-curve information with communication-date features using an exact-date join.

Communication features are not forward-filled across ordinary trading days.

The distinction between confirmed and pending document classifications is retained for sensitivity analysis.

---

## 6. Preliminary Statistical Investigation

Initial exploratory analysis has identified several characteristics relevant to the modelling strategy.

### Yield dynamics

- Daily yield changes exhibit heavy tails and departures from normality.
- Treasury maturities exhibit substantial co-movement.
- Simple first-order autoregressive relationships are weak.
- Higher-order dependence and volatility clustering warrant further investigation.
- Yield changes exhibit different volatility characteristics across maturities.

### Yield-curve structure

Principal component analysis indicates that a substantial proportion of standardized yield-change variation can be represented by a small number of common components.

This motivates investigating level, slope, and curvature representations rather than treating each maturity as entirely independent.

### Market regimes

Preliminary volatility and regime diagnostics suggest heterogeneous market conditions.

However, preliminary regime classifications are not treated as established economic regimes. Any regime-based predictive feature must be constructed without future information.

### Initial predictive modelling

The first feature-elimination experiment used a single gradient-boosting teacher and produced negative validation R² values across all four Treasury maturities.

This indicates that the initial model did not outperform the zero-change benchmark under the evaluated validation setup.

Consequently, the current research direction is to compare LightGBM, XGBoost, and CatBoost independently, investigate feature-family contributions, and establish stronger predictive baselines before making feature-selection decisions.

These preliminary results are diagnostic rather than final research conclusions.

---

## 7. Validation and Research Design

The project uses a chronological evaluation framework.

Financial observations are ordered by date and divided into:

- 70% training period.
- 15% validation period.
- 15% final test period.

The final test period is reserved for evaluation after model and feature-selection decisions are finalized.

Additional safeguards include:

1. Chronological cross-validation rather than random train-test splitting.
2. Training-only preprocessing and feature screening.
3. Explicit alignment between predictors and next-trading-day targets.
4. No use of future observations in predictive features.
5. Separate evaluation of model performance and feature importance.
6. Sensitivity analysis across different feature configurations.
7. Comparison against zero-change and training-mean benchmarks.
8. Event-time alignment checks for policy communication.
9. Separate evaluation of announcement days and ordinary trading days.
10. Reporting of uncertainty and stability across evaluation periods.

The research will distinguish three levels of evidence:

- **Predictive:** Whether a variable improves out-of-sample prediction.
- **Explanatory:** Whether a variable helps characterize statistical relationships.
- **Causal:** Whether a defensible identification strategy supports a causal interpretation.

Model interpretability methods such as SHAP and permutation importance are not, by themselves, evidence of causality.

---

## 8. Expected Research Contributions

POLARIS aims to contribute to computational finance through the integration of monetary policy language, financial econometrics, machine learning, and fixed-income portfolio analysis.

The anticipated contributions are:

**1. Multidimensional monetary policy communication representation**

An interpretable framework for decomposing policy statements into economically relevant communication dimensions.

**2. Policy–Market Disagreement Index**

A proposed quantitative framework for examining divergence between communicated policy information and market-implied expectations.

**3. Regime-conditioned yield-curve analysis**

An investigation of whether monetary policy communication has heterogeneous relationships with different Treasury maturities and market conditions.

**4. Cross-model predictive evaluation**

A systematic comparison of conventional financial features against communication-enhanced models using multiple machine-learning approaches.

**5. Fixed-income financial validation**

An evaluation of whether improvements in statistical modelling translate into economically meaningful changes in bond valuation, duration exposure, and portfolio outcomes.

---

## 9. Project Boundaries and Limitations

POLARIS is an empirical research project. Its scope does not assume that NLP-derived information necessarily predicts Treasury yield movements or produces superior investment outcomes.

Several limitations are explicitly recognized:

- Daily data cannot independently identify the precise intraday market response to an announcement.
- FOMC communications are sparse relative to daily market observations.
- Lexical sentiment measures may not capture contextual meaning, negation, or nuanced policy language.
- Macroeconomic data availability and publication timing can introduce look-ahead bias.
- Financial relationships may change across monetary policy regimes.
- Historical model performance does not guarantee future performance.
- Constant-maturity Treasury yields are not equivalent to executable bond prices.
- Predictive associations do not establish causal monetary policy transmission.
- Transaction costs, liquidity, and portfolio constraints must be incorporated before interpreting backtested portfolio performance.

The project does not aim to provide investment recommendations or operate a live automated trading system.

---

## 10. Planned Research Roadmap

| Phase | Research activity | Objective |
|---|---|---|
| I | Data ingestion and source validation | Establish a reproducible research dataset. |
| II | Communication feature engineering | Build structured monetary policy representations. |
| III | Econometric and statistical investigation | Characterize yield-curve behavior and volatility. |
| IV | Machine-learning baselines | Establish predictive performance benchmarks. |
| V | Cross-teacher feature evaluation | Compare LightGBM, XGBoost, and CatBoost. |
| VI | Feature-family ablation | Test the incremental contribution of NLP and macroeconomic information. |
| VII | PMDI development | Construct and validate policy–market disagreement measures. |
| VIII | Regime-conditioned analysis | Examine heterogeneous relationships across market conditions. |
| IX | Fixed-income valuation | Translate yield scenarios into bond valuation measures. |
| X | Portfolio optimization and backtesting | Evaluate practical financial relevance. |

---

## 11. Repository Structure

The repository is organized around raw data, processed research datasets, source-audit outputs, and reproducible analysis.

```text
BondYELProject/
├── .env
├── download_data.sh
├── audit_data.py
├── build_yield_curve.py
├── inventory_fomc.py
├── download_fred_metadata.sh
│
├── data/
│   ├── raw/
│   │   ├── fred/
│   │   ├── fomc/
│   │   └── ...
│   │
│   └── processed/
│       ├── treasury_yield_curve_daily.csv
│       ├── fomc/
│       ├── usmpd/
│       └── features_v2/
│
├── notebooks/
│   ├── exploratory_analysis.ipynb
│   ├── econometric_analysis.ipynb
│   ├── feature_engineering.ipynb
│   └── modelling.ipynb
│
└── logs/
```

The notebook filenames above represent a suggested organizational structure; the exact notebook inventory may evolve as the project develops.

---

## 12. Reproducibility and Technical Stack

The project is implemented primarily in Python.

| Category | Technologies |
|---|---|
| Data processing | Pandas, NumPy |
| Statistical analysis | SciPy, Statsmodels |
| Machine learning | Scikit-learn |
| Gradient boosting | LightGBM, XGBoost, CatBoost |
| NLP | Python NLP ecosystem |
| Visualization | Matplotlib |
| Experiment tracking | MLflow |
| Data sources | FRED, Federal Reserve archives, USMPD |
| Environment | Python, Jupyter, Bash |

The project prioritizes reproducibility, explicit data provenance, chronological validation, and separation of raw and processed datasets.

API credentials are stored in environment variables and should never be committed to version control.

---

## 13. Research Philosophy

POLARIS follows several methodological principles:

- Economic interpretability should accompany predictive performance.
- Complex models must demonstrate incremental value over simpler benchmarks.
- Feature importance should be evaluated across models and time periods.
- Data availability must reflect what a market participant could reasonably have known at the prediction time.
- Statistical significance, predictive improvement, and financial utility must be evaluated separately.
- Claims should be proportional to the evidence.

The objective is not simply to predict the direction of Treasury yields. It is to investigate how monetary policy information is communicated, interpreted, transmitted through financial markets, and potentially reflected in fixed-income valuation and portfolio decisions.

---

## 14. Project Information

**Project:** POLARIS 2.0  
**Full Name:** Policy-Oriented Language Analysis and Regime-Informed Securities Modelling  
**Program:** YEL Computational Finance  
**Research Domain:** Computational Finance, Financial Econometrics, Natural Language Processing, Machine Learning, Fixed-Income Modelling

*POLARIS 2.0 is an evolving research project. The hypotheses, proposed indices, modelling extensions, and portfolio applications remain subject to empirical testing and methodological validation.*
