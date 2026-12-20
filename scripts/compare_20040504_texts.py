from pathlib import Path
import pandas as pd
import re
import difflib
import hashlib

path = Path(
    "data/processed/fomc/reconciliation/unique_communication_documents.csv"
)

df = pd.read_csv(path, low_memory=False)

ids = [
    "CONTENT_da06428256d3cecb",
    "CONTENT_f76c2e4093c6903c",
]

records = df[df["document_id"].isin(ids)].set_index("document_id")

if len(records) != 2:
    raise ValueError(f"Expected 2 records, found {len(records)}")

texts = {
    doc_id: str(records.loc[doc_id, "clean_text"])
    for doc_id in ids
}

def normalize(text):
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s]", "", text)
    return text.strip()

github = normalize(texts[ids[0]])
official = normalize(texts[ids[1]])

print("=" * 90)
print("2004-05-04 TEXT IDENTITY CHECK")
print("=" * 90)

print("GitHub words:", len(texts[ids[0]].split()))
print("Official words:", len(texts[ids[1]].split()))
print("Normalized exact match:", github == official)
print(
    "Normalized similarity:",
    round(difflib.SequenceMatcher(None, github, official).ratio(), 6)
)

print("\nGITHUB ONLY / DIFFERENCES")
for line in difflib.unified_diff(
    texts[ids[0]].splitlines(),
    texts[ids[1]].splitlines(),
    fromfile="GITHUB",
    tofile="OFFICIAL",
    lineterm=""
):
    print(line)

print("\nSOURCE METADATA")
for doc_id in ids:
    row = records.loc[doc_id]
    print(
        doc_id,
        "|",
        row["preferred_source_type"],
        "|",
        row["preferred_source_record_id"],
        "|",
        row["content_identity_sha256"]
    )
