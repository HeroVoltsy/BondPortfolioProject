from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "data/processed/fomc/reconciliation"

docs = pd.read_csv(
    BASE / "communication_documents.csv",
    low_memory=False
)

links = pd.read_csv(
    BASE / "document_event_linkage.csv",
    low_memory=False
)

events = pd.read_csv(
    BASE / "monetary_events.csv",
    low_memory=False
)

def section(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)

# 1. Multiple documents linked to the same event.
section("EVENTS WITH MULTIPLE LINKED DOCUMENTS")

matched = links.dropna(subset=["event_id", "document_id"])

counts = (
    matched.groupby("event_id")
    .agg(
        linked_documents=("document_id", "nunique"),
        linkage_rows=("document_id", "size"),
        event_date=("event_date", "first"),
    )
    .query("linked_documents > 1")
    .sort_values(
        ["linked_documents", "event_date"],
        ascending=[False, True]
    )
)

print("Events with multiple documents:", len(counts))
print(counts.to_string())

# Show every linked document for these events.
if not counts.empty:
    multi = matched[
        matched["event_id"].isin(counts.index)
    ].merge(
        docs,
        on="document_id",
        how="left",
        suffixes=("_link", "_doc")
    )

    cols = [
        c for c in [
            "event_id", "event_date", "document_id",
            "source_record_id_doc", "publication_date",
            "source_filename_date", "document_type",
            "word_count", "title", "linkage_method",
            "linkage_confidence"
        ]
        if c in multi.columns
    ]

    print("\nDetailed multiple-document links:")
    print(multi[cols].to_string(index=False))

# 2. October 2019 exceptional linkage.
section("OCTOBER 2019 MANUAL LINKAGE")

oct_link = links[
    links["linkage_method"].eq("MANUAL_VERIFIED_DATE_LINK")
]

print(oct_link.to_string(index=False))

if not oct_link.empty:
    oct_doc = docs[
        docs["document_id"].isin(oct_link["document_id"])
    ]
    print("\nDocument metadata:")
    print(oct_doc.to_string(index=False))

    oct_event = events[
        events["event_id"].isin(oct_link["event_id"])
    ]
    print("\nEvent metadata:")
    print(oct_event.to_string(index=False))

# 3. Incomplete document metadata.
section("INCOMPLETE DOCUMENT RECORDS")

critical = [
    "source_path",
    "word_count",
    "text_sha256",
]

for col in critical:
    if col in docs:
        bad = docs[docs[col].isna()]
        print(f"\n{col}: {len(bad)} missing")
        if not bad.empty:
            print(
                bad[
                    [
                        c for c in [
                            "document_id", "source_record_id",
                            "source_type", "publication_date",
                            "document_type", col
                        ]
                        if c in bad.columns
                    ]
                ].to_string(index=False)
            )

section("QUALITY STATUS BY SOURCE")

print(
    pd.crosstab(
        docs["source_type"],
        docs["quality_status"].fillna("MISSING"),
        margins=True
    ).to_string()
)

section("DOCUMENT TYPE BY SOURCE")

print(
    pd.crosstab(
        docs["source_type"],
        docs["document_type"],
        margins=True
    ).to_string()
)

section("DIAGNOSTICS COMPLETE")
