from pathlib import Path
from openpyxl import load_workbook
from datetime import datetime, date
import csv

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "data/raw/usmpd/USMPD.xlsx"
OUT = ROOT / "data/processed/usmpd"

OUT.mkdir(parents=True, exist_ok=True)

wb = load_workbook(SOURCE, read_only=True, data_only=True)

def normalize(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return value

print("=" * 100)
print("POLARIS — USMPD FULL WORKBOOK AUDIT")
print("=" * 100)

# ------------------------------------------------------------
# 1. README: definitions, units, methodology, provenance
# ------------------------------------------------------------

print("\n" + "=" * 100)
print("README CONTENT")
print("=" * 100)

ws = wb["README"]

for row in ws.iter_rows(values_only=True):
    values = [str(v).strip() for v in row if v is not None]
    if values:
        print(" | ".join(values))

# ------------------------------------------------------------
# 2. Sheet-level audit and CSV exports
# ------------------------------------------------------------

summary_path = OUT / "sheet_audit.csv"

with summary_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow([
        "sheet", "rows", "columns", "date_min", "date_max",
        "date_time_min", "date_time_max"
    ])

    for sheet_name in wb.sheetnames:
        if sheet_name == "README":
            continue

        ws = wb[sheet_name]
        rows = ws.iter_rows(values_only=True)

        header = next(rows)
        header = [str(x) if x is not None else "" for x in header]

        date_idx = header.index("Date") if "Date" in header else None
        time_idx = header.index("date_time") if "date_time" in header else None

        date_values = []
        time_values = []
        missing = {col: 0 for col in header}
        total = 0

        csv_path = OUT / f"{sheet_name.lower().replace(' ', '_')}.csv"

        with csv_path.open("w", newline="", encoding="utf-8") as cf:
            csv_writer = csv.writer(cf)
            csv_writer.writerow(header)

            for row in rows:
                total += 1
                row = list(row)

                for i, col in enumerate(header):
                    if i >= len(row) or row[i] is None:
                        missing[col] += 1

                if date_idx is not None and row[date_idx] is not None:
                    date_values.append(row[date_idx])

                if time_idx is not None and row[time_idx] is not None:
                    time_values.append(row[time_idx])

                csv_writer.writerow([normalize(v) for v in row])

        dmin = min(date_values) if date_values else None
        dmax = max(date_values) if date_values else None
        tmin = min(time_values) if time_values else None
        tmax = max(time_values) if time_values else None

        writer.writerow([
            sheet_name, total, len(header),
            normalize(dmin), normalize(dmax),
            normalize(tmin), normalize(tmax)
        ])

        print("\n" + "-" * 100)
        print(f"SHEET: {sheet_name}")
        print(f"Records: {total}")
        print(f"Columns: {len(header)}")
        print(f"Date range: {normalize(dmin)} -> {normalize(dmax)}")
        print(f"Event-time range: {normalize(tmin)} -> {normalize(tmax)}")

        print("\nColumn missingness:")
        for col in header:
            n = missing[col]
            pct = 100 * n / total if total else 0
            print(f"  {col:12s} {n:5d} missing ({pct:6.2f}%)")

        print("\nColumns:")
        print(", ".join(header))

print("\n" + "=" * 100)
print("EXPORTED FILES")
print("=" * 100)

for path in sorted(OUT.glob("*")):
    print(f"{path.relative_to(ROOT)} ({path.stat().st_size:,} bytes)")

wb.close()

print("\nAudit complete.")
