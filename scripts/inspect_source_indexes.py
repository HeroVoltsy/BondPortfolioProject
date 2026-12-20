from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent

print("=" * 78)
print("1. GITHUB CORPUS DIRECTORY STRUCTURE")
print("=" * 78)

github = ROOT / "data/raw/fomc/statements"

if github.exists():
    files = list(github.rglob("*.txt"))
    print("Recursive TXT files:", len(files))

    for path in files[:12]:
        print(path.relative_to(ROOT))
else:
    print("Directory not found:", github)

print("\n" + "=" * 78)
print("2. USMPD STATEMENTS SCHEMA")
print("=" * 78)

p = ROOT / "data/processed/usmpd/statements.csv"
usmpd = pd.read_csv(p)

print("Shape:", usmpd.shape)
print("Columns:")
print(usmpd.columns.tolist())

for col in usmpd.columns:
    if col.lower() in {"date", "event_date", "publication_date", "date_time"}:
        print(f"\nColumn: {col}")
        print(usmpd[col].head(10).to_string(index=False))
        print("Non-null:", usmpd[col].notna().sum())
        print("Unique:", usmpd[col].nunique())

print("\n" + "=" * 78)
print("3. USMPD DATE COVERAGE")
print("=" * 78)

if "Date" in usmpd.columns:
    dates = pd.to_datetime(usmpd["Date"], errors="coerce").dropna()
    print("Earliest:", dates.min())
    print("Latest:", dates.max())
    print("Unique dates:", dates.dt.date.nunique())
else:
    print("No column named Date; inspect schema above.")
