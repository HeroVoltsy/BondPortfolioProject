from pathlib import Path
import pandas as pd

path = Path("data/processed/fomc/reconciliation/github_secondary_corpus.csv")
df = pd.read_csv(path, low_memory=False)

dates = {
    "1994-05-17",
    "1994-08-16",
    "1994-11-15",
    "1995-02-01",
}

for col in ["publication_date", "document_date", "source_filename_date"]:
    if col in df.columns:
        df[f"_{col}"] = pd.to_datetime(
            df[col], errors="coerce"
        ).dt.strftime("%Y-%m-%d")

date_cols = [
    c for c in [
        "_publication_date",
        "_document_date",
        "_source_filename_date",
    ]
    if c in df.columns
]

mask = pd.Series(False, index=df.index)
for col in date_cols:
    mask |= df[col].isin(dates)

matches = df.loc[mask].copy()

print("=" * 90)
print("EARLY GITHUB FOMC DOCUMENT INSPECTION")
print("=" * 90)
print(f"Matching records: {len(matches)}")
print(f"Date fields checked: {date_cols}")

for _, row in matches.iterrows():
    print("\n" + "=" * 90)
    print("SOURCE RECORD:", row.get("source_record_id", ""))
    print("FILENAME:", row.get("source_filename", ""))
    print("FILENAME DATE:", row.get("source_filename_date", ""))
    print("PUBLICATION DATE:", row.get("publication_date", ""))
    print("DOCUMENT DATE:", row.get("document_date", ""))
    print("WORD COUNT:", row.get("word_count", ""))
    print("-" * 90)
    print(str(row.get("clean_text", ""))[:3500])

print("\n" + "=" * 90)
print("ALL FOUR DATES ACCOUNTED FOR?")
for date in sorted(dates):
    found = False
    for col in date_cols:
        found |= bool((df[col] == date).any())
    print(f"{date}: {'FOUND' if found else 'NOT FOUND'}")
