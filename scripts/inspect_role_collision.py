from pathlib import Path
import pandas as pd

path = Path("data/processed/fomc/reconciliation/document_role_review.csv")
df = pd.read_csv(path, low_memory=False)

target = "2004-05-04"

date_columns = [c for c in df.columns if "date" in c.lower()]

normalized = {}
for col in date_columns:
    normalized[col] = pd.to_datetime(
        df[col],
        format="mixed",
        errors="coerce"
    ).dt.strftime("%Y-%m-%d")

mask = pd.Series(False, index=df.index)
for col in date_columns:
    mask |= normalized[col].eq(target).fillna(False)

matches = df.loc[mask]

print("=" * 100)
print("2004-05-04 COLLISION")
print("=" * 100)
print("Matching rows:", len(matches))
print("Date columns:", date_columns)

for idx, row in matches.iterrows():
    print("\n" + "-" * 100)
    print("ROW INDEX:", idx)

    for col in df.columns:
        value = row[col]
        if pd.notna(value):
            if "date" in col.lower() or any(
                key in col.lower()
                for key in [
                    "record_id", "filename", "title", "role",
                    "source", "group", "hash", "word_count"
                ]
            ):
                print(f"{col}: {value}")

    print("\nDATE FIELDS THAT MATCH:")
    for col in date_columns:
        if normalized[col].iloc[idx] == target:
            print(f"  {col}: {row[col]}")

