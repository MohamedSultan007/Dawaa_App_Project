"""Reclassify BNF 04.07.01 and 04.07.02 analgesics under Pain & Anti-Inflammatories (Chapter 10)."""
import gzip
from pathlib import Path
import shutil
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "output/dawaa_en.db"
ASSET_PATH = ROOT.parent / "dawaa_app/assets/db/dawaa_en.db.gz"

TARGET_CHAPTER = "10"
TARGET_SECTION = "1004"
TARGET_SECTION_NAME = "Non-Opioid & Opioid Analgesics"
SOURCE_SECTION = "0407"
SOURCE_SECTION_RENAMED = "Neuropathic Pain & Migraine"
REMAPPED_PARAGRAPHS = ("040701", "040702")


def main():
    placeholders = ",".join("?" for _ in REMAPPED_PARAGRAPHS)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO bnf_sections (code, chapter_code, name, eg_count, uk_count, display_order)
            VALUES (?, ?, ?, 0, 0, 999)
            ON CONFLICT(code) DO UPDATE SET
                chapter_code = excluded.chapter_code,
                name = excluded.name
            """,
            (TARGET_SECTION, TARGET_CHAPTER, TARGET_SECTION_NAME),
        )
        conn.execute(
            "UPDATE bnf_sections SET name = ? WHERE code = ?",
            (SOURCE_SECTION_RENAMED, SOURCE_SECTION),
        )
        conn.execute(
            f"""
            UPDATE bnf_paragraphs
            SET chapter_code = ?, section_code = ?
            WHERE code IN ({placeholders})
            """,
            (TARGET_CHAPTER, TARGET_SECTION, *REMAPPED_PARAGRAPHS),
        )
        conn.execute(
            f"""
            UPDATE products
            SET bnf_chapter_code = ?, bnf_section_code = ?
            WHERE bnf_paragraph_code IN ({placeholders})
            """,
            (TARGET_CHAPTER, TARGET_SECTION, *REMAPPED_PARAGRAPHS),
        )
        conn.execute(
            f"""
            UPDATE ingredients
            SET bnf_chapter_code = ?, bnf_section_code = ?
            WHERE bnf_paragraph_code IN ({placeholders})
            """,
            (TARGET_CHAPTER, TARGET_SECTION, *REMAPPED_PARAGRAPHS),
        )

        # Recompute EG and UK counts across chapters, sections, and paragraphs.
        for table, prod_col in (
            ("bnf_chapters", "bnf_chapter_code"),
            ("bnf_sections", "bnf_section_code"),
            ("bnf_paragraphs", "bnf_paragraph_code"),
        ):
            conn.execute(f"UPDATE {table} SET eg_count = 0, uk_count = 0")
            counts = conn.execute(
                f"""
                SELECT {prod_col},
                       SUM(CASE WHEN market = 'EG' THEN 1 ELSE 0 END),
                       SUM(CASE WHEN market = 'UK' THEN 1 ELSE 0 END)
                FROM products
                GROUP BY {prod_col}
                """
            ).fetchall()
            conn.executemany(
                f"UPDATE {table} SET eg_count = ?, uk_count = ? WHERE code = ?",
                [(eg, uk, code) for code, eg, uk in counts],
            )

        # Recompute section display_order for affected chapters using existing clinic-frequency rule.
        for ch_code in ("04", "10"):
            secs = conn.execute(
                """
                SELECT code FROM bnf_sections
                WHERE chapter_code = ?
                ORDER BY CASE WHEN code LIKE '%99' OR code LIKE '%98' THEN 1 ELSE 0 END,
                         eg_count DESC, uk_count DESC, code ASC
                """,
                (ch_code,),
            ).fetchall()
            for idx, (sc,) in enumerate(secs, 1):
                conn.execute(
                    "UPDATE bnf_sections SET display_order = ? WHERE code = ?",
                    (idx, sc),
                )

        conn.commit()
        conn.execute("ANALYZE;")
        conn.execute("VACUUM;")

    temp = ASSET_PATH.with_suffix(".tmp")
    with DB_PATH.open("rb") as src, gzip.open(temp, "wb", compresslevel=9) as dst:
        shutil.copyfileobj(src, dst)
    temp.replace(ASSET_PATH)


if __name__ == "__main__":
    main()
