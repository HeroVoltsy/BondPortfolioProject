from pathlib import Path
import csv
import re

ROOT = Path(__file__).resolve().parent
STATEMENTS = ROOT / "data/raw/fomc/statements/statements"
OUT = ROOT / "data/processed"

OUT.mkdir(parents=True, exist_ok=True)

records = []

for path in sorted(STATEMENTS.glob("*.txt")):
    match = re.fullmatch(r"(\d{8})\.txt", path.name)

    if not match:
        continue

    date = match.group(1)
    date = f"{date[:4]}-{date[4:6]}-{date[6:8]}"

    text = path.read_text(encoding="utf-8", errors="replace").strip()

    records.append({
        "announcement_date": date,
        "filename": path.name,
        "relative_path": str(path.relative_to(ROOT)),
        "character_count": len(text),
        "word_count": len(text.split()),
        "text": text,
    })

output = OUT / "fomc_statement_inventory.csv"

with output.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=records[0].keys())
    writer.writeheader()
    writer.writerows(records)

print("=" * 80)
print("POLARIS 2.0 — FOMC STATEMENT INVENTORY")
print("=" * 80)
print(f"Statements: {len(records):,}")
print(f"Output: {output}")

if records:
    print(f"First statement: {records[0]['announcement_date']}")
    print(f"Last statement:  {records[-1]['announcement_date']}")

    print("\nFirst five statements:")
    for row in records[:5]:
        print(
            row["announcement_date"],
            f"words={row['word_count']}",
            row["filename"]
        )
