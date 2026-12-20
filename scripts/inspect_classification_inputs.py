from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent

FILES = {
    "identity_audit": ROOT / "data/processed/fomc/reconciliation/document_content_identity_audit.csv",
    "official_corpus": ROOT / "data/processed/fomc/canonical_fomc_statements.csv",
    "github_corpus": ROOT / "data/processed/fomc/reconciliation/github_secondary_corpus.csv",
    "document_registry": ROOT / "data/processed/fomc/reconciliation/communication_documents_v2.csv",
}

for name, path in FILES.items():
    print("\n" + "=" * 90)
    print(name.upper())
    print("=" * 90)

    if not path.exists():
        print(f"MISSING: {path}")
        continue

    df = pd.read_csv(path, nrows=3, low_memory=False)

    print("Path:", path)
    print("Columns:")
    for col in df.columns:
        print(f"  - {col}")

    print("\nSample:")
    print(df.head(2).to_string(index=False, max_cols=12))

print("\nSCHEMA INSPECTION COMPLETE")
