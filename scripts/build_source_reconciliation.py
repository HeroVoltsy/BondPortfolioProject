from pathlib import Path
import hashlib
import re
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent

CANONICAL = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
ARCHIVE = ROOT / "data/processed/fomc/federal_reserve_archive_index.csv"
USMPD = ROOT / "data/processed/usmpd/monetary_events.csv"
GITHUB_DIR = ROOT / "data/raw/fomc/statements/statements"

OUT = ROOT / "data/processed/fomc/reconciliation"
OUT.mkdir(parents=True, exist_ok=True)

# Verified publication-date corrections.
# Preserve the original source/filename date in separate fields.
DATE_CORRECTIONS = {
    "2007-06-18": {
        "publication_date": "2007-06-28",
        "reason": "Official Federal Reserve page identifies June 28, 2007 as release date.",
        "evidence_url": (
            "https://www.federalreserve.gov/newsevents/pressreleases/"
            "monetary20070618a.htm"
        ),
    }
}

# Explicit event-to-document relationships where event date != publication date.
# These are evidence-backed candidates, not general date-matching rules.
MANUAL_EVENT_LINKS = {
    "2019-10-04": {
        "publication_date": "2019-10-11",
        "reason": (
            "Federal Reserve 2019 historical FOMC record identifies "
            "the statement as released October 11, 2019."
        ),
        "evidence_url": (
            "https://www.federalreserve.gov/newsevents/pressreleases/"
            "monetary20191011a.htm"
        ),
    }
}


def norm_col(value):
    return re.sub(r"[^a-z0-9]", "", str(value).lower())


def find_col(df, candidates, required=True):
    lookup = {norm_col(c): c for c in df.columns}
    for candidate in candidates:
        key = norm_col(candidate)
        if key in lookup:
            return lookup[key]

    if required:
        raise ValueError(
            f"Could not find any of {candidates}. "
            f"Available columns: {list(df.columns)}"
        )
    return None


def as_date(value):
    if pd.isna(value):
        return None
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.strftime("%Y-%m-%d")


def sha256_text(text):
    text = str(text or "")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def classify_document(text, title=""):
    """
    Conservative document-type classification.
    Keep the original text and do not use this classification
    as an automatic inclusion/exclusion decision.
    """
    t = f"{title}\n{text}".lower()

    if "statement on longer-run goals" in t or "monetary policy strategy" in t:
        return "POLICY_FRAMEWORK"

    if "monetary policy implementation" in t:
        return "POLICY_IMPLEMENTATION"

    if "liquidity swap" in t or "swap facilities" in t:
        return "LIQUIDITY_SWAP_ANNOUNCEMENT"

    if "providing liquidity" in t or "liquidity to facilitate" in t:
        return "LIQUIDITY_ANNOUNCEMENT"

    if "discount rate" in t and (
        "reserve positions" in t or "federal open market committee" in t
    ):
        return "POLICY_ACTION_WITH_DISCOUNT_RATE"

    if "federal open market committee decided" in t:
        return "FOMC_POLICY_STATEMENT"

    if "fomc" in t and "statement" in t:
        return "FOMC_COMMUNICATION_OTHER"

    if "central bank" in t and (
        "interest rate" in t or "policy rate" in t
    ):
        return "COORDINATED_CENTRAL_BANK_ANNOUNCEMENT"

    return "OTHER_FEDERAL_RESERVE_COMMUNICATION"


def read_csv(path, label):
    if not path.exists():
        raise FileNotFoundError(f"{label} not found: {path}")
    df = pd.read_csv(path, low_memory=False)
    print(f"{label}: {len(df):,} rows | {len(df.columns)} columns")
    return df


# ---------------------------------------------------------------------
# 1. LOAD CANONICAL FED DOCUMENTS
# ---------------------------------------------------------------------

canonical = read_csv(CANONICAL, "Canonical FOMC corpus")

pub_col = find_col(canonical, ["publication_date", "date"])
doc_date_col = find_col(
    canonical, ["document_date", "publication_date"], required=False
)
text_col = find_col(canonical, ["clean_text", "text", "raw_text"])
url_col = find_col(canonical, ["source_url", "url"], required=False)
title_col = find_col(canonical, ["page_title", "title"], required=False)
type_col = find_col(canonical, ["document_type"], required=False)
quality_col = find_col(canonical, ["quality_status"], required=False)
canonical_file_col = find_col(
    canonical, ["canonical_text_file"], required=False
)

documents = []

for i, row in canonical.iterrows():
    text = "" if pd.isna(row[text_col]) else str(row[text_col])
    publication_date = as_date(row[pub_col])
    document_date = (
        as_date(row[doc_date_col])
        if doc_date_col and pd.notna(row[doc_date_col])
        else publication_date
    )

    title = (
        str(row[title_col])
        if title_col and pd.notna(row[title_col])
        else ""
    )

    source_url = (
        str(row[url_col])
        if url_col and pd.notna(row[url_col])
        else ""
    )

    documents.append({
        "source_record_id": f"FED_CANON_{i + 1:04d}",
        "source_type": "FED_OFFICIAL_CANONICAL",
        "source_path": (
            str(row[canonical_file_col])
            if canonical_file_col and pd.notna(row[canonical_file_col])
            else ""
        ),
        "source_filename_date": None,
        "publication_date": publication_date,
        "document_date": document_date,
        "date_correction_applied": False,
        "date_correction_reason": "",
        "title": title,
        "source_url": source_url,
        "document_type": (
            str(row[type_col])
            if type_col and pd.notna(row[type_col])
            else classify_document(text, title)
        ),
        "quality_status": (
            str(row[quality_col])
            if quality_col and pd.notna(row[quality_col])
            else ""
        ),
        "word_count": len(text.split()),
        "text_available": bool(text.strip()),
        "text": text,
        "text_sha256": sha256_text(text),
    })


# ---------------------------------------------------------------------
# 2. LOAD ORIGINAL GITHUB STATEMENT FILES
# ---------------------------------------------------------------------

github_files = sorted(GITHUB_DIR.glob("*.txt"))

for path in github_files:
    match = re.search(r"(\d{8})", path.stem)
    if not match:
        continue

    filename_date = pd.to_datetime(
        match.group(1), format="%Y%m%d"
    ).strftime("%Y-%m-%d")

    text = path.read_text(encoding="utf-8", errors="replace")
    correction = DATE_CORRECTIONS.get(filename_date)

    publication_date = (
        correction["publication_date"]
        if correction
        else filename_date
    )

    documents.append({
        "source_record_id": f"GITHUB_{path.stem}",
        "source_type": "GITHUB_SECONDARY_CORPUS",
        "source_path": str(path.relative_to(ROOT)),
        "source_filename_date": filename_date,
        "publication_date": publication_date,
        "document_date": filename_date,
        "date_correction_applied": bool(correction),
        "date_correction_reason": (
            correction["reason"] if correction else ""
        ),
        "title": path.stem,
        "source_url": (
            "https://github.com/fomc/statements"
        ),
        "document_type": classify_document(text, path.stem),
        "quality_status": (
            "REVIEW_DATE_DISCREPANCY" if correction else ""
        ),
        "word_count": len(text.split()),
        "text_available": bool(text.strip()),
        "text": text,
        "text_sha256": sha256_text(text),
    })


# ---------------------------------------------------------------------
# 3. ADD VERIFIED OFFICIAL DOCUMENT REFERENCE NOT IN THE INDEX
# ---------------------------------------------------------------------

# The October 11, 2019 statement is linked to the October 4 event.
# The official URL and publication date are recorded here, but the
# document text is not fabricated or silently downloaded.
manual_2019 = {
    "source_record_id": "FED_MANUAL_20191011_IMPLEMENTATION",
    "source_type": "FED_OFFICIAL_MANUAL_REFERENCE",
    "source_path": "",
    "source_filename_date": None,
    "publication_date": "2019-10-11",
    "document_date": "2019-10-11",
    "date_correction_applied": False,
    "date_correction_reason": "",
    "title": "Statement Regarding Monetary Policy Implementation",
    "source_url": MANUAL_EVENT_LINKS["2019-10-04"]["evidence_url"],
    "document_type": "POLICY_IMPLEMENTATION",
    "quality_status": "TEXT_NOT_YET_INGESTED",
    "word_count": None,
    "text_available": False,
    "text": "",
    "text_sha256": "",
}
documents.append(manual_2019)

docs = pd.DataFrame(documents)

# A document ID groups exact text copies across source repositories.
# Source records remain separate so provenance is never lost.
hash_to_id = {}
doc_ids = []

for _, row in docs.iterrows():
    h = row["text_sha256"]
    if h and h not in hash_to_id:
        hash_to_id[h] = f"DOC_{len(hash_to_id) + 1:04d}"

    if h:
        doc_ids.append(hash_to_id[h])
    else:
        doc_ids.append(f"DOC_META_{len(doc_ids) + 1:04d}")

docs.insert(0, "document_id", doc_ids)

# Remove full text from the primary metadata table.
# Retain a separate text file for reproducible NLP ingestion.
text_dir = OUT / "document_text"
text_dir.mkdir(exist_ok=True)

for _, row in docs.iterrows():
    if row["text_available"]:
        filename = f"{row['source_record_id']}.txt"
        (text_dir / filename).write_text(
            row["text"], encoding="utf-8"
        )

docs_metadata = docs.drop(columns=["text"])
docs_metadata.to_csv(
    OUT / "communication_documents.csv", index=False
)


# ---------------------------------------------------------------------
# 4. LOAD USMPD EVENT TABLE
# ---------------------------------------------------------------------

events = read_csv(USMPD, "USMPD monetary events")

event_date_col = find_col(events, ["Date", "event_date"])
event_time_col = find_col(
    events, ["date_time", "event_time"], required=False
)
unscheduled_col = find_col(
    events, ["Unscheduled", "unscheduled"], required=False
)

events = events.copy()
events.insert(
    0,
    "event_id",
    [f"USMPD_EVENT_{i + 1:04d}" for i in range(len(events))]
)

events["event_date_normalized"] = events[event_date_col].map(as_date)

if event_time_col:
    events["event_timestamp_original"] = events[event_time_col].astype(str)
else:
    events["event_timestamp_original"] = ""

if unscheduled_col:
    events["unscheduled_original"] = events[unscheduled_col]
else:
    events["unscheduled_original"] = None

events.to_csv(OUT / "monetary_events.csv", index=False)


# ---------------------------------------------------------------------
# 5. DOCUMENT-EVENT LINKAGE
# ---------------------------------------------------------------------

linkages = []
matched_doc_records = set()
matched_event_ids = set()


def add_link(event, doc, method, confidence, reason):
    linkages.append({
        "event_id": event["event_id"],
        "event_date": event["event_date_normalized"],
        "document_id": doc["document_id"],
        "source_record_id": doc["source_record_id"],
        "document_publication_date": doc["publication_date"],
        "document_filename_date": doc["source_filename_date"],
        "linkage_method": method,
        "linkage_confidence": confidence,
        "linkage_reason": reason,
    })
    matched_doc_records.add(doc["source_record_id"])
    matched_event_ids.add(event["event_id"])


for _, event in events.iterrows():
    event_date = event["event_date_normalized"]
    if not event_date:
        continue

    # A. Exact publication-date matches.
    exact = docs[docs["publication_date"] == event_date]

    for _, doc in exact.iterrows():
        add_link(
            event,
            doc,
            "EXACT_PUBLICATION_DATE",
            "HIGH_DATE_MATCH",
            "Document publication date equals USMPD event date; "
            "date match alone does not establish causality."
        )

    # B. Filename-date-only matches, where publication date differs.
    filename_matches = docs[
        (docs["source_filename_date"] == event_date)
        & (docs["publication_date"] != event_date)
    ]

    for _, doc in filename_matches.iterrows():
        add_link(
            event,
            doc,
            "SOURCE_FILENAME_DATE_ONLY",
            "LOW",
            "Original filename date matches event date, but "
            "document publication date differs."
        )

    # C. Explicit, evidence-backed event/publication date linkage.
    manual = MANUAL_EVENT_LINKS.get(event_date)

    if manual:
        manual_docs = docs[
            (docs["publication_date"] == manual["publication_date"])
            & (docs["source_url"] == manual["evidence_url"])
        ]

        for _, doc in manual_docs.iterrows():
            add_link(
                event,
                doc,
                "MANUAL_VERIFIED_DATE_LINK",
                "HIGH_DOCUMENTED_RELATION",
                manual["reason"]
            )


# D. Keep unmatched events explicitly.
for _, event in events.iterrows():
    if event["event_id"] not in matched_event_ids:
        linkages.append({
            "event_id": event["event_id"],
            "event_date": event["event_date_normalized"],
            "document_id": None,
            "source_record_id": None,
            "document_publication_date": None,
            "document_filename_date": None,
            "linkage_method": "UNMATCHED_EVENT",
            "linkage_confidence": "UNMATCHED",
            "linkage_reason": (
                "No document matched under the current date rules. "
                "This is not evidence that no communication exists."
            ),
        })


# E. Keep unmatched documents explicitly.
for _, doc in docs.iterrows():
    if doc["source_record_id"] not in matched_doc_records:
        linkages.append({
            "event_id": None,
            "event_date": None,
            "document_id": doc["document_id"],
            "source_record_id": doc["source_record_id"],
            "document_publication_date": doc["publication_date"],
            "document_filename_date": doc["source_filename_date"],
            "linkage_method": "UNMATCHED_DOCUMENT",
            "linkage_confidence": "UNMATCHED",
            "linkage_reason": (
                "No USMPD event matched under the current date rules."
            ),
        })


linkage_df = pd.DataFrame(linkages)
linkage_df.to_csv(
    OUT / "document_event_linkage.csv", index=False
)


# ---------------------------------------------------------------------
# 6. ARCHIVE INDEX RECONCILIATION
# ---------------------------------------------------------------------

archive = read_csv(ARCHIVE, "Federal Reserve archive index")

archive_date_col = find_col(
    archive, ["publication_date", "date"]
)

archive["publication_date_normalized"] = (
    archive[archive_date_col].map(as_date)
)

archive_dates = set(
    archive["publication_date_normalized"].dropna()
)

github_dates = set(
    docs.loc[
        docs["source_type"] == "GITHUB_SECONDARY_CORPUS",
        "source_filename_date"
    ].dropna()
)

event_dates = set(events["event_date_normalized"].dropna())

github_only_dates = sorted(github_dates - archive_dates)
event_without_archive_dates = sorted(event_dates - archive_dates)

# ---------------------------------------------------------------------
# 7. AUDIT AND SUMMARY
# ---------------------------------------------------------------------

audit_rows = [
    ("official_archive_index_rows", len(archive)),
    ("official_archive_unique_dates", len(archive_dates)),
    ("canonical_document_records", int(
        (docs["source_type"] == "FED_OFFICIAL_CANONICAL").sum()
    )),
    ("github_document_records", int(
        (docs["source_type"] == "GITHUB_SECONDARY_CORPUS").sum()
    )),
    ("all_document_source_records", len(docs)),
    ("unique_text_document_ids", docs["document_id"].nunique()),
    ("USMPD_event_rows", len(events)),
    ("USMPD_unique_event_dates", len(event_dates)),
    ("github_filename_dates_missing_from_archive", len(github_only_dates)),
    ("USMPD_event_dates_missing_from_archive", len(event_without_archive_dates)),
    ("linkage_rows", len(linkage_df)),
    ("unmatched_event_rows", int(
        (linkage_df["linkage_method"] == "UNMATCHED_EVENT").sum()
    )),
    ("unmatched_document_rows", int(
        (linkage_df["linkage_method"] == "UNMATCHED_DOCUMENT").sum()
    )),
]

if unscheduled_col:
    unscheduled_values = (
        events["unscheduled_original"]
        .astype(str).str.strip().str.lower()
    )
    unscheduled_count = unscheduled_values.isin(
        ["1", "true", "yes", "y"]
    ).sum()
    audit_rows.append(
        ("USMPD_unscheduled_event_rows", int(unscheduled_count))
    )

audit = pd.DataFrame(audit_rows, columns=["metric", "value"])
audit.to_csv(OUT / "reconciliation_audit.csv", index=False)

pd.DataFrame({
    "github_filename_date_missing_from_archive": github_only_dates
}).to_csv(OUT / "github_only_dates.csv", index=False)

pd.DataFrame({
    "USMPD_event_date_missing_from_archive": event_without_archive_dates
}).to_csv(OUT / "usmpd_dates_missing_from_archive.csv", index=False)


# ---------------------------------------------------------------------
# 8. PRINT DIAGNOSTICS
# ---------------------------------------------------------------------

print("\n" + "=" * 78)
print("POLARIS SOURCE RECONCILIATION")
print("=" * 78)

print("\nDOCUMENT SOURCES")
print(docs["source_type"].value_counts(dropna=False).to_string())

print("\nDOCUMENT TYPES")
print(docs["document_type"].value_counts(dropna=False).to_string())

print("\nUSMPD EVENTS")
print(f"Rows: {len(events)}")
print(f"Unique event dates: {len(event_dates)}")

if unscheduled_col:
    print(f"Unscheduled rows: {unscheduled_count}")

print("\nDATE RECONCILIATION")
print(f"GitHub dates absent from archive index: {len(github_only_dates)}")
print(f"USMPD dates absent from archive index: {len(event_without_archive_dates)}")

print("\nGITHUB-ONLY DATES")
for date in github_only_dates:
    print(" ", date)

print("\nUSMPD DATES ABSENT FROM ARCHIVE INDEX")
for date in event_without_archive_dates:
    print(" ", date)

print("\nLINKAGE")
print(linkage_df["linkage_method"].value_counts().to_string())

print("\nOUTPUT FILES")
for path in sorted(OUT.glob("*.csv")):
    print(f"  {path.relative_to(ROOT)}")

print("\nCompleted. Original source files were not modified.")
