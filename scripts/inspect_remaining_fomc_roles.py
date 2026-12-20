from pathlib import Path
import pandas as pd

ROOT = Path.cwd()
REC = ROOT / "data/processed/fomc/reconciliation"

DATES = [
    "1994-05-17",
    "1994-08-16",
    "1994-11-15",
    "1995-02-01",
    "2010-05-10",
    "2010-12-21",
]

FILES = {
    "GITHUB": REC / "github_secondary_corpus.csv",
    "OFFICIAL": ROOT / "data/processed/fomc/canonical_fomc_statements.csv",
}

for source, path in FILES.items():
    if not path.exists():
        print(f"\nMISSING FILE: {path}")
        continue

    df = pd.read_csv(path, low_memory=False)

    date_col = next(
        (c for c in ["publication_date", "document_date"] if c in df.columns),
        None
    )
    text_col = next(
        (c for c in ["clean_text", "raw_text"] if c in df.columns),
        None
    )

    if date_col is None or text_col is None:
        print(f"\n{source}: required columns unavailable")
        print(df.columns.tolist())
        continue

    df["_date"] = pd.to_datetime(df[date_col], errors="coerce").dt.strftime("%Y-%m-%d")

    print("\n" + "=" * 100)
    print(f"SOURCE: {source}")
    print("=" * 100)

    for date in DATES:
        matches = df[df["_date"] == date]

        for _, row in matches.iterrows():
            title = next(
                (
                    str(row[c]) for c in ["page_title", "title", "source_filename"]
                    if c in row.index and pd.notna(row[c])
                ),
                "Untitled"
            )

            text = str(row[text_col]) if pd.notna(row[text_col]) else ""

            print(f"\nDATE: {date}")
            print(f"TITLE: {title}")
            print(f"WORDS: {len(text.split())}")
            print("-" * 100)
            print(text[:2500])

    print("\nEND SOURCE")
