#!/usr/bin/env python3
"""Build canonical, role-aware MPCD V2 feature tables."""

from pathlib import Path
import json
import sys

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent

REGISTRY = ROOT / "data/processed/fomc/reconciliation/canonical_communication_registry_v2.csv"
V1_FEATURES = ROOT / "data/processed/features/document_features.csv"
USMPD = ROOT / "data/processed/usmpd/monetary_events.csv"
YIELDS = ROOT / "data/processed/treasury_yield_curve_daily.csv"

OUT = ROOT / "data/processed/features_v2"
OUT.mkdir(parents=True, exist_ok=True)

ROLE_STATEMENT = "FOMC_STATEMENT"
AUXILIARY_ROLES = {
    "LIQUIDITY_ANNOUNCEMENT",
    "SUPPLEMENTARY_POLICY_DOCUMENT",
}
DATE_COL = "publication_date"

FEATURES = [
    "hawkish_count",
    "dovish_count",
    "inflation_count",
    "growth_count",
    "labor_count",
    "forward_guidance_count",
    "uncertainty_count",
    "liquidity_count",
    "stance_net_count",
]

RATE_FEATURES = [
    "hawkish",
    "dovish",
    "inflation",
    "growth",
    "labor",
    "forward_guidance",
    "uncertainty",
    "liquidity",
    "stance_net",
]


def require_columns(df, columns, label):
    missing = sorted(set(columns) - set(df.columns))
    if missing:
        raise ValueError(f"{label} is missing required columns: {missing}")


def read_csv(path, label):
    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {path}")
    return pd.read_csv(path, low_memory=False)


def normalize_date(series):
    return pd.to_datetime(series, errors="coerce").dt.normalize()


def aggregate_documents(df, prefix):
    """Aggregate document counts and lexical counts by publication date."""
    if df.empty:
        return pd.DataFrame(columns=["publication_date"])

    work = df.copy()
    work["publication_date"] = normalize_date(work[DATE_COL])
    work = work.dropna(subset=["publication_date"])

    aggregations = {
        "n_documents": ("document_id", "nunique"),
        "total_words": ("word_count_tokenized", "sum"),
        "total_sentences": ("sentence_count", "sum"),
        "mean_document_words": ("word_count_tokenized", "mean"),
        "n_short_documents": ("short_document_flag", "sum"),
        "n_confirmed_role": ("role_confirmed", "sum"),
        "n_pending_role": ("role_pending", "sum"),
        "n_date_corrected_documents": ("date_correction_applied", "sum"),
    }

    for feature in FEATURES:
        aggregations[feature] = (feature, "sum")

    result = work.groupby("publication_date").agg(**aggregations).reset_index()

    # Recompute normalized rates from aggregate counts and aggregate word count.
    # Do not average document-level rates.
    denominator = result["total_words"].replace(0, np.nan)

    for rate_name, count_name in zip(RATE_FEATURES, FEATURES):
        result[f"{rate_name}_per_1000_words"] = (
            result[count_name] / denominator * 1000
        )

    result = result.rename(
        columns={
            col: f"{prefix}_{col}"
            for col in result.columns
            if col != "publication_date"
        }
    )
    return result


def main():
    print("=" * 88)
    print("POLARIS — MPCD FEATURE ENGINEERING V2")
    print("=" * 88)

    registry = read_csv(REGISTRY, "Canonical communication registry V2")
    v1 = read_csv(V1_FEATURES, "V1 document features")

    require_columns(
        registry,
        [
            "document_id", "publication_date", "reviewed_document_role",
            "review_decision", "preferred_source_type", "canonical_document_id",
            "word_count", "quality_status", "short_document_flag",
            "date_correction_applied", "clean_text",
        ],
        "Canonical registry",
    )
    require_columns(
        v1,
        [
            "document_id", "word_count_tokenized", "sentence_count",
            "mean_words_per_sentence", "short_document_flag",
            *FEATURES,
        ],
        "V1 document features",
    )

    if registry["document_id"].duplicated().any():
        raise ValueError("Canonical registry contains duplicate document_id values.")

    if v1["document_id"].duplicated().any():
        raise ValueError("V1 document features contain duplicate document_id values.")

    # Join the existing lexical measurements to the canonical V2 document set.
    # The canonical registry determines which records are eligible for modeling.
    docs = registry.merge(
        v1,
        on="document_id",
        how="left",
        suffixes=("", "_v1"),
        validate="one_to_one",
        indicator=True,
    )

    missing_features = docs["_merge"].ne("both")
    if missing_features.any():
        missing_ids = docs.loc[missing_features, "document_id"].tolist()
        raise ValueError(
            f"{len(missing_ids)} canonical documents have no V1 features. "
            f"Example IDs: {missing_ids[:10]}"
        )
    docs = docs.drop(columns="_merge")

    # Use the canonical registry's publication date and role.
    docs["publication_date"] = normalize_date(docs["publication_date"])
    docs["review_decision"] = (
        docs["review_decision"].fillna("PENDING").astype(str).str.upper()
    )
    docs["reviewed_document_role"] = (
        docs["reviewed_document_role"].fillna("OTHER_UNRESOLVED").astype(str)
    )

    docs["role_confirmed"] = docs["review_decision"].eq("CONFIRMED").astype(int)
    docs["role_pending"] = docs["review_decision"].eq("PENDING").astype(int)
    docs["role_review_status"] = np.where(
        docs["role_confirmed"].eq(1), "CONFIRMED", "PROVISIONAL"
    )

    # Explicit corpus tiers.
    statements = docs.loc[
        docs["reviewed_document_role"].eq(ROLE_STATEMENT)
    ].copy()

    confirmed_statements = statements.loc[
        statements["review_decision"].eq("CONFIRMED")
    ].copy()

    auxiliary = docs.loc[
        docs["reviewed_document_role"].isin(AUXILIARY_ROLES)
    ].copy()

    administrative = docs.loc[
        docs["reviewed_document_role"].eq("ADMINISTRATIVE_COMMUNICATION")
    ].copy()

    unresolved = docs.loc[
        docs["reviewed_document_role"].eq("OTHER_UNRESOLVED")
    ].copy()

    # Document-level outputs preserve canonical IDs, provenance, review status,
    # text-quality information, and V1 lexical measurements.
    document_columns = [
        "document_id", "canonical_document_id", "content_group_id",
        "publication_date", "original_filename_date",
        "date_correction_applied", "date_correction_reason",
        "title", "preferred_source_type", "preferred_source_record_id",
        "source_count", "source_types", "source_record_ids",
        "cross_source_duplicate", "word_count", "word_count_tokenized",
        "sentence_count", "mean_words_per_sentence",
        "quality_status", "short_document_flag",
        "reviewed_document_role", "review_decision", "role_review_status",
        "classification_candidate", "classification_review_status",
        "nlp_eligibility_candidate", *FEATURES,
    ]
    document_columns = [c for c in document_columns if c in docs.columns]

    docs[document_columns].to_csv(
        OUT / "document_features_v2.csv", index=False
    )

    # Date-level aggregation for the primary statement corpus.
    statement_dates = aggregate_documents(statements, "statement")
    confirmed_dates = aggregate_documents(
        confirmed_statements, "confirmed_statement"
    )
    auxiliary_dates = aggregate_documents(auxiliary, "auxiliary")

    date_features = statement_dates.merge(
        confirmed_dates, on="publication_date", how="left",
        validate="one_to_one",
    ).merge(
        auxiliary_dates, on="publication_date", how="left",
        validate="one_to_one",
    )

    date_features.to_csv(
        OUT / "communication_date_features_v2.csv", index=False
    )

    # Preserve separate document-role inventory by date.
    role_counts = (
        docs.dropna(subset=["publication_date"])
        .groupby(["publication_date", "reviewed_document_role"])
        .agg(n_documents=("document_id", "nunique"))
        .reset_index()
    )
    role_wide = role_counts.pivot(
        index="publication_date",
        columns="reviewed_document_role",
        values="n_documents",
    ).fillna(0).reset_index()
    role_wide.columns.name = None
    role_wide.to_csv(OUT / "document_role_counts_by_date_v2.csv", index=False)

    # USMPD event-level data. Preserve the original event-window variables.
    usmpd = read_csv(USMPD, "USMPD monetary events")
    require_columns(usmpd, ["Date"], "USMPD monetary events")
    usmpd["event_date"] = normalize_date(usmpd["Date"])

    # Event panel uses statement-only features as its primary communication signal.
    event_panel = usmpd.merge(
        statement_dates,
        left_on="event_date",
        right_on="publication_date",
        how="left",
        validate="many_to_one",
    )
    event_panel = event_panel.drop(columns=["publication_date"], errors="ignore")

    event_panel["has_same_day_fomc_statement"] = (
        event_panel.get("statement_n_documents", pd.Series(index=event_panel.index))
        .fillna(0).gt(0).astype(int)
    )
    event_panel.to_csv(OUT / "event_features_v2.csv", index=False)

    # Daily yield panel: exact-date join only; no forward filling.
    yields = read_csv(YIELDS, "Daily Treasury yield curve")
    require_columns(yields, ["date"], "Daily Treasury yield curve")
    yields["date"] = normalize_date(yields["date"])

    daily_panel = yields.merge(
        date_features,
        left_on="date",
        right_on="publication_date",
        how="left",
        validate="one_to_one",
    )
    daily_panel = daily_panel.drop(columns=["publication_date"], errors="ignore")
    daily_panel["has_same_day_fomc_statement"] = (
        daily_panel.get("statement_n_documents", pd.Series(index=daily_panel.index))
        .fillna(0).gt(0).astype(int)
    )
    daily_panel.to_csv(OUT / "daily_modeling_panel_v2.csv", index=False)

    # Feature dictionary with methodological caveats.
    dictionary_rows = [
        ("hawkish_count", "Count of V1 dictionary matches classified as hawkish.",
         "Exploratory lexical proxy; not context-validated."),
        ("dovish_count", "Count of V1 dictionary matches classified as dovish.",
         "Exploratory lexical proxy; not context-validated."),
        ("stance_net_count", "Hawkish count minus dovish count.",
         "Not a validated measure of monetary-policy stance."),
        ("inflation_count", "Count of inflation-related dictionary matches.",
         "Topic indicator; does not establish policy direction."),
        ("growth_count", "Count of growth-related dictionary matches.",
         "Topic indicator; does not establish policy direction."),
        ("labor_count", "Count of labor-market dictionary matches.",
         "Topic indicator; does not establish policy direction."),
        ("forward_guidance_count", "Count of forward-guidance dictionary matches.",
         "Exploratory lexical proxy."),
        ("uncertainty_count", "Count of uncertainty-related dictionary matches.",
         "Exploratory lexical proxy; context and negation are not resolved."),
        ("liquidity_count", "Count of liquidity-related dictionary matches.",
         "Topic indicator; not a document-role classifier."),
        ("*_per_1000_words", "Aggregate feature count divided by aggregate token count, multiplied by 1,000.",
         "Computed after aggregation; avoids averaging document-level rates."),
        ("n_confirmed_role", "Number of manually confirmed role records on the date.",
         "Distinguishes reviewed records from provisional classifications."),
        ("n_pending_role", "Number of provisionally classified records on the date.",
         "Must not be interpreted as manually verified."),
    ]
    pd.DataFrame(
        dictionary_rows,
        columns=["feature", "definition", "limitation"],
    ).to_csv(OUT / "feature_dictionary_v2.csv", index=False)

    # Audit and reconciliation metrics.
    audit = {
        "registry_records": int(len(registry)),
        "canonical_documents_with_v1_features": int(len(docs)),
        "canonical_statement_documents": int(len(statements)),
        "confirmed_statement_documents": int(len(confirmed_statements)),
        "pending_statement_documents": int(
            statements["review_decision"].eq("PENDING").sum()
        ),
        "auxiliary_documents": int(len(auxiliary)),
        "administrative_documents": int(len(administrative)),
        "unresolved_documents": int(len(unresolved)),
        "unique_statement_dates": int(statements["publication_date"].nunique()),
        "statement_documents_without_publication_date": int(
            statements["publication_date"].isna().sum()
        ),
        "event_rows": int(len(usmpd)),
        "event_rows_with_same_day_statement": int(
            event_panel["has_same_day_fomc_statement"].sum()
        ),
        "yield_rows": int(len(yields)),
        "yield_dates_with_same_day_statement": int(
            daily_panel["has_same_day_fomc_statement"].sum()
        ),
        "daily_rows_with_missing_statement_features": int(
            daily_panel["statement_n_documents"].isna().sum()
        ),
        "date_join_method": "Exact calendar-date match; no forward fill.",
        "lexical_feature_source": "Existing V1 document_features.csv",
        "lexical_feature_status": "Exploratory; not context-validated.",
        "primary_role": ROLE_STATEMENT,
        "strict_subset": "review_decision == CONFIRMED",
    }

    with open(OUT / "feature_engineering_audit_v2.json", "w") as f:
        json.dump(audit, f, indent=2, default=str)

    print("\n" + "=" * 88)
    print("MPCD V2 FEATURE ENGINEERING COMPLETE")
    print("=" * 88)
    for key, value in audit.items():
        print(f"{key}: {value}")

    print("\nOUTPUTS")
    for path in sorted(OUT.iterdir()):
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"\nERROR: {exc}", file=sys.stderr)
        raise
