from pathlib import Path
import pandas as pd
from difflib import SequenceMatcher
import re

ROOT = Path(__file__).resolve().parent

github_path = (
    ROOT / "data/raw/fomc/statements/statements/20070618.txt"
)

canonical_path = (
    ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
)

df = pd.read_csv(canonical_path)

target = df[
    pd.to_datetime(df["publication_date"], errors="coerce")
    == pd.Timestamp("2007-06-28")
]

if target.empty:
    print("No canonical June 28, 2007 document found.")
    raise SystemExit(1)

github_text = github_path.read_text(
    encoding="utf-8",
    errors="replace"
)

def normalize(text):
    return re.sub(r"\s+", " ", str(text).lower()).strip()

github_norm = normalize(github_text)

print("=" * 75)
print("2007 GITHUB DATE DISCREPANCY VERIFICATION")
print("=" * 75)

print("\nGitHub source:")
print(github_path.name)
print("Word count:", len(github_text.split()))

for _, row in target.iterrows():
    official_text = normalize(row["clean_text"])

    similarity = SequenceMatcher(
        None,
        github_norm,
        official_text
    ).ratio()

    print("\nOfficial candidate:")
    print("Publication date:", row["publication_date"])
    print("Title:", row["page_title"])
    print("Document type:", row["document_type"])
    print("Word count:", row["word_count_clean"])
    print("Text similarity:", round(similarity, 5))
    print("Source URL:", row["source_url"])

    print("\nFirst 500 characters of GitHub:")
    print(github_text[:500])

    print("\nFirst 500 characters of official:")
    print(str(row["clean_text"])[:500])

print("\nNo dates or source files were modified.")
