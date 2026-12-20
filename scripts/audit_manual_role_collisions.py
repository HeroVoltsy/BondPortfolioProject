from pathlib import Path
import pandas as pd

path = Path("data/processed/fomc/reconciliation/document_role_review.csv")
df = pd.read_csv(path, low_memory=False)

statement_dates = {
    "1994-05-17", "1994-08-16", "1994-11-15", "1995-02-01",
    "1996-01-31", "1998-11-17", "1999-05-18", "1999-12-21",
    "2001-04-18", "2001-09-17", "2003-08-12", "2003-09-16",
    "2003-10-28", "2003-12-09", "2004-01-28", "2004-03-16",
    "2004-05-04", "2004-06-30", "2004-12-14",
}

liquidity_dates = {"2010-05-10", "2010-12-21"}
target_dates = statement_dates | liquidity_dates

df["_date"] = pd.to_datetime(
    df["publication_date"], format="mixed", errors="coerce"
).dt.strftime("%Y-%m-%d")

for date in sorted(target_dates):
    matches = df[df["_date"] == date]

    if len(matches) > 1:
        print("\n" + "=" * 100)
        print(f"COLLISION: {date} | {len(matches)} RECORDS")
        print("=" * 100)

        cols = [
            "document_id",
            "review_source_type",
            "review_title",
            "document_role_proposed",
            "word_count",
            "quality_status",
            "review_candidate_classification",
        ]

        print(matches[cols].to_string(index=False))

print("\n" + "=" * 100)
print("TARGET DATE COVERAGE")
print("=" * 100)

for date in sorted(target_dates):
    count = int((df["_date"] == date).sum())
    print(f"{date}: {count} record(s)")
