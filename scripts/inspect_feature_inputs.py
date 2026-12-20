from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
BASE = ROOT / "data/processed/fomc/reconciliation"

FILES = [
    "unique_communication_documents.csv",
    "document_source_provenance.csv",
    "document_classification_review.csv",
    "document_classification_audit.csv",
    "monetary_events.csv",
]

for filename in FILES:
    path = BASE / filename

    print("\n" + "=" * 100)
    print(filename)
    print("=" * 100)

    if not path.exists():
        print("MISSING:", path)
        continue

    df = pd.read_csv(path, low_memory=False)

    print("Shape:", df.shape)
    print("Columns:")
    for col in df.columns:
        print(f"  {col}: {df[col].dtype}")

    print("\nSample:")
    print(df.head(3).to_string(index=False))

    print("\nMissing values:")
    print(df.isna().sum().to_string())
