import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent

CANONICAL = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
USMPD = ROOT / "data/processed/usmpd/statements.csv"
GITHUB_DIR = ROOT / "data/raw/fomc/statements"
OUTPUT = ROOT / "data/processed/fomc/document_classification_review.csv"

df = pd.read_csv(CANONICAL).fillna("")

# Normalize dates.
df["publication_date"] = pd.to_datetime(
    df["publication_date"], errors="coerce"
).dt.strftime("%Y-%m-%d")

df["publication_date"] = df["publication_date"].fillna("")

# Detect duplicate publication dates.
df["duplicate_publication_date"] = (
    df["publication_date"].duplicated(keep=False)
)

# Build USMPD date reference.
usmpd_dates = set()

if USMPD.exists():
    events = pd.read_csv(USMPD).fillna("")

    date_col = next(
        (c for c in events.columns if c.lower() in
         {"date", "publication_date", "event_date"}),
        None
    )

    if date_col:
        parsed = pd.to_datetime(events[date_col], errors="coerce")
        usmpd_dates = set(parsed.dropna().dt.strftime("%Y-%m-%d"))
    else:
        print("WARNING: Could not identify USMPD date column.")

# Build original GitHub corpus date reference.
github_dates = set()

if GITHUB_DIR.exists():
    for path in GITHUB_DIR.glob("*.txt"):
        match = re.search(r"(\d{8})", path.stem)

        if match:
            date = pd.to_datetime(
                match.group(1), format="%Y%m%d", errors="coerce"
            )

            if not pd.isna(date):
                github_dates.add(date.strftime("%Y-%m-%d"))

# Candidate indicators. These are flags, not final classifications.
def classify_indicators(row):
    title = str(row.get("page_title", "")).lower()
    text = str(row.get("clean_text", "")).lower()
    url = str(row.get("source_url", "")).lower()
    combined = f"{title} {text[:2500]} {url}"

    return {
        "mentions_fomc": bool(re.search(r"\bfomc\b", combined)),
        "mentions_statement": bool(re.search(r"\bstatement\b", combined)),
        "mentions_minutes": bool(re.search(r"\bminutes\b", combined)),
        "mentions_press_conference": bool(
            re.search(r"press conference|transcript", combined)
        ),
        "mentions_emergency_action": bool(
            re.search(
                r"unscheduled|conference call|emergency|liquidity|"
                r"financial markets|discount rate",
                combined
            )
        ),
        "mentions_implementation": bool(
            re.search(
                r"implementation note|implementation of monetary policy",
                combined
            )
        ),
        "mentions_asset_purchases": bool(
            re.search(
                r"treasury securities|mortgage-backed securities|"
                r"asset purchases|large-scale asset",
                combined
            )
        ),
    }

indicators = pd.DataFrame(
    [classify_indicators(row) for _, row in df.iterrows()]
)

df = pd.concat([df, indicators], axis=1)

df["usmpd_date_match"] = df["publication_date"].isin(usmpd_dates)
df["github_date_match"] = df["publication_date"].isin(github_dates)

df["short_document_flag"] = pd.to_numeric(
    df["word_count_clean"], errors="coerce"
).lt(150)

# Preserve all existing source fields, then append review fields.
review_columns = [
    "publication_date",
    "document_date",
    "page_title",
    "word_count_raw",
    "word_count_clean",
    "quality_status",
    "source_url",
    "duplicate_publication_date",
    "usmpd_date_match",
    "github_date_match",
    "short_document_flag",
    "mentions_fomc",
    "mentions_statement",
    "mentions_minutes",
    "mentions_press_conference",
    "mentions_emergency_action",
    "mentions_implementation",
    "mentions_asset_purchases",
]

review = df[review_columns].copy()

# These are deliberately blank for manual verification.
review["verified_document_type"] = ""
review["verification_status"] = ""
review["review_notes"] = ""

review = review.sort_values(
    ["publication_date", "page_title"]
)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
review.to_csv(OUTPUT, index=False)

print("=" * 78)
print("DOCUMENT CLASSIFICATION REVIEW")
print("=" * 78)
print("Records:", len(review))
print("Duplicate-date records:",
      int(review["duplicate_publication_date"].sum()))
print("USMPD date matches:", int(review["usmpd_date_match"].sum()))
print("GitHub date matches:", int(review["github_date_match"].sum()))
print("Short documents:", int(review["short_document_flag"].sum()))

print("\nCandidate indicator counts:")
for col in [
    "mentions_fomc",
    "mentions_statement",
    "mentions_minutes",
    "mentions_press_conference",
    "mentions_emergency_action",
    "mentions_implementation",
    "mentions_asset_purchases",
]:
    print(f"{col}: {int(review[col].sum())}")

print("\nSaved:", OUTPUT)
print("\nNo document has been automatically accepted or rejected.")
