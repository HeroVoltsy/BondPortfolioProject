from pathlib import Path
import hashlib
import re
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data/processed/fomc/reconciliation"

GITHUB = OUT / "github_secondary_corpus.csv"
CANONICAL = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
REGISTRY = OUT / "communication_documents.csv"

def normalize(text):
    return re.sub(r"\s+", " ", str(text).lower()).strip()

def identity_hash(text):
    normalized = normalize(text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

github = pd.read_csv(GITHUB)
canonical = pd.read_csv(CANONICAL)
registry = pd.read_csv(REGISTRY)

# ------------------------------------------------------------
# 1. Create content identity records for both source corpora.
# ------------------------------------------------------------

records = []

for i, row in canonical.iterrows():
    text = row.get("clean_text", "")

    records.append({
        "source_type": "FED_OFFICIAL_CANONICAL",
        "source_record_id": f"FED_CANONICAL_{i+1:04d}",
        "original_filename_date": None,
        "publication_date": row.get("publication_date"),
        "title": row.get("page_title"),
        "source_url": row.get("source_url"),
        "word_count": row.get("word_count_clean"),
        "content_identity_sha256": identity_hash(text),
    })

for _, row in github.iterrows():
    records.append({
        "source_type": "GITHUB_SECONDARY_CORPUS",
        "source_record_id": row["source_record_id"],
        "original_filename_date": row["source_filename_date"],
        "publication_date": row["source_filename_date"],
        "title": None,
        "source_url": None,
        "word_count": row["word_count"],
        "content_identity_sha256": identity_hash(row["clean_text"]),
    })

identity = pd.DataFrame(records)

# ------------------------------------------------------------
# 2. Correct the verified 2007 filename-date discrepancy.
# ------------------------------------------------------------

mask = (
    (identity["source_type"] == "GITHUB_SECONDARY_CORPUS")
    & (identity["original_filename_date"] == "2007-06-18")
)

if mask.sum() != 1:
    raise ValueError(
        f"Expected exactly one 2007-06-18 GitHub record; found {mask.sum()}"
    )

github_2007 = identity.loc[mask].iloc[0]

official_2007 = identity[
    (identity["source_type"] == "FED_OFFICIAL_CANONICAL")
    & (
        pd.to_datetime(identity["publication_date"], errors="coerce")
        == pd.Timestamp("2007-06-28")
    )
]

matching = official_2007[
    official_2007["content_identity_sha256"]
    == github_2007["content_identity_sha256"]
]

if len(matching) != 1:
    raise ValueError(
        "Could not establish exactly one official content-identity match "
        "for the 2007 GitHub record."
    )

identity.loc[mask, "publication_date"] = "2007-06-28"

identity["date_correction_applied"] = False
identity["date_correction_reason"] = None

identity.loc[mask, "date_correction_applied"] = True
identity.loc[mask, "date_correction_reason"] = (
    "Verified exact normalized-text identity with official "
    "Federal Reserve publication dated 2007-06-28. "
    "Original filename date 2007-06-18 preserved."
)

# ------------------------------------------------------------
# 3. Identify duplicate source representations.
# ------------------------------------------------------------

identity["content_group_id"] = (
    "CONTENT_" +
    identity["content_identity_sha256"].str[:16]
)

group_counts = identity.groupby(
    "content_group_id"
)["source_type"].nunique()

duplicate_groups = set(
    group_counts[group_counts > 1].index
)

identity["cross_source_duplicate"] = (
    identity["content_group_id"].isin(duplicate_groups)
)

identity["canonical_preferred"] = (
    identity["source_type"] == "FED_OFFICIAL_CANONICAL"
)

identity["nlp_source_preference"] = identity.apply(
    lambda r: (
        "PREFER_FED_OFFICIAL"
        if r["canonical_preferred"]
        else (
            "SECONDARY_DUPLICATE"
            if r["cross_source_duplicate"]
            else "SECONDARY_UNIQUE_CANDIDATE"
        )
    ),
    axis=1
)

# ------------------------------------------------------------
# 4. Export content identity audit.
# ------------------------------------------------------------

identity_path = OUT / "document_content_identity_audit.csv"
identity.to_csv(identity_path, index=False)

# ------------------------------------------------------------
# 5. Export correction audit.
# ------------------------------------------------------------

correction = identity[
    identity["date_correction_applied"]
].copy()

correction_path = OUT / "github_date_correction_audit.csv"
correction.to_csv(correction_path, index=False)

# ------------------------------------------------------------
# 6. Create updated registry without overwriting original.
# ------------------------------------------------------------

updated = registry.copy()

updated["verified_publication_date"] = updated.get(
    "publication_date"
)

updated["date_correction_applied"] = (
    updated.get("date_correction_applied", False)
)

updated["date_correction_reason"] = (
    updated.get("date_correction_reason", pd.Series(
        None, index=updated.index
    ))
)

github_mask = (
    (updated["source_type"] == "GITHUB_SECONDARY_CORPUS")
    & updated["source_path"].astype(str).str.endswith("20070618.txt")
)

if github_mask.sum() != 1:
    raise ValueError(
        "Expected exactly one 20070618.txt record in master registry."
    )

updated.loc[github_mask, "verified_publication_date"] = "2007-06-28"
updated.loc[github_mask, "date_correction_applied"] = True
updated.loc[github_mask, "date_correction_reason"] = (
    "Exact normalized-text identity verified against official "
    "Federal Reserve June 28, 2007 statement."
)

updated_path = OUT / "communication_documents_v2.csv"
updated.to_csv(updated_path, index=False)

# ------------------------------------------------------------
# 7. Print diagnostics.
# ------------------------------------------------------------

print("=" * 78)
print("POLARIS — DOCUMENT IDENTITY RECONCILIATION")
print("=" * 78)

print("\nSOURCE RECORDS")
print(identity["source_type"].value_counts().to_string())

print("\nCONTENT IDENTITY")
print("Total source records:", len(identity))
print("Unique content groups:", identity["content_group_id"].nunique())
print(
    "Cross-source duplicate records:",
    int(identity["cross_source_duplicate"].sum())
)
print(
    "Cross-source duplicate groups:",
    len(duplicate_groups)
)

print("\n2007 DATE CORRECTION")
print(correction[[
    "source_record_id",
    "original_filename_date",
    "publication_date",
    "date_correction_applied",
    "date_correction_reason",
]].to_string(index=False))

print("\nOUTPUTS")
print(identity_path)
print(correction_path)
print(updated_path)

print("\nOriginal source files and original registry were not modified.")
print("=" * 78)
