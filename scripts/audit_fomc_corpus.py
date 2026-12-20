import re
import hashlib
import pandas as pd
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/processed/fomc/download_manifest.csv"
OUTPUT = ROOT / "data/processed/fomc/text_quality_audit.csv"

df = pd.read_csv(MANIFEST).fillna("")

audits = []

for _, row in df.iterrows():
    path = ROOT / row["text_file"] if row["text_file"] else None

    if not path or not path.exists():
        audits.append({
            "publication_date": row["publication_date"],
            "page_title": row["page_title"],
            "word_count": 0,
            "char_count": 0,
            "sha256": "",
            "duplicate_text": False,
            "has_fomc": False,
            "has_statement": False,
            "has_policy_content": False,
            "date_mentions": "",
            "quality_flag": "MISSING_TEXT_FILE",
            "preview": "",
        })
        continue

    text = path.read_text(encoding="utf-8", errors="replace")
    lower = text.lower()
    words = text.split()

    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()

    dates = sorted(set(re.findall(
        r"\b(?:January|February|March|April|May|June|July|August|"
        r"September|October|November|December)\s+\d{1,2},?\s+"
        r"(?:19|20)\d{2}\b",
        text,
        flags=re.I
    )))

    has_fomc = (
        "fomc" in lower
        or "federal open market committee" in lower
    )

    has_statement = "statement" in lower

    policy_terms = [
        "federal funds rate",
        "monetary policy",
        "inflation",
        "economic activity",
        "labor market",
        "committee decided",
        "committee judges",
        "target range",
        "balance sheet",
    ]

    policy_hits = sum(term in lower for term in policy_terms)

    flags = []

    if len(words) < 150:
        flags.append("VERY_SHORT")
    elif len(words) < 300:
        flags.append("SHORT")

    if not has_fomc:
        flags.append("NO_FOMC_REFERENCE")

    if not has_statement:
        flags.append("NO_STATEMENT_REFERENCE")

    if policy_hits < 2:
        flags.append("LOW_POLICY_CONTENT")

    if len(text) > 0 and text.count("\n") < 3:
        flags.append("LOW_PARAGRAPH_STRUCTURE")

    audits.append({
        "publication_date": row["publication_date"],
        "page_title": row["page_title"],
        "word_count": len(words),
        "char_count": len(text),
        "sha256": digest,
        "duplicate_text": False,
        "has_fomc": has_fomc,
        "has_statement": has_statement,
        "has_policy_content": policy_hits >= 2,
        "date_mentions": " | ".join(dates[:8]),
        "quality_flag": "|".join(flags) if flags else "PASS",
        "preview": re.sub(r"\s+", " ", text[:350]),
    })

audit = pd.DataFrame(audits)

# Exact duplicate text detection.
duplicate_hashes = (
    audit.loc[audit["sha256"] != "", "sha256"]
    .value_counts()
)

duplicate_hashes = set(duplicate_hashes[duplicate_hashes > 1].index)
audit["duplicate_text"] = audit["sha256"].isin(duplicate_hashes)

audit.loc[
    audit["duplicate_text"] & (audit["quality_flag"] == "PASS"),
    "quality_flag"
] = "DUPLICATE_TEXT"

audit.to_csv(OUTPUT, index=False)

print("=" * 72)
print("POLARIS — FOMC CORPUS QUALITY AUDIT")
print("=" * 72)

print("\nDocuments:", len(audit))
print("\nQuality flags:")
print(audit["quality_flag"].value_counts().to_string())

print("\nWord-count statistics:")
print(audit["word_count"].describe().round(1).to_string())

print("\nExact duplicate text groups:")
print(
    audit[audit["duplicate_text"]]
    [["publication_date", "page_title", "word_count"]]
    .to_string(index=False)
    if audit["duplicate_text"].any()
    else "None"
)

print("\nShortest documents:")
print(
    audit.nsmallest(10, "word_count")[
        ["publication_date", "page_title", "word_count", "quality_flag"]
    ].to_string(index=False)
)

print("\nLongest documents:")
print(
    audit.nlargest(10, "word_count")[
        ["publication_date", "page_title", "word_count", "quality_flag"]
    ].to_string(index=False)
)

print("\nSample extracted previews:")
print(
    audit.head(5)[
        ["publication_date", "page_title", "preview"]
    ].to_string(index=False)
)

print("\nSaved:", OUTPUT)
