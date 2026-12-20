from pathlib import Path
import pandas as pd

BASE = Path("data/processed/fomc/reconciliation")

INPUT = BASE / "document_role_review.csv"
OUTPUT = BASE / "document_role_registry_v2.csv"
AUDIT = BASE / "document_role_registry_v2_audit.csv"

df = pd.read_csv(INPUT, low_memory=False)

required = {
    "document_id",
    "publication_date",
    "review_source_type",
    "document_role_proposed",
}

missing = required - set(df.columns)
if missing:
    raise ValueError(f"Missing columns: {sorted(missing)}")

if df["document_id"].duplicated().any():
    raise ValueError("Duplicate document IDs detected.")

df["_date"] = pd.to_datetime(
    df["publication_date"],
    format="mixed",
    errors="coerce"
).dt.strftime("%Y-%m-%d")

# All dates confirmed as FOMC policy statements.
statement_dates = {
    "1994-05-17",
    "1994-08-16",
    "1994-11-15",
    "1995-02-01",
    "1996-01-31",
    "1998-11-17",
    "1999-05-18",
    "1999-12-21",
    "2001-04-18",
    "2001-09-17",
    "2003-08-12",
    "2003-09-16",
    "2003-10-28",
    "2003-12-09",
    "2004-01-28",
    "2004-03-16",
    "2004-05-04",
    "2004-06-30",
    "2004-12-14",
}

# Dedicated liquidity-swap announcements.
liquidity_dates = {
    "2010-05-10",
    "2010-12-21",
}

# Preserve original decisions and create reviewed fields.
df["document_role_original_proposal"] = df["document_role_proposed"]
df["reviewed_document_role"] = df["document_role_proposed"]
df["review_decision"] = "PENDING"
df["review_notes_user"] = ""

audit_rows = []

def apply_date_decision(date, role, notes, expected_count):
    matches = df.index[df["_date"].eq(date)].tolist()

    if len(matches) != expected_count:
        raise ValueError(
            f"{date}: expected {expected_count} records, "
            f"found {len(matches)}."
        )

    matched = df.loc[matches]

    # Paired source records must consist of one GitHub and one official record.
    if expected_count == 2:
        source_types = set(matched["review_source_type"])
        expected_sources = {
            "GITHUB_SECONDARY_CORPUS",
            "FED_OFFICIAL_CANONICAL",
        }

        if source_types != expected_sources:
            raise ValueError(
                f"{date}: unexpected paired source types: {source_types}"
            )

    for idx in matches:
        row = df.loc[idx]

        df.loc[idx, "reviewed_document_role"] = role
        df.loc[idx, "review_decision"] = "CONFIRMED"
        df.loc[idx, "review_notes_user"] = notes

        audit_rows.append({
            "document_id": row["document_id"],
            "publication_date": date,
            "source_type": row["review_source_type"],
            "original_proposal": row["document_role_original_proposal"],
            "reviewed_role": role,
            "review_decision": "CONFIRMED",
            "review_notes": notes,
        })

# The four early GitHub records are single-source records.
single_source_dates = {
    "1994-05-17",
    "1994-08-16",
    "1994-11-15",
    "1995-02-01",
}

for date in sorted(statement_dates):
    expected_count = 1 if date in single_source_dates else 2

    apply_date_decision(
        date,
        "FOMC_STATEMENT",
        (
            "Manually confirmed as an FOMC monetary-policy statement "
            "from inspected source text. Where both official and GitHub "
            "records exist, both source records are retained; official "
            "archive is preferred as canonical NLP source."
        ),
        expected_count,
    )

for date in sorted(liquidity_dates):
    apply_date_decision(
        date,
        "LIQUIDITY_ANNOUNCEMENT",
        (
            "Confirmed from official source title and text as a dedicated "
            "central-bank dollar liquidity swap announcement, not a "
            "routine FOMC policy statement."
        ),
        1,
    )

# Validate that all expected decisions were applied.
expected_records = 34 + 2
if len(audit_rows) != expected_records:
    raise ValueError(
        f"Expected {expected_records} reviewed records, "
        f"found {len(audit_rows)}."
    )

audit = pd.DataFrame(audit_rows)

if audit["document_id"].duplicated().any():
    raise ValueError("Duplicate document IDs in audit.")

# Record registry metadata.
df["role_registry_version"] = "v2"
df["role_review_method"] = "manual_source_text_review"

# Remove temporary parsing field.
df.drop(columns=["_date"], inplace=True)

# Write only after every validation succeeds.
df.to_csv(OUTPUT, index=False)
audit.to_csv(AUDIT, index=False)

print("=" * 90)
print("DOCUMENT ROLE REGISTRY V2")
print("=" * 90)

print("Total documents:", len(df))
print("Manually reviewed records:", len(audit))

print("\nMANUAL DECISIONS")
print(audit["reviewed_role"].value_counts().to_string())

print("\nFINAL ROLE DISTRIBUTION")
print(
    df["reviewed_document_role"]
    .value_counts(dropna=False)
    .to_string()
)

print("\nREVIEW STATUS")
print(df["review_decision"].value_counts().to_string())

print("\nSOURCE RECORDS BY REVIEWED ROLE")
print(
    pd.crosstab(
        df["reviewed_document_role"],
        df["review_source_type"]
    ).to_string()
)

print("\nOUTPUTS")
print(OUTPUT)
print(AUDIT)
