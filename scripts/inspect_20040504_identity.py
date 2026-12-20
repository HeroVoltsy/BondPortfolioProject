from pathlib import Path
import pandas as pd

base = Path("data/processed/fomc/reconciliation")
target = "2004-05-04"

files = {
    "ROLE REVIEW": base / "document_role_review.csv",
    "UNIQUE DOCUMENTS": base / "unique_communication_documents.csv",
    "SOURCE PROVENANCE": base / "document_source_provenance.csv",
}

def normalize_date(series):
    return pd.to_datetime(
        series, format="mixed", errors="coerce"
    ).dt.strftime("%Y-%m-%d")

for label, path in files.items():
    if not path.exists():
        print(f"\n{label}: FILE NOT FOUND: {path}")
        continue

    df = pd.read_csv(path, low_memory=False)
    date_cols = [
        c for c in df.columns
        if "date" in c.lower()
        and "correction" not in c.lower()
        and "reason" not in c.lower()
    ]

    mask = pd.Series(False, index=df.index)
    for col in date_cols:
        mask |= normalize_date(df[col]).eq(target).fillna(False)

    matches = df.loc[mask]

    print("\n" + "=" * 100)
    print(label, "|", path)
    print("MATCHES:", len(matches))
    print("COLUMNS:", list(df.columns))

    for idx, row in matches.iterrows():
        print("\n--- ROW", idx, "---")
        for col, value in row.items():
            if pd.notna(value):
                print(f"{col}: {str(value)[:1200]}")

