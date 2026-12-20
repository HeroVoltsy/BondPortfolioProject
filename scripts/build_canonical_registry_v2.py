from pathlib import Path
import pandas as pd

BASE = Path("data/processed/fomc/reconciliation")

ROLE_FILE = BASE / "document_role_registry_v2.csv"
UNIQUE_FILE = BASE / "unique_communication_documents.csv"

CROSSWALK_FILE = BASE / "document_source_canonicalization_v2.csv"
CANONICAL_FILE = BASE / "canonical_communication_registry_v2.csv"

# GitHub document ID -> official document ID.
# Both represent the same dated FOMC statement.
pairs = {
    "CONTENT_c5889b8d413a2171": "CONTENT_7e5c51e94991253c",
    "CONTENT_265e2abf267542a7": "CONTENT_dd675d5321ca7b3d",
    "CONTENT_5358491d4d4db8f4": "CONTENT_c9d6f20d201ac1f9",
    "CONTENT_a261b727873cd0fd": "CONTENT_4e4bf667fe2736d7",
    "CONTENT_fe812b427a863129": "CONTENT_7395d136a8e16eb8",
    "CONTENT_833fc413ff438d3d": "CONTENT_b7434f8babfd0d83",
    "CONTENT_f1592b98e00f6bac": "CONTENT_6c95e2f6d12598c4",
    "CONTENT_24d33bde3cd3b73c": "CONTENT_487a5a8019489063",
    "CONTENT_452c6b8ea12c1417": "CONTENT_fd9e739df57f8b24",
    "CONTENT_ef035beaffb1240f": "CONTENT_1c8970cf4746823d",
    "CONTENT_3fe430a88a62c791": "CONTENT_5a5643334ab110ed",
    "CONTENT_dc9ebc43f678b53e": "CONTENT_e5b5dafaaa7b86c6",
    "CONTENT_da06428256d3cecb": "CONTENT_f76c2e4093c6903c",
    "CONTENT_566e3178afa3487b": "CONTENT_78a6b45d0136b9a9",
    "CONTENT_8838b9c56cd52b64": "CONTENT_c55db0259aa18fcf",
}

roles = pd.read_csv(ROLE_FILE, low_memory=False)
docs = pd.read_csv(UNIQUE_FILE, low_memory=False)

if roles["document_id"].duplicated().any():
    raise ValueError("Duplicate document IDs in role registry.")

if docs["document_id"].duplicated().any():
    raise ValueError("Duplicate document IDs in unique-document registry.")

role_lookup = roles.set_index("document_id")

# Validate all manually specified pairs.
for github_id, official_id in pairs.items():
    if github_id not in role_lookup.index:
        raise ValueError(f"Missing GitHub document: {github_id}")
    if official_id not in role_lookup.index:
        raise ValueError(f"Missing official document: {official_id}")

    g = role_lookup.loc[github_id]
    o = role_lookup.loc[official_id]

    if g["review_source_type"] != "GITHUB_SECONDARY_CORPUS":
        raise ValueError(f"Incorrect GitHub source type: {github_id}")

    if o["review_source_type"] != "FED_OFFICIAL_CANONICAL":
        raise ValueError(f"Incorrect official source type: {official_id}")

    if g["reviewed_document_role"] != "FOMC_STATEMENT":
        raise ValueError(f"GitHub record is not a statement: {github_id}")

    if o["reviewed_document_role"] != "FOMC_STATEMENT":
        raise ValueError(f"Official record is not a statement: {official_id}")

# Construct source-level crosswalk.
crosswalk = roles[
    ["document_id", "publication_date", "review_source_type",
     "reviewed_document_role", "review_decision"]
].copy()

crosswalk["canonical_document_id"] = crosswalk["document_id"]
crosswalk["source_selection"] = "CANONICAL_SOURCE"
crosswalk["canonicalization_reason"] = "No manually specified alternate source."

for github_id, official_id in pairs.items():
    mask = crosswalk["document_id"].eq(github_id)
    crosswalk.loc[mask, "canonical_document_id"] = official_id
    crosswalk.loc[mask, "source_selection"] = "ALTERNATE_SOURCE"
    crosswalk.loc[mask, "canonicalization_reason"] = (
        "Same dated FOMC communication; official archive selected as canonical."
    )

# Verify each canonical target exists and remains an official source.
official_ids = set(
    roles.loc[
        roles["review_source_type"].eq("FED_OFFICIAL_CANONICAL"),
        "document_id"
    ]
)

for official_id in pairs.values():
    if official_id not in official_ids:
        raise ValueError(f"Canonical official ID not found: {official_id}")

# Attach roles and canonical mapping to the unique-document text records.
canonical = docs.merge(
    crosswalk[
        ["document_id", "canonical_document_id",
         "reviewed_document_role", "review_decision",
         "source_selection", "canonicalization_reason"]
    ],
    on="document_id",
    how="left",
    validate="one_to_one",
)

if canonical["canonical_document_id"].isna().any():
    raise ValueError("Some documents lack a canonicalization mapping.")

# Keep only the selected canonical text record.
canonical = canonical[
    canonical["document_id"].eq(canonical["canonical_document_id"])
].copy()

if canonical["document_id"].duplicated().any():
    raise ValueError("Duplicate canonical communication IDs.")

expected_count = len(docs) - len(pairs)
if len(canonical) != expected_count:
    raise ValueError(
        f"Expected {expected_count} canonical documents, got {len(canonical)}."
    )

crosswalk.to_csv(CROSSWALK_FILE, index=False)
canonical.to_csv(CANONICAL_FILE, index=False)

print("=" * 90)
print("CANONICAL COMMUNICATION REGISTRY V2")
print("=" * 90)
print("Original unique-document records:", len(docs))
print("Alternate source records:", len(pairs))
print("Canonical communications:", len(canonical))

print("\nCANONICAL ROLE DISTRIBUTION")
print(canonical["reviewed_document_role"].value_counts().to_string())

print("\nCANONICAL SOURCE DISTRIBUTION")
print(canonical["preferred_source_type"].value_counts().to_string())

print("\nVALIDATION")
print("All source records mapped:", len(crosswalk) == len(roles))
print("All canonical IDs unique:", canonical["document_id"].is_unique)
print("All canonical records have text:", canonical["clean_text"].notna().all())

print("\nOUTPUTS")
print(CROSSWALK_FILE)
print(CANONICAL_FILE)
