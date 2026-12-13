import csv, gzip
from collections import Counter

path = "raw/egyptian_drugs.csv.gz"
with gzip.open(path, "rt", encoding="utf-8-sig", errors="replace") as f:
    reader = csv.DictReader(f)
    cols = reader.fieldnames or []
    rows = list(reader)

print(f"Total rows: {len(rows):,}")
print(f"Columns ({len(cols)}): {cols}\n")

print("--- Sample (first 3 rows) ---")
for i, r in enumerate(rows[:3], 1):
    print(f"[{i}]", {k: (v[:80] + "..." if v and len(v) > 80 else v) for k, v in r.items()})

print("\n--- Column stats (non-empty & unique) ---")
for c in cols:
    vals = [r[c].strip() for r in rows if r.get(c) and r[c].strip()]
    uniq = len(set(v.lower() for v in vals))
    top3 = [k for k, _ in Counter(vals).most_common(3)]
    print(f"• {c}: {len(vals):,}/{len(rows):,} filled | {uniq:,} unique | top: {top3}")
