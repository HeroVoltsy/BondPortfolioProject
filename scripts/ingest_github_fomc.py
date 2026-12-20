from pathlib import Path
from datetime import datetime
import hashlib
import re
import json
import pandas as pd

ROOT = Path(__file__).resolve().parent

SOURCE_DIR = ROOT / "data/raw/fomc/statements/statements"
OUTPUT_DIR = ROOT / "data/processed/fomc/reconciliation"

ARCHIVE_INDEX = (
    ROOT / "data/processed/fomc/federal_reserve_archive_index.csv"
)

USMPD_EVENTS = (
    ROOT / "data/processed/fomc/reconciliation/monetary_events.csv"
)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

EXPECTED_DOCUMENTS = 159

# Known discrepancy identified during earlier source reconciliation.
KNOWN_DATE_DISCREPANCIES = {
    "20070618": (
        "Filename date appears inconsistent with the official "
        "Federal Reserve publication date. The document may correspond "
        "to the June 28, 2007 statement. Requires manual verification."
    )
}


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_text(text):
    return hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def read_source_file(path):
    raw_bytes = path.read_bytes()

    attempts = [
        ("utf-8", "strict"),
        ("cp1252", "strict"),
        ("latin-1", "strict"),
    ]

    for encoding, errors in attempts:
        try:
            text = raw_bytes.decode(encoding, errors=errors)
            return raw_bytes, text, encoding, "OK"
        except UnicodeDecodeError:
            continue

    text = raw_bytes.decode("utf-8", errors="replace")
    return raw_bytes, text, "utf-8", "REPLACEMENT_CHARACTERS"


def normalize_text(text):
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\x00", "")

    # Normalize whitespace without removing paragraph boundaries.
    lines = [
        re.sub(r"[ \t]+", " ", line).strip()
        for line in text.splitlines()
    ]

    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)

    return cleaned.strip()


def extract_filename_date(filename):
    match = re.match(r"^(\d{8})\.txt$", filename)

    if not match:
        return None, "INVALID_FILENAME"

    date_string = match.group(1)

    try:
        parsed = datetime.strptime(date_string, "%Y%m%d")
        return parsed.strftime("%Y-%m-%d"), "VALID"
    except ValueError:
        return None, "INVALID_DATE"


def count_words(text):
    return len(re.findall(r"\b[\w'-]+\b", text))


def classify_quality(text, word_count, encoding_status):
    flags = []

    if not text.strip():
        flags.append("EMPTY")

    if word_count < 100:
        flags.append("VERY_SHORT")
    elif word_count < 200:
        flags.append("SHORT")

    if word_count < 100 and not text.strip():
        flags.append("NO_TEXT")

    if encoding_status != "OK":
        flags.append("ENCODING_REVIEW")

    # Preliminary indicators only; not automatic exclusion criteria.
    lower = text.lower()

    policy_terms = [
        "federal open market committee",
        "fomc",
        "federal funds",
        "reserve positions",
        "monetary policy",
        "economic activity",
        "inflation",
        "discount rate",
        "target range",
        "open market operations",
    ]

    if not any(term in lower for term in policy_terms):
        flags.append("LOW_POLICY_CONTENT")

    if not flags:
        return "PASS"

    return "|".join(flags)


def load_date_set(path, date_column):
    if not path.exists():
        print(f"WARNING: Missing reference file: {path}")
        return set()

    df = pd.read_csv(path)

    if date_column not in df.columns:
        raise ValueError(
            f"Column '{date_column}' not found in {path}. "
            f"Available columns: {list(df.columns)}"
        )

    dates = pd.to_datetime(
        df[date_column],
        errors="coerce"
    ).dropna()

    return set(dates.dt.strftime("%Y-%m-%d"))


def main():
    print("=" * 78)
    print("POLARIS — GITHUB FOMC CORPUS INGESTION AND QUALITY AUDIT")
    print("=" * 78)

    if not SOURCE_DIR.exists():
        raise FileNotFoundError(
            f"GitHub source directory not found: {SOURCE_DIR}"
        )

    files = sorted(SOURCE_DIR.glob("*.txt"))

    # Only accept exact YYYYMMDD.txt filenames.
    dated_files = [
        path for path in files
        if re.match(r"^\d{8}\.txt$", path.name)
    ]

    print(f"\nSource directory: {SOURCE_DIR}")
    print(f"Date-named text files found: {len(dated_files)}")
    print(f"Expected documents: {EXPECTED_DOCUMENTS}")

    if len(dated_files) != EXPECTED_DOCUMENTS:
        print(
            "\nWARNING: Discovered document count differs from "
            "the expected 159. Investigate before treating the "
            "ingestion as complete."
        )

    archive_dates = load_date_set(
        ARCHIVE_INDEX,
        "publication_date"
    )

    event_dates = load_date_set(
        USMPD_EVENTS,
        "Date"
    )

    records = []

    for i, path in enumerate(dated_files, start=1):
        filename_date, filename_status = extract_filename_date(
            path.name
        )

        raw_bytes, raw_text, encoding, encoding_status = (
            read_source_file(path)
        )

        clean_text = normalize_text(raw_text)
        word_count = count_words(clean_text)

        raw_hash = sha256_bytes(raw_bytes)
        clean_hash = sha256_text(clean_text)

        discrepancy_reason = KNOWN_DATE_DISCREPANCIES.get(
            path.stem
        )

        quality_status = classify_quality(
            clean_text,
            word_count,
            encoding_status
        )

        if discrepancy_reason:
            quality_status += "|REVIEW_DATE_DISCREPANCY"

        if filename_status != "VALID":
            quality_status += "|INVALID_FILENAME_DATE"

        archive_match = (
            filename_date in archive_dates
            if filename_date else False
        )

        event_match = (
            filename_date in event_dates
            if filename_date else False
        )

        record = {
            "document_id": f"GITHUB_{path.stem}",
            "source_record_id": f"GITHUB_{path.stem}",
            "source_type": "GITHUB_SECONDARY_CORPUS",
            "source_path": str(path.relative_to(ROOT)),
            "source_filename": path.name,
            "source_filename_date": filename_date,
            "publication_date": None,
            "document_date": filename_date,
            "date_correction_applied": False,
            "date_correction_reason": discrepancy_reason,
            "filename_date_status": filename_status,
            "archive_date_match": archive_match,
            "usmpd_event_date_match": event_match,
            "encoding": encoding,
            "encoding_status": encoding_status,
            "raw_byte_count": len(raw_bytes),
            "word_count": word_count,
            "char_count": len(clean_text),
            "raw_text_sha256": raw_hash,
            "clean_text_sha256": clean_hash,
            "quality_status": quality_status,
            "text_available": bool(clean_text),
            "clean_text": clean_text,
        }

        records.append(record)

        if i % 25 == 0 or i == len(dated_files):
            print(
                f"Processed {i}/{len(dated_files)} documents"
            )

    df = pd.DataFrame(records)

    # Preserve full text in a separate corpus file.
    corpus_path = OUTPUT_DIR / "github_secondary_corpus.csv"
    manifest_path = OUTPUT_DIR / "github_ingestion_manifest.csv"
    audit_path = OUTPUT_DIR / "github_quality_audit.csv"

    df.to_csv(corpus_path, index=False)

    manifest_columns = [
        "document_id",
        "source_record_id",
        "source_type",
        "source_path",
        "source_filename",
        "source_filename_date",
        "document_date",
        "filename_date_status",
        "archive_date_match",
        "usmpd_event_date_match",
        "encoding",
        "encoding_status",
        "raw_byte_count",
        "word_count",
        "char_count",
        "raw_text_sha256",
        "clean_text_sha256",
        "quality_status",
        "text_available",
    ]

    df[manifest_columns].to_csv(
        manifest_path,
        index=False
    )

    # Aggregate quality indicators.
    df["has_quality_flag"] = (
        df["quality_status"] != "PASS"
    )

    audit = {
        "metric": [
            "documents_discovered",
            "documents_ingested",
            "unique_document_ids",
            "unique_filename_dates",
            "duplicate_filename_dates",
            "documents_with_text",
            "empty_documents",
            "total_words",
            "mean_word_count",
            "median_word_count",
            "minimum_word_count",
            "maximum_word_count",
            "documents_under_100_words",
            "documents_under_200_words",
            "documents_with_quality_flags",
            "encoding_review_documents",
            "known_date_discrepancies",
            "dates_matching_fed_archive",
            "dates_matching_usmpd",
            "dates_matching_neither",
        ],
        "value": [
            len(df),
            int(df["text_available"].sum()),
            df["document_id"].nunique(),
            df["source_filename_date"].nunique(),
            int(
                df["source_filename_date"].duplicated().sum()
            ),
            int(df["text_available"].sum()),
            int((df["word_count"] == 0).sum()),
            int(df["word_count"].sum()),
            round(df["word_count"].mean(), 2),
            round(df["word_count"].median(), 2),
            int(df["word_count"].min()),
            int(df["word_count"].max()),
            int((df["word_count"] < 100).sum()),
            int((df["word_count"] < 200).sum()),
            int(df["has_quality_flag"].sum()),
            int(
                (df["encoding_status"] != "OK").sum()
            ),
            int(df["date_correction_reason"].notna().sum()),
            int(df["archive_date_match"].sum()),
            int(df["usmpd_event_date_match"].sum()),
            int(
                (
                    ~df["archive_date_match"]
                    & ~df["usmpd_event_date_match"]
                ).sum()
            ),
        ],
    }

    pd.DataFrame(audit).to_csv(
        audit_path,
        index=False
    )

    print("\n" + "=" * 78)
    print("INGESTION SUMMARY")
    print("=" * 78)

    print(f"Documents ingested: {len(df)}")
    print(f"Documents with text: {df['text_available'].sum()}")
    print(f"Total words: {df['word_count'].sum():,}")
    print(f"Mean words/document: {df['word_count'].mean():.2f}")
    print(f"Median words/document: {df['word_count'].median():.0f}")

    print("\nQUALITY STATUS")
    print(
        df["quality_status"]
        .value_counts(dropna=False)
        .to_string()
    )

    print("\nENCODING STATUS")
    print(
        df["encoding_status"]
        .value_counts(dropna=False)
        .to_string()
    )

    print("\nDATE RECONCILIATION")
    print(
        "Matches Federal Reserve archive:",
        int(df["archive_date_match"].sum())
    )
    print(
        "Matches USMPD:",
        int(df["usmpd_event_date_match"].sum())
    )

    print("\nFLAGGED DOCUMENTS")
    flagged = df[
        df["has_quality_flag"]
    ][[
        "source_filename",
        "source_filename_date",
        "word_count",
        "encoding_status",
        "quality_status",
    ]]

    if flagged.empty:
        print("No flagged documents.")
    else:
        print(flagged.to_string(index=False))

    print("\nOUTPUT FILES")
    print(corpus_path)
    print(manifest_path)
    print(audit_path)

    print("\nSOURCE INTEGRITY")
    print("Original source files were read only.")
    print("No original files were modified.")

    print("\n" + "=" * 78)
    print("INGESTION COMPLETE")
    print("=" * 78)


if __name__ == "__main__":
    main()
