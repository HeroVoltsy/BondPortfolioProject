#!/usr/bin/env python3
"""Build interpretable MPCD document, event, and daily features for POLARIS."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent

DOC_PATH = ROOT / "data/processed/fomc/reconciliation/unique_communication_documents.csv"
EVENT_PATH = ROOT / "data/processed/fomc/reconciliation/monetary_events.csv"
CURVE_PATH = ROOT / "data/processed/treasury_yield_curve_daily.csv"

OUT_DIR = ROOT / "data/processed/features"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUTS = {
    "documents": OUT_DIR / "document_features.csv",
    "events": OUT_DIR / "event_features.csv",
    "daily": OUT_DIR / "daily_modeling_panel.csv",
    "dictionary": OUT_DIR / "feature_dictionary.csv",
    "audit": OUT_DIR / "feature_engineering_audit.csv",
}


# ---------------------------------------------------------------------
# 1. Transparent, versioned dictionaries
# ---------------------------------------------------------------------
# These are initial research dictionaries, not validated classifications.
# Multi-word phrases are matched as phrases. Single words are matched
# using token boundaries to avoid substring matches.

LEXICONS = {
    "hawkish": [
        "hawkish", "tightening", "tighten", "restrictive",
        "raise rates", "raising rates", "increase the target",
        "increased the target", "higher interest rates",
        "higher rates", "policy restraint", "monetary restraint",
        "inflationary pressures", "upside risks to inflation",
        "risks to higher inflation", "persistent inflation",
        "elevated inflation", "inflation remains elevated",
        "vigilant", "overheating",
    ],
    "dovish": [
        "dovish", "easing", "ease", "accommodative",
        "accommodation", "lower rates", "lowering rates",
        "reduce the target", "reduced the target",
        "downside risks", "economic weakness",
        "weakness in economic activity", "support economic activity",
        "policy support", "monetary stimulus",
        "rate reduction", "rate cut", "rate cuts",
    ],
    "inflation": [
        "inflation", "inflationary", "price stability",
        "price pressures", "consumer prices", "core prices",
        "inflation expectations", "inflation objective",
        "inflation target", "disinflation", "deflation",
    ],
    "growth": [
        "economic growth", "economic activity", "economic expansion",
        "economic slowdown", "economic weakness", "recession",
        "output", "gross domestic product", "productivity",
        "aggregate demand", "business conditions",
    ],
    "labor": [
        "employment", "unemployment", "labor market",
        "labour market", "job gains", "job losses",
        "payroll", "wages", "workforce", "maximum employment",
    ],
    "forward_guidance": [
        "will continue", "expects to", "expected to",
        "anticipates", "anticipate", "ongoing increases",
        "further increases", "future policy", "policy path",
        "for some time", "until such time", "as appropriate",
        "remain appropriate", "likely to warrant",
        "stands ready", "prepared to adjust",
    ],
    "uncertainty": [
        "uncertainty", "uncertain", "risks", "risk",
        "outlook is uncertain", "economic uncertainty",
        "heightened uncertainty", "unclear", "ambiguity",
        "unforeseen", "contingencies", "uncertain outlook",
    ],
    "liquidity": [
        "liquidity", "market functioning", "funding markets",
        "financial markets", "credit markets", "market liquidity",
        "liquidity pressures", "swap lines", "term auction facility",
        "securities lending", "asset purchases",
    ],
}

FEATURE_DESCRIPTIONS = {
    "hawkish": "Dictionary matches associated with tighter monetary policy.",
    "dovish": "Dictionary matches associated with easier monetary policy.",
    "inflation": "References to inflation and price stability.",
    "growth": "References to economic activity, output, and growth.",
    "labor": "References to employment and labor-market conditions.",
    "forward_guidance": "Phrases indicating future policy expectations or conditional guidance.",
    "uncertainty": "References to uncertainty, risk, and ambiguity.",
    "liquidity": "References to liquidity and financial-market functioning.",
}


def count_terms(text: str, terms: list[str]) -> int:
    """Count non-overlapping phrase/token matches, case-insensitively."""
    text = text.lower()
    total = 0

    # Prefer longer phrases so phrase matches are not inflated by
    # counting their constituent terms again.
    for term in sorted(terms, key=len, reverse=True):
        pattern = r"(?<!\w)" + re.escape(term.lower()) + r"(?!\w)"
        matches = list(re.finditer(pattern, text))
        total += len(matches)

        # Remove matched spans to prevent overlapping dictionary hits.
        if matches:
            chars = list(text)
            for match in matches:
                chars[match.start():match.end()] = [" "] * (match.end() - match.start())
            text = "".join(chars)

    return total


def tokenize(text: str) -> list[str]:
    return re.findall(r"\b[\w'-]+\b", text.lower())


def sentence_count(text: str) -> int:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return sum(bool(part.strip()) for part in parts)


def document_features(row: pd.Series) -> dict:
    text = str(row["clean_text"])
    words = tokenize(text)
    n_words = len(words)
    n_sentences = sentence_count(text)

    result = {
        "document_id": row["document_id"],
        "content_group_id": row["content_group_id"],
        "publication_date": row["publication_date"],
        "title": row["title"],
        "preferred_source_type": row["preferred_source_type"],
        "preferred_source_record_id": row["preferred_source_record_id"],
        "source_count": row["source_count"],
        "source_types": row["source_types"],
        "cross_source_duplicate": row["cross_source_duplicate"],
        "date_correction_applied": row["date_correction_applied"],
        "word_count_registry": row["word_count"],
        "word_count_tokenized": n_words,
        "sentence_count": n_sentences,
        "mean_words_per_sentence": (
            n_words / n_sentences if n_sentences else np.nan
        ),
        "quality_status": row["quality_status"],
        "classification_candidate": row["classification_candidate"],
        "classification_review_status": row["classification_review_status"],
        "nlp_eligibility_candidate": row["nlp_eligibility_candidate"],
        "short_document_flag": row["short_document_flag"],
    }

    for dimension, terms in LEXICONS.items():
        count = count_terms(text, terms)
        result[f"{dimension}_count"] = count
        result[f"{dimension}_per_1000_words"] = (
            count / n_words * 1000 if n_words else np.nan
        )

    # Signed dictionary indicator; positive values indicate more
    # hawkish than dovish dictionary matches.
    result["stance_net_count"] = (
        result["hawkish_count"] - result["dovish_count"]
    )
    result["stance_net_per_1000_words"] = (
        result["stance_net_count"] / n_words * 1000
        if n_words else np.nan
    )

    return result


def find_date_column(df: pd.DataFrame, candidates: list[str]) -> str:
    for col in candidates:
        if col in df.columns:
            return col
    raise ValueError(
        f"No recognized date column found. Available columns: {list(df.columns)}"
    )


def add_audit(rows: list[dict], metric: str, value) -> None:
    rows.append({"metric": metric, "value": value})


def main() -> None:
    for path in [DOC_PATH, EVENT_PATH, CURVE_PATH]:
        if not path.exists():
            raise FileNotFoundError(f"Required input file not found: {path}")

    print("=" * 88)
    print("POLARIS — MPCD FEATURE ENGINEERING")
    print("=" * 88)
    print(f"Python: {sys.version.split()[0]}")

    docs = pd.read_csv(DOC_PATH, low_memory=False)
    events = pd.read_csv(EVENT_PATH, low_memory=False)
    curve = pd.read_csv(CURVE_PATH, low_memory=False)

    required_doc_cols = [
        "document_id", "content_group_id", "publication_date", "title",
        "preferred_source_type", "preferred_source_record_id",
        "source_count", "source_types", "cross_source_duplicate",
        "date_correction_applied", "word_count", "quality_status",
        "clean_text", "classification_candidate",
        "classification_review_status", "nlp_eligibility_candidate",
        "short_document_flag",
    ]
    missing = [c for c in required_doc_cols if c not in docs.columns]
    if missing:
        raise ValueError(f"Missing document columns: {missing}")

    required_event_cols = [
        "event_id", "Date", "Unscheduled", "SEP", "PC",
        "MP1", "MP2", "UST2Y", "UST5Y", "UST10Y", "UST30Y",
    ]
    missing = [c for c in required_event_cols if c not in events.columns]
    if missing:
        raise ValueError(f"Missing event columns: {missing}")

    # Normalize dates while preserving source files unchanged.
    docs["publication_date"] = pd.to_datetime(
        docs["publication_date"], errors="coerce"
    ).dt.normalize()

    events["event_date"] = pd.to_datetime(
        events["event_date_normalized"], errors="coerce"
    ).dt.normalize()

    curve_date_col = find_date_column(
        curve, ["date", "observation_date", "DATE", "Date"]
    )
    curve["date"] = pd.to_datetime(
        curve[curve_date_col], errors="coerce"
    ).dt.normalize()

    if docs["publication_date"].isna().any():
        raise ValueError("Some document publication dates could not be parsed.")
    if events["event_date"].isna().any():
        raise ValueError("Some USMPD event dates could not be parsed.")
    if curve["date"].isna().any():
        raise ValueError("Some yield-curve dates could not be parsed.")

    # Prevent silent many-to-many expansion.
    if docs["document_id"].duplicated().any():
        raise ValueError("Duplicate document_id values in unique document registry.")
    if events["event_id"].duplicated().any():
        raise ValueError("Duplicate event_id values in monetary events.")
    if curve["date"].duplicated().any():
        raise ValueError("Duplicate dates in daily yield-curve panel.")

    # -----------------------------------------------------------------
    # A. Document-level features
    # -----------------------------------------------------------------
    print("\n[1/5] Building document-level indicators...")
    doc_records = [document_features(row) for _, row in docs.iterrows()]
    doc_features = pd.DataFrame(doc_records)

    doc_features.to_csv(OUTPUTS["documents"], index=False)

    # -----------------------------------------------------------------
    # B. Publication-date aggregation
    # -----------------------------------------------------------------
    print("[2/5] Aggregating documents by verified publication date...")

    count_cols = [
        f"{dimension}_count" for dimension in LEXICONS
    ] + ["stance_net_count"]

    word_cols = ["word_count_tokenized", "sentence_count"]

    date_agg = doc_features.groupby("publication_date").agg(
        n_documents=("document_id", "nunique"),
        total_words=("word_count_tokenized", "sum"),
        total_sentences=("sentence_count", "sum"),
        mean_document_words=("word_count_tokenized", "mean"),
        n_short_documents=("short_document_flag", "sum"),
        n_date_corrected_documents=("date_correction_applied", "sum"),
        n_cross_source_duplicates=("cross_source_duplicate", "sum"),
        n_primary_candidates=(
            "nlp_eligibility_candidate",
            lambda s: int(s.astype(str).str.startswith("PRIMARY").sum()),
        ),
        n_auxiliary_candidates=(
            "nlp_eligibility_candidate",
            lambda s: int(s.astype(str).str.startswith("AUXILIARY").sum()),
        ),
    ).reset_index()

    # Sum lexical counts, then calculate date-level rates using total
    # document words. This avoids taking an unweighted mean of rates.
    count_agg = (
        doc_features.groupby("publication_date")[count_cols]
        .sum()
        .reset_index()
    )
    date_features = date_agg.merge(
        count_agg, on="publication_date", how="left", validate="one_to_one"
    )

    for dimension in LEXICONS:
        count_col = f"{dimension}_count"
        date_features[f"{dimension}_per_1000_words"] = (
            date_features[count_col]
            / date_features["total_words"].replace(0, np.nan)
            * 1000
        )

    date_features["stance_net_per_1000_words"] = (
        date_features["stance_net_count"]
        / date_features["total_words"].replace(0, np.nan)
        * 1000
    )

    # -----------------------------------------------------------------
    # C. Event-level panel
    # -----------------------------------------------------------------
    print("[3/5] Joining publication-date features to USMPD events...")

    event_features = events.merge(
        date_features,
        left_on="event_date",
        right_on="publication_date",
        how="left",
        validate="one_to_one",
    )

    event_features["has_same_day_document"] = (
        event_features["n_documents"].fillna(0).gt(0).astype(int)
    )

    event_features.to_csv(OUTPUTS["events"], index=False)

    # -----------------------------------------------------------------
    # D. Daily modelling panel
    # -----------------------------------------------------------------
    print("[4/5] Joining event-day features to daily yield-curve data...")

    # Keep the daily curve as the left-hand base. No forward fill:
    # communication features exist only on verified publication dates.
    daily = curve.merge(
        date_features,
        left_on="date",
        right_on="publication_date",
        how="left",
        validate="one_to_one",
    )

    # Attach USMPD event fields only on their actual event dates.
    event_daily_cols = [
        "event_id", "event_date", "Unscheduled", "SEP", "PC",
        "MP1", "MP2", "FF1", "FF2", "FF3", "FF4", "FF5", "FF6",
        "ED1", "ED2", "ED3", "ED4", "ED5", "ED6", "ED7", "ED8",
        "OIS1Y", "OIS2Y", "UST3M", "UST6M", "UST2Y", "UST5Y",
        "UST10Y", "UST30Y", "TIPS5Y", "TIPS10Y", "TIPS30Y",
        "SP500", "SPFUT", "DXY", "EURUSD", "USDJPY",
    ]
    event_daily_cols = [c for c in event_daily_cols if c in events.columns]

    daily = daily.merge(
        events[event_daily_cols].drop_duplicates("event_date"),
        left_on="date",
        right_on="event_date",
        how="left",
        validate="one_to_one",
    )

    daily["has_communication_document"] = (
        daily["n_documents"].fillna(0).gt(0).astype(int)
    )
    daily["has_usmpd_event"] = daily["event_id"].notna().astype(int)

    daily.to_csv(OUTPUTS["daily"], index=False)

    # -----------------------------------------------------------------
    # E. Feature dictionary and audit
    # -----------------------------------------------------------------
    print("[5/5] Writing feature dictionary and audit...")

    dictionary = [
        {
            "feature": "word_count_tokenized",
            "dimension": "text_structure",
            "definition": "Number of regex-tokenized words in canonical clean text.",
            "construction": "Count of word tokens.",
            "interpretation": "Document length indicator.",
            "caveat": "Tokenization is deterministic but not linguistic parsing.",
        },
        {
            "feature": "sentence_count",
            "dimension": "text_structure",
            "definition": "Number of sentence-like segments.",
            "construction": "Split on terminal punctuation followed by whitespace.",
            "interpretation": "Approximate sentence count.",
            "caveat": "Abbreviations and formatting can affect segmentation.",
        },
        {
            "feature": "stance_net_per_1000_words",
            "dimension": "policy_stance",
            "definition": "Hawkish dictionary matches minus dovish matches per 1,000 words.",
            "construction": "(hawkish_count - dovish_count) / word_count * 1000.",
            "interpretation": "Positive values indicate relatively more hawkish terms.",
            "caveat": "Preliminary dictionary indicator; not a validated sentiment score.",
        },
    ]

    for dimension, terms in LEXICONS.items():
        dictionary.extend([
            {
                "feature": f"{dimension}_count",
                "dimension": dimension,
                "definition": FEATURE_DESCRIPTIONS[dimension],
                "construction": "Count of dictionary phrase/token matches.",
                "interpretation": f"Raw frequency of {dimension} language.",
                "caveat": "Dictionary-based; context and negation are not modelled.",
            },
            {
                "feature": f"{dimension}_per_1000_words",
                "dimension": dimension,
                "definition": FEATURE_DESCRIPTIONS[dimension],
                "construction": f"{dimension}_count / word_count * 1000.",
                "interpretation": f"Length-normalized frequency of {dimension} language.",
                "caveat": "Preliminary indicator; requires validation and sensitivity analysis.",
            },
        ])

    pd.DataFrame(dictionary).to_csv(OUTPUTS["dictionary"], index=False)

    audit = []
    add_audit(audit, "document_registry_rows", len(docs))
    add_audit(audit, "document_feature_rows", len(doc_features))
    add_audit(audit, "unique_document_ids", doc_features["document_id"].nunique())
    add_audit(audit, "unique_publication_dates", doc_features["publication_date"].nunique())
    add_audit(audit, "event_rows", len(events))
    add_audit(audit, "event_rows_with_same_day_documents", int(event_features["has_same_day_document"].sum()))
    add_audit(audit, "event_rows_without_same_day_documents", int((event_features["has_same_day_document"] == 0).sum()))
    add_audit(audit, "daily_curve_rows", len(curve))
    add_audit(audit, "daily_rows_with_communication_documents", int(daily["has_communication_document"].sum()))
    add_audit(audit, "daily_rows_with_usmpd_events", int(daily["has_usmpd_event"].sum()))
    add_audit(audit, "daily_rows_without_communication_documents", int((daily["has_communication_document"] == 0).sum()))
    add_audit(audit, "document_rows_with_missing_text", int(docs["clean_text"].isna().sum()))
    add_audit(audit, "document_rows_date_corrected", int(docs["date_correction_applied"].sum()))
    add_audit(audit, "document_rows_short_flagged", int(docs["short_document_flag"].sum()))
    add_audit(audit, "all_document_ids_unique", bool(doc_features["document_id"].is_unique))
    add_audit(audit, "all_event_ids_unique", bool(events["event_id"].is_unique))
    add_audit(audit, "all_daily_dates_unique", bool(daily["date"].is_unique))
    add_audit(audit, "communication_features_forward_filled", False)
    add_audit(audit, "document_classifications_manually_verified", False)

    pd.DataFrame(audit).to_csv(OUTPUTS["audit"], index=False)

    print("\n" + "=" * 88)
    print("FEATURE ENGINEERING COMPLETE")
    print("=" * 88)
    for name, path in OUTPUTS.items():
        print(f"{name:12s}: {path.relative_to(ROOT)}")

    print("\nKey checks:")
    print(f"Documents: {len(doc_features):,}")
    print(f"Publication dates: {doc_features['publication_date'].nunique():,}")
    print(f"USMPD events: {len(event_features):,}")
    print(f"Events with same-day documents: {int(event_features['has_same_day_document'].sum()):,}")
    print(f"Daily curve observations: {len(daily):,}")
    print(f"Daily observations with documents: {int(daily['has_communication_document'].sum()):,}")
    print(f"Daily observations with USMPD events: {int(daily['has_usmpd_event'].sum()):,}")
    print("\nReminder: dictionary indicators are exploratory, not validated NLP scores.")


if __name__ == "__main__":
    main()
