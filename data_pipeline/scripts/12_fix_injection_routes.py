"""Correct reviewed v3 route mistakes before packaging the English asset."""
import gzip
from pathlib import Path
import shutil
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "output/dawaa_en.db"
ASSET = ROOT.parent / "dawaa_app/assets/db/dawaa_en.db.gz"
# Explicit conflicting forms in products marked Injection in the source.
CORRECTIONS = {
    ("TOPICAL", "Topical"): {
        8921: "Gabapentin 6% gel", 8922: "Gabapentin 6% cream",
        27505: "Pentrax 4.3% shampoo", 27737: "Penciclovir 1% cream",
        28902: "Ametop 4% gel dispensing pack", 39921: "IN HAIR LOTION",
    },
    ("EYE", "Ophthalmic (Eye)"): {
        10610: "Phenoxymethylpenicillin 0.3% eye drops",
        25030: "Cyclopentolate 0.5% eye drops", 25031: "Cyclopentolate 1% eye drops",
        25170: "Betoptic 0.25% suspension eye drops",
        25171: "Betoptic 0.25% eye drops suspension 0.25ml unit dose",
    },
    ("DENTAL", "Oral / Dental"): {
        28946: "Oraqix 25mg/25mg/g periodontal gel 1.7g cartridges",
        28947: "Oraqix 25mg/25mg/g periodontal gel 1.7g cart with dispenser",
    },
}


def main():
    with sqlite3.connect(ROOT / "output/dawaa.db") as db:
        db.execute("ATTACH DATABASE ? AS app", (str(DB),))
        for (code, route), items in CORRECTIONS.items():
            for iid, name in items.items():
                db.execute("""UPDATE products SET route_en=?
                              WHERE id=? AND trade_name_en=? AND route_en='INJECTION'""",
                           (code, iid, name))
                db.execute("""UPDATE app.products SET route=?
                              WHERE id=? AND trade_name=? AND route='Injection'""",
                           (route, iid, name))
    temp = ASSET.with_suffix(".tmp")
    with DB.open("rb") as src, gzip.open(temp, "wb", compresslevel=9) as dst:
        shutil.copyfileobj(src, dst)
    temp.replace(ASSET)


if __name__ == "__main__":
    main()
