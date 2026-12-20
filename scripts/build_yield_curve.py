from pathlib import Path
import csv
import math

ROOT = Path(__file__).resolve().parent
FRED = ROOT / "data/raw/fred/csv"
OUT = ROOT / "data/processed"

OUT.mkdir(parents=True, exist_ok=True)

SERIES = ["DGS2", "DGS5", "DGS10", "DGS30"]

def load_series(series_id):
    path = FRED / f"{series_id}.csv"

    with path.open(newline="") as f:
        return {
            row["date"]: float(row["value"])
            for row in csv.DictReader(f)
        }

data = {sid: load_series(sid) for sid in SERIES}
official_spread = load_series("T10Y2Y")

# Exact date intersection: no forward-filling or interpolation.
common_dates = sorted(set.intersection(
    *(set(data[sid]) for sid in SERIES)
))

output = []

for date in common_dates:
    y2 = data["DGS2"][date]
    y5 = data["DGS5"][date]
    y10 = data["DGS10"][date]
    y30 = data["DGS30"][date]

    # Nelson-Siegel-inspired descriptive curve factors.
    level = (y2 + y5 + y10 + y30) / 4

    # Conventional long-minus-short slope.
    slope_10y2y = y10 - y2

    # 2s5s10s butterfly curvature.
    curvature_2s5s10s = 2 * y5 - y2 - y10

    # Alternative 2s10s30s butterfly.
    curvature_2s10s30s = 2 * y10 - y2 - y30

    fred_spread = official_spread.get(date)

    spread_difference = (
        slope_10y2y - fred_spread
        if fred_spread is not None else None
    )

    output.append({
        "date": date,
        "DGS2": y2,
        "DGS5": y5,
        "DGS10": y10,
        "DGS30": y30,
        "curve_level": level,
        "slope_10y2y": slope_10y2y,
        "curvature_2s5s10s": curvature_2s5s10s,
        "curvature_2s10s30s": curvature_2s10s30s,
        "T10Y2Y_FRED": fred_spread,
        "T10Y2Y_calculated": slope_10y2y,
        "spread_difference": spread_difference,
    })

output_path = OUT / "treasury_yield_curve_daily.csv"

with output_path.open("w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=output[0].keys())
    writer.writeheader()
    writer.writerows(output)

differences = [
    abs(row["spread_difference"])
    for row in output
    if row["spread_difference"] is not None
]

print("=" * 80)
print("POLARIS 2.0 — TREASURY YIELD CURVE")
print("=" * 80)
print(f"Rows: {len(output):,}")
print(f"First date: {output[0]['date']}")
print(f"Last date:  {output[-1]['date']}")
print(f"Output: {output_path}")

print("\nSpread cross-validation:")
print(f"Matched observations: {len(differences):,}")
print(f"Mean absolute difference: {sum(differences)/len(differences):.8f}")
print(f"Maximum absolute difference: {max(differences):.8f}")
print(f"Exact matches: {sum(x == 0 for x in differences):,}")

print("\nLatest observations:")
for row in output[-5:]:
    print(
        row["date"],
        f"2Y={row['DGS2']:.3f}",
        f"5Y={row['DGS5']:.3f}",
        f"10Y={row['DGS10']:.3f}",
        f"30Y={row['DGS30']:.3f}",
        f"Slope={row['slope_10y2y']:.3f}",
        f"Curvature={row['curvature_2s5s10s']:.3f}",
    )
