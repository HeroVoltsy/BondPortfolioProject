import re
import pandas as pd
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/processed/fomc/download_manifest.csv"

df = pd.read_csv(MANIFEST).fillna("")
paragraph_counts = Counter()
replacement_files = []
lock_files = []

for _, row in df.iterrows():
    path = ROOT / row["text_file"] if row["text_file"] else None
    if not path or not path.exists():
        continue

    text = path.read_text(encoding="utf-8", errors="replace")

    if "\ufffd" in text:
        replacement_files.append(row["publication_date"])

    if "lock" in text.lower():
        lock_files.append(row["publication_date"])

    paragraphs = [
        re.sub(r"\s+", " ", p).strip()
        for p in re.split(r"\n+", text)
    ]

    for paragraph in paragraphs:
        if len(paragraph) >= 35:
            paragraph_counts[paragraph] += 1

print("=" * 72)
print("EXTRACTION DIAGNOSTICS")
print("=" * 72)

print("\nReplacement-character documents:")
print(replacement_files if replacement_files else "None")

print("\nDocuments containing 'Lock' in extracted body:")
print(lock_files if lock_files else "None")

print("\nMost frequently repeated paragraphs:")
for paragraph, count in paragraph_counts.most_common(20):
    if count >= 3:
        print(f"\n[{count} documents] {paragraph[:500]}")

print("\n" + "=" * 72)
print("REPRESENTATIVE FULL TEXTS")
print("=" * 72)

targets = ["1998-09-29", "2014-09-17", "2026-12-09"]

for date in targets:
    matches = df[df["publication_date"] == date]

    if matches.empty:
        print(f"\n{date}: not found")
        continue

    row = matches.iloc[0]
    path = ROOT / row["text_file"]

    print(f"\n{'=' * 72}")
    print(f"DATE: {date}")
    print(f"TITLE: {row['page_title']}")
    print(f"URL: {row['url']}")
    print(f"{'=' * 72}")

    if path.exists():
        print(path.read_text(encoding="utf-8", errors="replace"))

