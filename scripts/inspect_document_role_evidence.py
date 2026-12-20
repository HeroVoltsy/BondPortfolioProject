from pathlib import Path
import pandas as pd
import re

ROOT = Path(__file__).resolve().parent
REC = ROOT / "data/processed/fomc/reconciliation"
PROC = ROOT / "data/processed/fomc"

FILES = {
    "role_review": REC / "document_role_review.csv",
    "unique_registry": REC / "unique_communication_documents.csv",
    "github": REC / "github_secondary_corpus.csv",
    "official": PROC / "canonical_fomc_statements.csv",
}

def load(path):
    if not path.exists():
        print(f"[MISSING] {path}")
        return pd.DataFrame()
    return pd.read_csv(path, low_memory=False)

def find_col(df, names):
    lookup = {re.sub(r"[^a-z0-9]+", "_", c.lower()).strip("_"): c
              for c in df.columns}
    for name in names:
        key = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
        if key in lookup:
            return lookup[key]
    return None

def value(row, col):
    if not col:
        return ""
    x = row.get(col, "")
    return "" if pd.isna(x) else str(x)

def normalized_date(row, date_col):
    if not date_col:
        return ""
    d = pd.to_datetime(row.get(date_col), errors="coerce")
    return "" if pd.isna(d) else d.strftime("%Y-%m-%d")

datasets = {name: load(path) for name, path in FILES.items()}

review = datasets["role_review"]
if review.empty:
    raise SystemExit("Role review CSV is missing or empty.")

role_col = find_col(review, ["document_role_proposed"])
date_col = find_col(review, ["publication_date"])
title_col = find_col(review, ["review_title", "title"])
reason_col = find_col(review, ["role_proposal_reason"])

if not all([role_col, date_col]):
    raise SystemExit(f"Required columns missing. Found: {list(review.columns)}")

unresolved = review.loc[
    review[role_col].eq("OTHER_UNRESOLVED")
].copy()

target_dates = set(
    pd.to_datetime(unresolved[date_col], errors="coerce")
      .dropna().dt.strftime("%Y-%m-%d")
)

# Also inspect important known edge cases.
target_dates.update({
    "2007-08-10",
    "2008-03-11",
    "2010-05-09",
    "2010-05-10",
    "2010-12-21",
    "2013-03-13",
    "2014-09-17",
    "2020-03-15",
})

print("=" * 100)
print("1. TEXT AVAILABILITY IN REVIEW REGISTRY")
print("=" * 100)
text_candidates = [
    c for c in review.columns
    if any(x in c.lower() for x in ["text", "content", "body"])
]
print("Potential text columns:", text_candidates)
if "review_text_available" in review.columns:
    print(review["review_text_available"].value_counts(dropna=False).to_string())

for name in ["github", "official"]:
    df = datasets[name]
    print(f"\n{name.upper()} columns:")
    print(list(df.columns))
    print(f"Rows: {len(df)}")

print("\n" + "=" * 100)
print("2. UNRESOLVED DOCUMENTS — MATCHING SOURCE TEXT")
print("=" * 100)

for date in sorted(target_dates):
    candidates = unresolved.loc[
        pd.to_datetime(unresolved[date_col], errors="coerce")
          .dt.strftime("%Y-%m-%d").eq(date)
    ]
    if candidates.empty:
        continue

    print(f"\n{'=' * 90}\nDATE: {date}\n{'=' * 90}")

    for _, row in candidates.iterrows():
        print("\nROLE REVIEW RECORD")
        print("Document ID:", value(row, find_col(review, ["document_id"])))
        print("Title:", value(row, title_col))
        print("Proposal reason:", value(row, reason_col))
        print("Candidate classification:",
              value(row, find_col(review, ["review_candidate_classification"])))

    for name in ["github", "official"]:
        src = datasets[name]
        if src.empty:
            continue

        src_date_col = find_col(
            src, ["publication_date", "document_date", "source_filename_date",
                  "filename_date", "date"]
        )
        src_text_col = find_col(
            src, ["clean_text", "normalized_text", "raw_text", "text", "content"]
        )
        src_title_col = find_col(
            src, ["title", "page_title", "original_filename", "filename"]
        )

        if not src_date_col or not src_text_col:
            print(f"\n{name}: date/text columns not identified.")
            continue

        matches = src.loc[
            src.apply(lambda r: normalized_date(r, src_date_col), axis=1).eq(date)
        ]

        if matches.empty:
            continue

        print(f"\n--- {name.upper()} SOURCE MATCHES: {len(matches)} ---")
        for _, source_row in matches.iterrows():
            text = value(source_row, src_text_col)
            print("\nSource title:", value(source_row, src_title_col))
            print("Text length:", len(text))
            print("Text preview:")
            print(text[:2200] if text else "[NO TEXT]")
            if len(text) > 2200:
                print("[TRUNCATED]")

print("\n" + "=" * 100)
print("INSPECTION COMPLETE — NO SOURCE DATA MODIFIED")
print("=" * 100)
