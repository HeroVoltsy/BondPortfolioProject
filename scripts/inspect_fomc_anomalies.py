import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent

p = ROOT / "data/processed/fomc/canonical_fomc_statements.csv"
df = pd.read_csv(p).fillna("")

cols = [
    "publication_date",
    "document_date",
    "page_title",
    "word_count_raw",
    "word_count_clean",
    "quality_status",
    "source_url",
]

print("=" * 78)
print("1. DUPLICATE PUBLICATION DATES")
print("=" * 78)

counts = df["publication_date"].value_counts()
duplicate_dates = counts[counts > 1].index

if len(duplicate_dates):
    for date in duplicate_dates:
        print(f"\nDATE: {date}")
        for _, row in df[df["publication_date"] == date].iterrows():
            print("Title:", row["page_title"])
            print("URL:  ", row["source_url"])
            print("Words:", row["word_count_clean"])
            print("Preview:", str(row["clean_text"])[:500])
            print("-" * 60)
else:
    print("No duplicate publication dates.")

print("\n" + "=" * 78)
print("2. DOCUMENTS WITH FEWER THAN 150 CLEAN WORDS")
print("=" * 78)

short = df[df["word_count_clean"] < 150].sort_values("publication_date")

print(
    short[cols].to_string(index=False)
    if len(short) else "None"
)

print("\n" + "=" * 78)
print("3. DOCUMENTS NEEDING BOUNDARY REVIEW")
print("=" * 78)

review = df[df["quality_status"] != "CLEANED"]

if len(review):
    for _, row in review.iterrows():
        print("\nDate:", row["publication_date"])
        print("Title:", row["page_title"])
        print("URL:", row["source_url"])
        print("Cleaned text:\n", str(row["clean_text"]))
else:
    print("None")

print("\n" + "=" * 78)
print("4. SELECTED HISTORICAL / UNUSUAL DATES")
print("=" * 78)

targets = [
    "2007-08-07",
    "2007-08-10",
    "2007-08-17",
    "2010-05-09",
    "2010-05-10",
    "2010-12-21",
    "2013-03-13",
    "2014-09-17",
    "2026-06-17",
    "2026-07-29",
    "2026-09-16",
    "2026-10-28",
    "2026-12-09",
]

for date in targets:
    matches = df[df["publication_date"] == date]

    for _, row in matches.iterrows():
        print(f"\n{date} | {row['page_title']}")
        print("URL:", row["source_url"])
        print("Raw / clean words:",
              row["word_count_raw"], "/", row["word_count_clean"])
        print("Text:")
        print(str(row["clean_text"])[:1800])
        print("-" * 78)

print("\n" + "=" * 78)
print("5. RECORD COUNTS")
print("=" * 78)
print("Rows:", len(df))
print("Unique dates:", df["publication_date"].nunique())
print("Duplicate-date rows:", int(df["publication_date"].duplicated().sum()))
print("Unique source URLs:", df["source_url"].nunique())
