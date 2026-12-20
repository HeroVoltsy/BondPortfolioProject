from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parent
P = ROOT / "data/processed"

docs = pd.read_csv(P / "features/document_features.csv")
events = pd.read_csv(P / "features/event_features.csv")
daily = pd.read_csv(P / "features/daily_modeling_panel.csv")
registry = pd.read_csv(
    P / "fomc/reconciliation/unique_communication_documents.csv"
)
raw_events = pd.read_csv(
    P / "fomc/reconciliation/monetary_events.csv"
)
curve = pd.read_csv(P / "treasury_yield_curve_daily.csv")

for df, col in [
    (docs, "publication_date"),
    (events, "event_date"),
    (daily, "date"),
    (registry, "publication_date"),
    (raw_events, "event_date_normalized"),
]:
    df[col] = pd.to_datetime(df[col], errors="coerce").dt.normalize()

curve_date_col = next(
    c for c in ["date", "observation_date", "DATE", "Date"]
    if c in curve.columns
)
curve_dates = set(
    pd.to_datetime(curve[curve_date_col], errors="coerce")
    .dt.normalize().dropna()
)

doc_dates = set(docs["publication_date"].dropna())
event_dates = set(raw_events["event_date_normalized"].dropna())

print("=" * 90)
print("POLARIS — MPCD FEATURE INTEGRITY AUDIT")
print("=" * 90)

print("\n1. DATE COVERAGE")
print("Document publication dates:", len(doc_dates))
print("USMPD event dates:", len(event_dates))
print("Daily yield dates:", len(curve_dates))

print("\n2. DOCUMENT DATES WITHOUT USMPD EVENTS")
for d in sorted(doc_dates - event_dates):
    print(" ", d.date())

print("\n3. USMPD EVENTS WITHOUT SAME-DAY DOCUMENTS")
matched = set(events.loc[
    events["has_same_day_document"].eq(1), "event_date"
].dropna())
for d in sorted(event_dates - matched):
    print(" ", d.date())

print("\n4. DOCUMENT DATES OUTSIDE DAILY YIELD-CURVE COVERAGE")
for d in sorted(doc_dates - curve_dates):
    print(" ", d.date())

print("\n5. USMPD EVENTS OUTSIDE DAILY YIELD-CURVE COVERAGE")
for d in sorted(event_dates - curve_dates):
    print(" ", d.date())

print("\n6. DATE-LEVEL DOCUMENT MULTIPLICITY")
multiplicity = docs.groupby("publication_date").size()
print(multiplicity.describe().to_string())
print("\nDates with multiple unique documents:", int((multiplicity > 1).sum()))
print("Maximum documents on one date:", int(multiplicity.max()))

print("\n7. DOCUMENT FEATURE DISTRIBUTIONS")
features = [
    "word_count_tokenized",
    "sentence_count",
    "mean_words_per_sentence",
    "hawkish_count",
    "dovish_count",
    "stance_net_per_1000_words",
    "inflation_per_1000_words",
    "growth_per_1000_words",
    "labor_per_1000_words",
    "forward_guidance_per_1000_words",
    "uncertainty_per_1000_words",
    "liquidity_per_1000_words",
]
available = [c for c in features if c in docs.columns]
print(docs[available].describe(
    percentiles=[.01, .05, .25, .50, .75, .95, .99]
).T.to_string())

print("\n8. ZERO-FREQUENCY RATE")
for col in [
    "hawkish_count", "dovish_count", "inflation_count",
    "growth_count", "labor_count", "forward_guidance_count",
    "uncertainty_count", "liquidity_count",
]:
    if col in docs.columns:
        print(
            f"{col:30s}",
            f"{(docs[col] == 0).mean():.1%} zero"
        )

print("\n9. EVENT MATCHING BY SCHEDULE STATUS")
if "Unscheduled" in events.columns:
    print(pd.crosstab(
        events["Unscheduled"],
        events["has_same_day_document"],
        margins=True
    ).to_string())

print("\n10. DOCUMENT QUALITY AND CANDIDATE CLASSIFICATION")
print("\nQuality:")
print(docs["quality_status"].value_counts(dropna=False).to_string())
print("\nCandidate classification:")
print(docs["classification_candidate"].value_counts(
    dropna=False
).to_string())
print("\nReview status:")
print(docs["classification_review_status"].value_counts(
    dropna=False
).to_string())

print("\n11. DATE JOIN VALIDATION")
print("Daily rows:", len(daily))
print("Daily dates unique:", daily["date"].is_unique)
print("Daily event IDs:", daily["event_id"].notna().sum())
print("Daily communication dates:", daily["has_communication_document"].sum())
print("Event panel rows:", len(events))
print("Event IDs unique:", events["event_id"].is_unique)

print("\n12. EXTREME STANCE DOCUMENTS")
cols = [
    "publication_date", "title", "word_count_tokenized",
    "hawkish_count", "dovish_count", "stance_net_per_1000_words",
]
print(
    docs.sort_values("stance_net_per_1000_words")
    .head(10)[cols].to_string(index=False)
)
print("\nMost hawkish dictionary values:")
print(
    docs.sort_values("stance_net_per_1000_words", ascending=False)
    .head(10)[cols].to_string(index=False)
)

print("\n" + "=" * 90)
print("AUDIT COMPLETE — NO SOURCE DATA MODIFIED")
print("=" * 90)
