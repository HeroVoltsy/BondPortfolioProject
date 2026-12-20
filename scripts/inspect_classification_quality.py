from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data/processed/fomc/reconciliation"

docs = pd.read_csv(
    OUT / "unique_communication_documents.csv",
    low_memory=False
)

events = pd.read_csv(
    OUT / "monetary_events.csv",
    low_memory=False
)

docs["publication_date"] = pd.to_datetime(
    docs["publication_date"], errors="coerce"
)
events["event_date_normalized"] = pd.to_datetime(
    events["event_date_normalized"], errors="coerce"
)

event_dates = set(events["event_date_normalized"].dropna())

docs["exact_event_date_match"] = docs["publication_date"].isin(event_dates)

print("\n" + "=" * 90)
print("1. DOCUMENT CLASSIFICATION DISTRIBUTION")
print("=" * 90)
print(docs["classification_candidate"].value_counts().to_string())

print("\n" + "=" * 90)
print("2. CLASSIFICATION CANDIDATES — TITLE AND EVIDENCE")
print("=" * 90)

for category, group in docs.groupby("classification_candidate"):
    print(f"\n{'-' * 90}")
    print(f"{category}: {len(group)} documents")
    print("-" * 90)

    cols = [
        "document_id",
        "publication_date",
        "title",
        "word_count",
        "classification_evidence",
        "short_document_flag",
    ]

    print(
        group[cols]
        .sort_values("publication_date")
        .to_string(index=False, max_rows=100)
    )

print("\n" + "=" * 90)
print("3. SHORT DOCUMENTS")
print("=" * 90)

short = docs[docs["short_document_flag"] == True]

print("Count:", len(short))
print(
    short[
        ["document_id", "publication_date", "title",
         "classification_candidate", "word_count"]
    ].sort_values("publication_date").to_string(index=False)
)

print("\n" + "=" * 90)
print("4. EVENT DATE COVERAGE")
print("=" * 90)

print("Unique documents:", len(docs))
print("Documents with exact USMPD date:", docs["exact_event_date_match"].sum())
print("Documents without exact USMPD date:", (~docs["exact_event_date_match"]).sum())

print("\nDocuments with no exact event date:")
print(
    docs.loc[
        ~docs["exact_event_date_match"],
        ["document_id", "publication_date", "title",
         "classification_candidate", "word_count"]
    ].sort_values("publication_date").to_string(index=False)
)

print("\n" + "=" * 90)
print("5. EVENT DATE MULTIPLICITY")
print("=" * 90)

matched = docs[docs["exact_event_date_match"]]
multiplicity = matched.groupby("publication_date").size()

print("Matched documents:", len(matched))
print("Matched unique dates:", multiplicity.size)
print("Dates with multiple documents:", int((multiplicity > 1).sum()))

print("\nMultiple-document dates:")
print(multiplicity[multiplicity > 1].to_string())

print("\nAUDIT COMPLETE")
