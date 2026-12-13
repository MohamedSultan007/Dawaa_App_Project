import csv, json, urllib.request
from collections import Counter

API_URL = "https://opendata.nhsbsa.net/api/3/action/package_show?id=bnf-code-information-current-year"
OUT_CSV = "raw/nhsbsa_bnf_current.csv"

print("Fetching latest NHSBSA BNF metadata...")
with urllib.request.urlopen(API_URL, timeout=30) as resp:
    data = json.loads(resp.read().decode("utf-8"))

resources = [
    r for r in data["result"]["resources"]
    if (r.get("format") or "").upper() in ("CSV", "TEXT/CSV") or (r.get("url") or "").lower().endswith(".csv")
]
resources.sort(key=lambda r: r.get("last_modified") or r.get("created") or "")
latest = resources[-1]
print(f"Latest resource: {latest.get('name')}")
print(f"URL: {latest['url']}")

def progress(blocks, block_size, total):
    if total > 0:
        pct = min(100, blocks * block_size * 100 // total)
        print(f"\rDownloading: {pct}% ({blocks * block_size / (1024*1024):.1f} MB)", end="", flush=True)

urllib.request.urlretrieve(latest["url"], OUT_CSV, reporthook=progress)
print("\nDownload complete. Inspecting...")

chapters = Counter()
substances = set()
products = set()
total_rows = 0
med_rows = 0

with open(OUT_CSV, "r", encoding="utf-8-sig", errors="replace") as f:
    reader = csv.DictReader(f)
    print("Columns:", reader.fieldnames)
    for r in reader:
        total_rows += 1
        ch_code = (r.get("BNF_CHAPTER_CODE") or "").strip()
        ch_name = (r.get("BNF_CHAPTER") or "").strip()
        if ch_code.isdigit() and 1 <= int(ch_code) <= 15:
            med_rows += 1
            chapters[f"{int(ch_code):02d} - {ch_name}"] += 1
            sub = (r.get("BNF_CHEMICAL_SUBSTANCE") or "").strip()
            prod = (r.get("BNF_PRODUCT") or "").strip()
            if sub: substances.add(sub.lower())
            if prod: products.add(prod.lower())

print(f"\nTotal rows: {total_rows:,} | Medicine rows (Chapters 01-15): {med_rows:,}")
print(f"Unique active substances (Ch 01-15): {len(substances):,}")
print(f"Unique UK products (Ch 01-15): {len(products):,}")
print("\n--- BNF Chapters (01-15) ---")
for ch, cnt in sorted(chapters.items()):
    print(f"  {ch}: {cnt:,} presentations")
