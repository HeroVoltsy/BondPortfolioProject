from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "data/processed/fomc/reconciliation"

FILES = [
    "communication_documents.csv",
    "document_event_linkage.csv",
    "github_only_dates.csv",
    "monetary_events.csv",
    "reconciliation_audit.csv",
    "usmpd_dates_missing_from_archive.csv",
]

def section(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)

for filename in FILES:
    path = BASE / filename
    section(filename)

    if not path.exists():
        print("MISSING FILE:", path)
        continue

    df = pd.read_csv(path, low_memory=False)
    print("Rows:", len(df))
    print("Columns:", len(df.columns))
    print("Column names:", df.columns.tolist())

    print("\nMissing values:")
    missing = df.isna().sum()
    print(missing[missing > 0].to_string() if missing.any() else "None")

    print("\nFirst 3 rows:")
    print(df.head(3).to_string(index=False))

    # Check likely identifier columns.
    id_cols = [
        c for c in df.columns
        if c.lower() in {
            "document_id", "event_id", "linkage_id",
            "source_document_id", "usmpd_event_id"
        }
    ]

    for col in id_cols:
        print(
            f"\n{col}: unique={df[col].nunique(dropna=True)}, "
            f"missing={df[col].isna().sum()}"
        )

    # Check repeated full rows.
    print("\nExact duplicate rows:", df.duplicated().sum())

# Detailed linkage diagnostics.
section("LINKAGE DIAGNOSTICS")

link_path = BASE / "document_event_linkage.csv"
links = pd.read_csv(link_path, low_memory=False)

print("Linkage method counts:")
if "linkage_method" in links:
    print(links["linkage_method"].value_counts(dropna=False).to_string())

print("\nLinkage columns:", links.columns.tolist())

# Identify likely document and event ID fields.
doc_candidates = [
    c for c in links.columns
    if "document" in c.lower() and "id" in c.lower()
]
event_candidates = [
    c for c in links.columns
    if ("event" in c.lower() or "usmpd" in c.lower())
    and "id" in c.lower()
]

for col in doc_candidates + event_candidates:
    print(
        f"\n{col}: unique={links[col].nunique(dropna=True)}, "
        f"missing={links[col].isna().sum()}"
    )

if doc_candidates:
    col = doc_candidates[0]
    counts = links[col].dropna().value_counts()
    print(f"\nDocuments linked more than once using {col}:")
    print(counts[counts > 1].head(30).to_string())

if event_candidates:
    col = event_candidates[0]
    counts = links[col].dropna().value_counts()
    print(f"\nEvents linked more than once using {col}:")
    print(counts[counts > 1].head(30).to_string())

# Print unmatched records.
if "linkage_method" in links:
    unmatched = links[
        links["linkage_method"].astype(str).str.contains(
            "UNMATCHED", case=False, na=False
        )
    ]

    print("\nUnmatched linkage rows:", len(unmatched))
    print(unmatched.to_string(index=False))

    manual = links[
        links["linkage_method"].astype(str).str.contains(
            "MANUAL", case=False, na=False
        )
    ]

    print("\nManual linkage rows:")
    print(manual.to_string(index=False))

section("AUDIT COMPLETE")
