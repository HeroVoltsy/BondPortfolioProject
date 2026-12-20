import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parent
p = ROOT / "data/processed/fomc/reconciliation/document_content_identity_audit.csv"

df = pd.read_csv(p)

print("=" * 78)
print("CONTENT IDENTITY GROUP AUDIT")
print("=" * 78)

print("\n1. GROUP SIZE DISTRIBUTION")
sizes = df.groupby("content_group_id").size()
print(sizes.value_counts().sort_index().to_string())

print("\n2. CROSS-SOURCE GROUPS")
cross = df[df["cross_source_duplicate"]].sort_values(
    ["content_group_id", "source_type"]
)

for group_id, group in cross.groupby("content_group_id"):
    print("\nGROUP:", group_id)
    print(group[[
        "source_type",
        "source_record_id",
        "original_filename_date",
        "publication_date",
        "word_count"
    ]].to_string(index=False))

print("\n3. DUPLICATES WITHIN OFFICIAL SOURCE")
official = df[df["source_type"] == "FED_OFFICIAL_CANONICAL"]
official_dupes = official[
    official.duplicated("content_identity_sha256", keep=False)
]

print("Records involved:", len(official_dupes))
print("Duplicate hashes:", official_dupes["content_identity_sha256"].nunique())

print("\n4. DUPLICATES WITHIN GITHUB SOURCE")
github = df[df["source_type"] == "GITHUB_SECONDARY_CORPUS"]
github_dupes = github[
    github.duplicated("content_identity_sha256", keep=False)
]

print("Records involved:", len(github_dupes))
print("Duplicate hashes:", github_dupes["content_identity_sha256"].nunique())

print("\n5. UNIQUE CONTENT GROUPS BY SOURCE COMBINATION")
source_sets = (
    df.groupby("content_group_id")["source_type"]
    .apply(lambda x: " + ".join(sorted(set(x))))
)

print(source_sets.value_counts().to_string())

print("\nAUDIT COMPLETE")
