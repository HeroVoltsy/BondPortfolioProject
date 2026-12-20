from pathlib import Path
import re
import hashlib
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data/processed/fomc/reconciliation"
OUT.mkdir(parents=True, exist_ok=True)

IDENTITY = OUT / "document_content_identity_audit.csv"
OFFICIAL = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
GITHUB = OUT / "github_secondary_corpus.csv"
REGISTRY = OUT / "communication_documents_v2.csv"

def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(path)
    return pd.read_csv(path, dtype=str, keep_default_na=False)

identity = read_csv(IDENTITY)
official = read_csv(OFFICIAL)
github = read_csv(GITHUB)
registry = read_csv(REGISTRY)

# ---------------------------------------------------------------------
# 1. Build source lookup tables.
# ---------------------------------------------------------------------

official_lookup = {}
for _, row in official.iterrows():
    key = (row["source_url"], row["publication_date"])
    if key in official_lookup:
        raise ValueError(f"Duplicate official source key: {key}")
    official_lookup[key] = row.to_dict()

github_lookup = {}
for _, row in github.iterrows():
    key = row["source_record_id"]
    if key in github_lookup:
        raise ValueError(f"Duplicate GitHub source ID: {key}")
    github_lookup[key] = row.to_dict()

registry_official_lookup = {}
registry_github_lookup = {}

for _, row in registry.iterrows():
    if row["source_type"] == "FED_OFFICIAL_CANONICAL":
        key = (row["source_url"], row["publication_date"])
        registry_official_lookup[key] = row.to_dict()
    elif row["source_type"] == "GITHUB_SECONDARY_CORPUS":
        registry_github_lookup[row["source_record_id"]] = row.to_dict()

# ---------------------------------------------------------------------
# 2. Recover source text and metadata for every identity-audit record.
# ---------------------------------------------------------------------

source_records = []

for _, audit in identity.iterrows():
    source_type = audit["source_type"]
    source_id = audit["source_record_id"]

    if source_type == "FED_OFFICIAL_CANONICAL":
        key = (audit["source_url"], audit["publication_date"])

        if key not in official_lookup:
            raise KeyError(f"Official document not found: {key}")

        source = official_lookup[key]
        reg = registry_official_lookup.get(key, {})

        text = source["clean_text"]
        title = audit["title"] or source["page_title"]
        source_path = source["canonical_text_file"]
        quality = source["quality_status"]
        word_count = source["word_count_clean"]
        source_url = source["source_url"]
        document_type_source = source["document_type"]

    elif source_type == "GITHUB_SECONDARY_CORPUS":
        if source_id not in github_lookup:
            raise KeyError(f"GitHub document not found: {source_id}")

        source = github_lookup[source_id]
        reg = registry_github_lookup.get(source_id, {})

        text = source["clean_text"]
        title = audit["title"] or source["source_filename"]
        source_path = source["source_path"]
        quality = source["quality_status"]
        word_count = source["word_count"]
        source_url = audit["source_url"]
        document_type_source = reg.get("document_type", "GITHUB_TEXT")

    else:
        raise ValueError(f"Unexpected source type: {source_type}")

    if not text.strip():
        raise ValueError(f"Empty text for {source_id}")

    verified_date = audit["publication_date"]

    source_records.append({
        "source_type": source_type,
        "source_record_id": source_id,
        "content_group_id": audit["content_group_id"],
        "content_identity_sha256": audit["content_identity_sha256"],
        "original_filename_date": audit["original_filename_date"],
        "publication_date": audit["publication_date"],
        "verified_publication_date": verified_date,
        "date_correction_applied": audit["date_correction_applied"],
        "date_correction_reason": audit["date_correction_reason"],
        "title": title,
        "source_url": source_url,
        "source_path": source_path,
        "word_count": int(float(word_count)),
        "quality_status": quality,
        "document_type_source": document_type_source,
        "text_available": True,
        "clean_text": text,
        "canonical_preferred": audit["canonical_preferred"],
        "nlp_source_preference": audit["nlp_source_preference"],
    })

sources = pd.DataFrame(source_records)

if len(sources) != len(identity):
    raise AssertionError("Not all identity records were recovered.")

if sources["source_record_id"].duplicated().any():
    raise AssertionError("Duplicate source_record_id after recovery.")

# ---------------------------------------------------------------------
# 3. Consolidate to one row per exact content group.
# ---------------------------------------------------------------------

unique_documents = []

for group_id, group in sources.groupby("content_group_id", sort=True):
    preferred = group[group["canonical_preferred"].str.lower().isin(["true", "1"])]

    if len(preferred):
        chosen = preferred.iloc[0]
    else:
        official_rows = group[group["source_type"] == "FED_OFFICIAL_CANONICAL"]
        chosen = official_rows.iloc[0] if len(official_rows) else group.iloc[0]

    all_sources = sorted(group["source_type"].unique())
    source_ids = sorted(group["source_record_id"].tolist())

    unique_documents.append({
        "document_id": group_id,
        "content_group_id": group_id,
        "content_identity_sha256": chosen["content_identity_sha256"],
        "publication_date": chosen["verified_publication_date"],
        "original_filename_date": chosen["original_filename_date"],
        "date_correction_applied": chosen["date_correction_applied"],
        "date_correction_reason": chosen["date_correction_reason"],
        "title": chosen["title"],
        "source_url": chosen["source_url"],
        "preferred_source_type": chosen["source_type"],
        "preferred_source_record_id": chosen["source_record_id"],
        "source_count": len(group),
        "source_types": " + ".join(all_sources),
        "source_record_ids": " | ".join(source_ids),
        "cross_source_duplicate": len(all_sources) > 1,
        "word_count": chosen["word_count"],
        "quality_status": chosen["quality_status"],
        "clean_text": chosen["clean_text"],
    })

docs = pd.DataFrame(unique_documents)

if docs["content_group_id"].duplicated().any():
    raise AssertionError("Consolidation failed: duplicate content groups.")

if len(docs) != sources["content_group_id"].nunique():
    raise AssertionError("Unique document count does not match identity audit.")

# ---------------------------------------------------------------------
# 4. Conservative classification candidates.
# These are proposals for human review, not certified labels.
# ---------------------------------------------------------------------

PATTERNS = {
    "ADMINISTRATIVE_COMMUNICATION": [
        r"change in the time",
        r"schedule of (?:the )?fomc",
        r"meeting dates",
        r"calendar of meetings",
        r"minutes will be released",
    ],
    "LIQUIDITY_SWAP_ANNOUNCEMENT": [
        r"liquidity swap",
        r"central bank liquidity",
        r"swap arrangements?",
        r"temporary u\.s\. dollar liquidity",
    ],
    "LIQUIDITY_OR_MARKET_FUNCTIONING": [
        r"liquidity facilities",
        r"provide liquidity",
        r"market functioning",
        r"asset-backed commercial paper",
        r"term securities lending",
    ],
    "POLICY_IMPLEMENTATION_OR_NORMALIZATION": [
        r"policy normalization",
        r"normalization principles",
        r"implementation of monetary policy",
        r"overnight reverse repurchase",
        r"interest on reserve balances",
    ],
    "EMERGENCY_POLICY_ACTION": [
        r"unscheduled",
        r"intermeeting",
        r"emergency",
        r"between scheduled meetings",
        r"effective immediately",
    ],
}

def classify_candidate(row):
    title = str(row["title"]).lower()
    text = str(row["clean_text"]).lower()
    combined = title + "\n" + text[:5000]

    for category in [
        "ADMINISTRATIVE_COMMUNICATION",
        "LIQUIDITY_SWAP_ANNOUNCEMENT",
        "LIQUIDITY_OR_MARKET_FUNCTIONING",
        "POLICY_IMPLEMENTATION_OR_NORMALIZATION",
        "EMERGENCY_POLICY_ACTION",
    ]:
        matches = [
            p for p in PATTERNS[category]
            if re.search(p, combined, flags=re.I)
        ]
        if matches:
            return category, "REVIEW", "; ".join(matches)

    if (
        "fomc statement" in title
        or "federal open market committee" in text[:1500]
        or "the committee decided" in text[:3000]
    ):
        return "FOMC_POLICY_STATEMENT_CANDIDATE", "REVIEW", "FOMC statement indicators"

    if "minutes" in title:
        return "FOMC_MINUTES_OR_RELATED_COMMUNICATION", "REVIEW", "Minutes title indicator"

    return "OTHER_OR_UNRESOLVED_COMMUNICATION", "MANUAL_REVIEW", "No confident rule match"

classifications = docs.apply(classify_candidate, axis=1, result_type="expand")
classifications.columns = [
    "classification_candidate",
    "classification_review_status",
    "classification_evidence",
]
docs = pd.concat([docs, classifications], axis=1)

# Short documents are flagged, never automatically excluded.
docs["short_document_flag"] = docs["word_count"] < 150

def eligibility(row):
    category = row["classification_candidate"]

    if category == "FOMC_POLICY_STATEMENT_CANDIDATE":
        return "PRIMARY_CANDIDATE_REQUIRES_REVIEW"
    if category in {
        "EMERGENCY_POLICY_ACTION",
        "LIQUIDITY_SWAP_ANNOUNCEMENT",
        "LIQUIDITY_OR_MARKET_FUNCTIONING",
        "POLICY_IMPLEMENTATION_OR_NORMALIZATION",
    }:
        return "AUXILIARY_CANDIDATE_REQUIRES_REVIEW"
    if category == "ADMINISTRATIVE_COMMUNICATION":
        return "EXCLUDE_FROM_POLICY_NLP_PENDING_REVIEW"
    return "UNRESOLVED_PENDING_REVIEW"

docs["nlp_eligibility_candidate"] = docs.apply(eligibility, axis=1)

# ---------------------------------------------------------------------
# 5. Create separate provenance and review tables.
# ---------------------------------------------------------------------

provenance = sources.drop(columns=["clean_text"]).copy()

review = docs[[
    "document_id",
    "publication_date",
    "title",
    "source_types",
    "source_record_ids",
    "word_count",
    "quality_status",
    "short_document_flag",
    "classification_candidate",
    "classification_review_status",
    "classification_evidence",
    "nlp_eligibility_candidate",
]].copy()

review["reviewed_classification"] = ""
review["review_decision"] = "PENDING"
review["review_notes"] = ""

# ---------------------------------------------------------------------
# 6. Save artifacts.
# ---------------------------------------------------------------------

docs.to_csv(OUT / "unique_communication_documents.csv", index=False)
provenance.to_csv(OUT / "document_source_provenance.csv", index=False)
review.to_csv(OUT / "document_classification_review.csv", index=False)

audit_rows = [
    ("identity_source_records", len(identity)),
    ("recovered_source_records", len(sources)),
    ("unique_content_groups", len(docs)),
    ("cross_source_duplicate_groups", int(docs["cross_source_duplicate"].sum())),
    ("official_source_records", int((sources["source_type"] == "FED_OFFICIAL_CANONICAL").sum())),
    ("github_source_records", int((sources["source_type"] == "GITHUB_SECONDARY_CORPUS").sum())),
    ("short_unique_documents_under_150_words", int(docs["short_document_flag"].sum())),
    ("pending_manual_review", int((review["review_decision"] == "PENDING").sum())),
]

audit = pd.DataFrame(audit_rows, columns=["metric", "value"])
audit.to_csv(OUT / "document_classification_audit.csv", index=False)

print("\n" + "=" * 80)
print("POLARIS UNIQUE DOCUMENT REGISTRY")
print("=" * 80)
print(audit.to_string(index=False))

print("\nCLASSIFICATION CANDIDATES")
print(docs["classification_candidate"].value_counts(dropna=False).to_string())

print("\nSOURCE PREFERENCE")
print(docs["preferred_source_type"].value_counts().to_string())

print("\nOUTPUTS")
for name in [
    "unique_communication_documents.csv",
    "document_source_provenance.csv",
    "document_classification_review.csv",
    "document_classification_audit.csv",
]:
    print(" -", OUT / name)

print("\nREGISTRY BUILD COMPLETE")
