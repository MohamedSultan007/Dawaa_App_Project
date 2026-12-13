import json, os, re, sqlite3, time, urllib.error, urllib.parse, urllib.request

DB_PATH = "output/dawaa.db"
CACHE_PATH = "output/ar_cache_structure.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) DawaaLocalizer/1.0"}

# Known pharma companies (Egypt + multinational)
MFR_AR = {
    "EVA PHARMA": "إيفا فارما",
    "EIPICO": "إيبيكو للأدوية",
    "EPICO": "إيبيكو للأدوية",
    "AMOUN": "آمون للأدوية",
    "PHARCO": "فاركو للأدوية",
    "SEDICO": "سيديكو للأدوية",
    "HIKMA PHARMA": "الحكمة للأدوية",
    "HIKMA": "الحكمة للأدوية",
    "NOVARTIS": "نوفارتس",
    "SANOFI": "سانوفي",
    "SANOFI AVENTIS": "سانوفي أفينتس",
    "PFIZER": "فايزر",
    "GSK": "جلاكسو سميث كلاين",
    "GLAXOSMITHKLINE": "جلاكسو سميث كلاين",
    "ASTRAZENECA": "أسترازينيكا",
    "MARCYRL": "ماركيرل للأدوية",
    "APEX": "أبيكس فارما",
    "MULTI-APEX": "مالتي أبيكس فارما",
    "GLOBAL NAPI": "جلوبال نابي للأدوية",
    "MEPACO": "ميباكو للأدوية",
    "CID": "سيد للأدوية",
    "MEMPHIS": "ممفيس للأدوية",
    "KAHIRA": "القاهرة للأدوية",
    "NILE": "النيل للأدوية",
    "ALEXANDRIA": "الإسكندرية للأدوية",
    "MISR": "مصر للأدوية",
    "RAMEDA": "راميدا للأدوية",
    "MINAPHARM": "مينا فارم",
    "MUP": "المهن الطبية للأدوية",
    "ADWIA": "أدويا للأدوية",
    "SIGMA": "سيجما للأدوية",
    "BORG": "برج للأدوية",
    "OCTOBER PHARMA": "أكتوبر فارما",
    "EUROPEAN EGYPTIAN": "الأوروبية المصرية للأدوية",
    "BAYER": "باير",
    "SERVIER": "سيرفييه",
    "ABBOTT": "أبوت",
    "MERCK": "ميرك",
    "MSD": "إم إس دي",
    "ROCHE": "روش",
    "ELI LILLY": "إيلي ليلي",
    "LILLY": "إيلي ليلي",
    "JANSSEN": "جانسن",
    "TAKEDA": "تاكيدا",
    "BOEHRINGER INGELHEIM": "بوهرنجر إنجلهايم",
    "ALCON": "ألكون",
    "ORCHIDIA": "أوركيديا للأدوية",
    "SPIMACO": "سبيماكو الدوائية",
    "JULPHAR": "جلفار",
    "TABUK": "تبوك الدوائية",
    "EGYPHAR": "إيجي فار",
    "EGYPT OTSUKA": "مصر أوتسوكا",
    "COPAD": "كوباد للأدوية",
    "HI PHARM": "هاي فارم",
    "UNI PHARMA": "يوني فارما",
    "UNIPHARMA": "يوني فارما",
    "MASH PREMIERE": "ماش بريميير",
    "WESTERN": "ويسترن فارما",
    "PHARAONIA": "فرعونية للأدوية",
    "CHEMIPHARM": "كيميفارم",
    "DELTA PHARMA": "دلتا فارما",
    "UTOPIA": "يوتوبيا فارما",
    "AL ANDALOUS": "الأندلس الطبية",
    "ANDALOUS": "الأندلس الطبية",
    "NORGINE": "نورجين",
    "MUNDI PHARMA": "موندي فارما",
    "MUNDIPHARMA": "موندي فارما",
    "FERRING": "فيرينج",
    "NOVO NORDISK": "نوفو نورديسك",
    "CHIESI": "كيسي",
    "MENARINI": "ميناريني",
    "SANDOZ": "ساندوز",
    "TEVA": "تيفا",
    "VIATRIS": "فياتريس",
    "MYLAN": "مايلان",
    "RATIOPHARM": "راتيوفارم",
    "STADA": "ستادا",
    "DR REDDY": "دكتور ريديز",
    "CIPLA": "سيبلا",
    "SUN PHARMA": "صن فارما",
}

# Pharmaceutical dosage forms & modifiers (longest phrases first)
PHARMA_TERMS_AR = [
    ("powder and solvent for solution for injection", "بودرة ومذيب لمحلول الحقن"),
    ("powder and solvent for suspension for injection", "بودرة ومذيب لمعلق الحقن"),
    ("powder for solution for infusion", "بودرة لمحلول التسريب الوريدي"),
    ("powder for solution for injection", "بودرة لمحلول الحقن"),
    ("concentrate for solution for infusion", "مركز لمحلول التسريب الوريدي"),
    ("solution for injection pre-filled syringes", "محلول للحقن في سرنجات معبأة مسبقاً"),
    ("solution for injection pre-filled pens", "محلول للحقن في أقلام معبأة مسبقاً"),
    ("solution for injection cartridges", "خراطيش محلول للحقن"),
    ("solution for injection ampoules", "أمبولات محلول للحقن"),
    ("solution for injection vials", "فيال محلول للحقن"),
    ("suspension for injection", "معلق للحقن"),
    ("solution for injection", "محلول للحقن"),
    ("solution for infusion", "محلول للتسريب الوريدي"),
    ("emulsion for infusion", "مستحلب للتسريب الوريدي"),
    ("gastro-resistant tablets", "أقراص مقاومة لحمض المعدة"),
    ("gastro-resistant capsules", "كبسولات مقاومة لحمض المعدة"),
    ("modified-release tablets", "أقراص ممتدة المفعول"),
    ("modified-release capsules", "كبسولات ممتدة المفعول"),
    ("prolonged-release tablets", "أقراص ممتدة المفعول"),
    ("sustained-release tablets", "أقراص ممتدة المفعول"),
    ("orodispersible tablets", "أقراص سريعة الذوبان بالفم"),
    ("effervescent tablets", "أقراص فوارة"),
    ("dispersible tablets", "أقراص قابلة للذوبان"),
    ("chewable tablets", "أقراص للمضغ"),
    ("sublingual tablets", "أقراص تحت اللسان"),
    ("buccal tablets", "أقراص شدقية"),
    ("film-coated tablets", "أقراص مغلفة"),
    ("coated tablets", "أقراص مغلفة"),
    ("oral suspension sugar free", "معلق فموي خالي من السكر"),
    ("oral solution sugar free", "محلول فموي خالي من السكر"),
    ("oral suspension", "معلق فموي"),
    ("oral solution", "محلول فموي"),
    ("oral drops", "نقط للفم"),
    ("oral powder", "بودرة فموية"),
    ("oral liquid", "سائل فموي"),
    ("oral gel", "جل للفم"),
    ("oral spray", "بخاخ للفم"),
    ("eye drops preservative free", "قطرة عين خالية من المواد الحافظة"),
    ("eye drops single dose", "قطرة عين أحادية الجرعة"),
    ("eye drops", "قطرة للعين"),
    ("eye ointment", "مرهم للعين"),
    ("eye gel", "جل للعين"),
    ("ear drops", "قطرة للأذن"),
    ("ear spray", "بخاخ للأذن"),
    ("nasal spray", "بخاخ للأنف"),
    ("nasal drops", "قطرة للأنف"),
    ("nasal ointment", "مرهم للأنف"),
    ("pressurised inhalation", "بخاخ استنشاق مضغوط"),
    ("inhalation powder", "بودرة للاستنشاق"),
    ("nebuliser liquid", "سائل لجهاز الاستنشاق"),
    ("nebuliser suspension", "معلق لجهاز الاستنشاق"),
    ("breath actuated inhaler", "بخاخ استنشاق تلقائي"),
    ("transdermal patches", "لصقات جلدية"),
    ("rectal ointment", "مرهم شرجي"),
    ("rectal foam", "رغوة شرجية"),
    ("rectal solution", "محلول شرجي"),
    ("vaginal cream", "كريم مهبلي"),
    ("vaginal gel", "جل مهبلي"),
    ("vaginal tablets", "أقراص مهبلية"),
    ("vaginal pessaries", "تحاميل مهبلية"),
    ("cutaneous emulsion", "مستحلب جلدي"),
    ("cutaneous solution", "محلول جلدي"),
    ("scalp application", "محلول لفروة الرأس"),
    ("scalp lotion", "لوشن لفروة الرأس"),
    ("pre-filled syringes", "سرنجات معبأة مسبقاً"),
    ("pre-filled syringe", "سرنجة معبأة مسبقاً"),
    ("pre-filled pens", "أقلام معبأة مسبقاً"),
    ("pre-filled pen", "قلم معبأ مسبقاً"),
    ("preservative free", "خالي من المواد الحافظة"),
    ("sugar free", "خالي من السكر"),
    ("unit dose", "جرعة واحدة"),
    ("single dose", "جرعة واحدة"),
    ("modified-release", "ممتد المفعول"),
    ("gastro-resistant", "مقاوم لحمض المعدة"),
    ("effervescent", "فوار"),
    ("dispersible", "قابل للذوبان"),
    ("chewable", "للمضغ"),
    ("sublingual", "تحت اللسان"),
    ("tablets", "أقراص"),
    ("tablet", "قرص"),
    ("capsules", "كبسولات"),
    ("capsule", "كبسولة"),
    ("caplets", "أقراص مغلفة"),
    ("syrup", "شراب"),
    ("elixir", "إكسير"),
    ("suspension", "معلق"),
    ("solution", "محلول"),
    ("emulsion", "مستحلب"),
    ("injection", "حقن"),
    ("infusion", "تسريب وريدي"),
    ("cream", "كريم"),
    ("ointment", "مرهم"),
    ("gel", "جل"),
    ("lotion", "لوشن"),
    ("shampoo", "شامبو"),
    ("foam", "رغوة"),
    ("paste", "معجون"),
    ("powder", "بودرة"),
    ("granules", "حبيبات"),
    ("sachets", "أكياس"),
    ("sachet", "كيس"),
    ("drops", "قطرة"),
    ("spray", "بخاخ"),
    ("inhaler", "بخاخ استنشاق"),
    ("inhalation", "استنشاق"),
    ("suppositories", "لبوس"),
    ("suppository", "لبوس"),
    ("pessaries", "تحاميل مهبلية"),
    ("pessary", "تحميلة مهبلية"),
    ("enema", "حقنة شرجية"),
    ("patches", "لصقات"),
    ("patch", "لصقة"),
    ("lozenges", "أقراص استحلاب"),
    ("pastilles", "أقراص استحلاب"),
    ("mouthwash", "غسول للفم"),
    ("ampoules", "أمبولات"),
    ("ampoule", "أمبول"),
    ("vials", "فيال"),
    ("vial", "فيال"),
    ("cartridges", "خراطيش"),
    ("bottles", "زجاجات"),
    ("bottle", "زجاجة"),
    ("liquid", "سائل"),
    ("oral", "فموي"),
    ("topical", "موضعي"),
    ("rectal", "شرجي"),
    ("vaginal", "مهبلي"),
    ("nasal", "للأنف"),
    ("with", "مع"),
    ("and", "و"),
    ("for", "لـ"),
    ("in", "في"),
    ("dose", "جرعة"),
    ("doses", "جرعات"),
    ("pack", "عبوة"),
    ("adult", "للكبار"),
    ("adults", "للكبار"),
    ("children", "للأطفال"),
    ("paediatric", "للأطفال"),
    ("infant", "للرضع"),
    ("infants", "للرضع"),
    ("extra", "إكسترا"),
    ("forte", "فورت"),
    ("plus", "بلس"),
    ("max", "ماكس"),
    ("junior", "جونيور"),
    ("baby", "بيبي"),
    ("tabs", "أقراص"),
    ("tab", "قرص"),
    ("caps", "كبسولات"),
    ("cap", "كبسولة"),
    ("susp", "معلق"),
    ("syr", "شراب"),
    ("inj", "حقن"),
    ("amp", "أمبول"),
    ("supp", "لبوس"),
    ("eff", "فوار"),
    ("oint", "مرهم"),
    ("cr", "كريم"),
]

# Precompile regexes for pharma terms
PHARMA_RE = [
    (re.compile(r"\b" + re.escape(en) + r"\b", re.IGNORECASE), ar)
    for en, ar in PHARMA_TERMS_AR
]

UNIT_MAP = {
    "micrograms": "ميكروجرام",
    "microgram": "ميكروجرام",
    "mcg": "ميكروجرام",
    "mg": "مجم",
    "ml": "مل",
    "gm": "جم",
    "g": "جم",
    "kg": "كجم",
    "l": "لتر",
    "iu": "وحدة دولية",
    "units": "وحدة",
    "unit": "وحدة",
    "mmol": "مليمول",
    "kcal": "سعر حراري",
    "hrs": "ساعات",
    "hour": "ساعة",
    "hours": "ساعات",
    "hr": "ساعة",
    "actuation": "بخة",
    "actuations": "بخة",
    "blister": "شريط",
    "blisters": "شرائط",
    "device": "جهاز",
}
UNIT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(micrograms?|mcg|mg|ml|gm|kg|iu|units?|mmol|kcal|hours?|hrs?|hr|actuations?|g|l)\b",
    re.IGNORECASE,
)
STANDALONE_UNIT_RE = re.compile(
    r"(?:/|\b)(micrograms?|mcg|mg|ml|gm|kg|iu|units?|mmol|kcal|hours?|hrs?|actuations?|blisters?|device|g|l)\b",
    re.IGNORECASE,
)


def transliterate_word(word: str) -> str:
    w = word.lower()
    if not w:
        return ""
    out = []
    i = 0
    n = len(w)
    while i < n:
        rem = w[i:]
        if rem.startswith("tion"):
            out.append("شن"); i += 4
        elif rem.startswith("sion"):
            out.append("جن"); i += 4
        elif rem.startswith("ph"):
            out.append("ف"); i += 2
        elif rem.startswith("sh"):
            out.append("ش"); i += 2
        elif rem.startswith("ch"):
            out.append("ك" if i > 0 and w[i-1] in "aeiou" else "تش"); i += 2
        elif rem.startswith("th"):
            out.append("ث"); i += 2
        elif rem.startswith("kh"):
            out.append("خ"); i += 2
        elif rem.startswith("gh"):
            out.append("غ"); i += 2
        elif rem.startswith("ck"):
            out.append("ك"); i += 2
        elif rem.startswith("qu"):
            out.append("كو"); i += 2
        elif rem.startswith("oo"):
            out.append("و"); i += 2
        elif rem.startswith("ee") or rem.startswith("ea"):
            out.append("ي"); i += 2
        elif rem.startswith("ou") or rem.startswith("ow"):
            out.append("او"); i += 2
        elif rem.startswith("ai") or rem.startswith("ay"):
            out.append("اي"); i += 2
        else:
            c = w[i]
            if c == "c":
                nxt = w[i + 1] if i + 1 < n else ""
                out.append("س" if nxt in "eiy" else "ك")
            elif c == "a":
                out.append("أ" if i == 0 else "ا")
            elif c == "e":
                if i == 0:
                    out.append("إي")
                elif i == n - 1 and n > 2:
                    pass  # silent trailing e
                else:
                    out.append("ي")
            elif c == "i":
                out.append("إي" if i == 0 else "ي")
            elif c == "o":
                out.append("أو" if i == 0 else "و")
            elif c == "u":
                out.append("أو" if i == 0 else "و")
            else:
                table = {
                    "b": "ب", "d": "د", "f": "ف", "g": "ج", "h": "ه",
                    "j": "ج", "k": "ك", "l": "ل", "m": "م", "n": "ن",
                    "p": "ب", "q": "ك", "r": "ر", "s": "س", "t": "ت",
                    "v": "ف", "w": "و", "x": "كس", "y": "ي", "z": "ز",
                }
                out.append(table.get(c, c))
            i += 1
    return "".join(out)


def transliterate_remaining_latin(text: str) -> str:
    if not text:
        return text
    return re.sub(r"[A-Za-z]+", lambda m: transliterate_word(m.group(0)), text)


def load_cache():
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def save_cache(cache):
    with open(CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False)


def google_translate_text(text: str) -> str:
    params = urllib.parse.urlencode({
        "client": "gtx",
        "sl": "en",
        "tl": "ar",
        "dt": "t",
        "q": text,
    })
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                parts = [seg[0] for seg in (data[0] or []) if seg and seg[0]]
                return "".join(parts).strip()
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(3 * (attempt + 1))
                continue
            time.sleep(1.5)
        except Exception:
            time.sleep(1.5)
    return ""


def translate_chunk_safe(items):
    """Translates a list of strings preserving exact 1-to-1 alignment via binary fallback."""
    if not items:
        return []
    joined = "\n".join(x.replace("\n", " ").strip() for x in items)
    tr = google_translate_text(joined)
    if tr:
        lines = [ln.strip() for ln in tr.split("\n") if ln.strip() != ""]
        if len(lines) == len(items):
            return lines
    if len(items) == 1:
        res = google_translate_text(items[0])
        return [res if res else transliterate_remaining_latin(items[0])]
    mid = len(items) // 2
    return translate_chunk_safe(items[:mid]) + translate_chunk_safe(items[mid:])


def translate_many(label: str, texts: list, cache: dict, max_items=25, max_chars=1050):
    unique = []
    seen = set()
    for t in texts:
        if not t or not t.strip():
            continue
        k = t.strip()
        if k in cache or k in seen:
            continue
        if not re.search(r"[A-Za-z]", k):
            cache[k] = k
            continue
        seen.add(k)
        unique.append(k)

    if not unique:
        print(f"  [{label}] 0 new items (all cached).")
        return

    # Pack into batches under max_items and max_chars
    batches = []
    cur, cur_len = [], 0
    for item in unique:
        if cur and (len(cur) >= max_items or cur_len + len(item) + 1 > max_chars):
            batches.append(cur)
            cur, cur_len = [], 0
        cur.append(item)
        cur_len += len(item) + 1
    if cur:
        batches.append(cur)

    print(f"  [{label}] Translating {len(unique):,} unique strings in {len(batches)} batches...", flush=True)
    t0 = time.time()
    done = 0
    for bi, batch in enumerate(batches, 1):
        translated = translate_chunk_safe(batch)
        for src, dst in zip(batch, translated):
            # Ensure zero leftover Latin characters
            dst_clean = transliterate_remaining_latin(dst) if re.search(r"[A-Za-z]", dst) else dst
            cache[src] = dst_clean.strip() or transliterate_remaining_latin(src)
        done += len(batch)
        if bi % 15 == 0 or bi == len(batches):
            save_cache(cache)
            elapsed = time.time() - t0
            print(f"    [{label}] {done:,}/{len(unique):,} ({done*100//len(unique)}%) in {elapsed:.1f}s", flush=True)
        time.sleep(0.12)
    save_cache(cache)


def infer_uk_route(name_en: str):
    low = (name_en or "").lower()
    if any(k in low for k in ("tablet", "capsule", "caplet", "lozenge", "pastille")):
        return ("ORAL.SOLID", "أقراص / كبسولات (فموي)")
    if any(k in low for k in ("oral solution", "oral suspension", "syrup", "elixir", "oral drops", "oral liquid")):
        return ("ORAL.LIQUID", "شراب / معلق (فموي)")
    if any(k in low for k in ("injection", "infusion", "syringe", "ampoule", "vial", "cartridge", "pen")):
        return ("INJECTION", "حقن")
    if any(k in low for k in ("eye drop", "eye ointment", "eye gel", "ophthalmic")):
        return ("EYE", "قطرة / مرهم للعين")
    if any(k in low for k in ("ear drop", "ear spray")):
        return ("EAR", "قطرة للأذن")
    if any(k in low for k in ("nasal spray", "nasal drop", "nasal ointment")):
        return ("NASAL", "بخاخ / قطرة للأنف")
    if any(k in low for k in ("inhal", "nebulis", "accuhaler", "turbohaler", "evohaler")):
        return ("INHALATION", "استنشاق / بخاخ للصدر")
    if any(k in low for k in ("suppositor", "enema", "rectal")):
        return ("RECTAL", "لبوس / شرجي")
    if any(k in low for k in ("vaginal", "pessar")):
        return ("VAGINAL", "مهبلي")
    if any(k in low for k in ("mouthwash", "oral gel", "oral spray", "buccal", "dental")):
        return ("MOUTH", "للفم والأسنان")
    if any(k in low for k in ("cream", "ointment", "gel", "lotion", "shampoo", "cutaneous", "scalp", "patch", "foam", "paste")):
        return ("TOPICAL", "موضعي (كريم / مرهم / جل)")
    if "spray" in low:
        return ("SPRAY", "بخاخ")
    if "effervescent" in low:
        return ("EFF", "فوار")
    if any(k in low for k in ("sachet", "powder", "granules", "oral")):
        return ("ORAL", "عن طريق الفم")
    return ("OTHERS", "أخرى")


def localize_uk_trade_name(name_en: str, ing_pairs: list) -> str:
    txt = name_en or ""
    # 1. Replace linked ingredient names (longest first)
    for en_ing, ar_ing in sorted(ing_pairs, key=lambda x: len(x[0]), reverse=True):
        if en_ing and ar_ing and len(en_ing) >= 3:
            txt = re.sub(re.escape(en_ing), ar_ing, txt, flags=re.IGNORECASE)
            # Also try without parentheticals
            base = re.sub(r"\([^)]*\)", "", en_ing).strip()
            if base and len(base) >= 3 and base != en_ing:
                txt = re.sub(re.escape(base), ar_ing, txt, flags=re.IGNORECASE)
    # 2. Replace numeric units like 5mg, 100ml, 200micrograms
    txt = UNIT_RE.sub(lambda m: f"{m.group(1)} {UNIT_MAP.get(m.group(2).lower(), m.group(2))}", txt)
    # 3. Replace known pharmaceutical forms & phrases
    for pat, ar in PHARMA_RE:
        txt = pat.sub(ar, txt)
    # 4. Replace remaining standalone units like /ml or /5ml
    txt = STANDALONE_UNIT_RE.sub(
        lambda m: ("/" if m.group(0).startswith("/") else "") + UNIT_MAP.get(m.group(1).lower(), m.group(1)),
        txt,
    )
    # 5. Transliterate any remaining Latin brand tokens
    txt = transliterate_remaining_latin(txt)
    txt = re.sub(r"\s+", " ", txt).strip()
    return txt


def localize_eg_trade_name(name_ar: str, name_en: str) -> str:
    txt = (name_ar or "").strip() or (name_en or "").strip()
    if not re.search(r"[A-Za-z]", txt):
        return txt
    txt = UNIT_RE.sub(lambda m: f"{m.group(1)} {UNIT_MAP.get(m.group(2).lower(), m.group(2))}", txt)
    for pat, ar in PHARMA_RE:
        txt = pat.sub(ar, txt)
    txt = transliterate_remaining_latin(txt)
    return re.sub(r"\s+", " ", txt).strip()


def localize_manufacturer(mfr_en: str) -> str:
    if not mfr_en or not mfr_en.strip():
        return None
    up = mfr_en.strip().upper()
    if up in MFR_AR:
        return MFR_AR[up]
    for k, v in MFR_AR.items():
        if k in up:
            return v
    # Clean common suffixes then transliterate
    txt = mfr_en.strip()
    txt = re.sub(r"\b(pharma|pharmaceuticals?|pharmaceutical|industries|co\.?|ltd\.?|inc\.?|s\.a\.e\.?|egypt)\b", "", txt, flags=re.I)
    txt = transliterate_remaining_latin(txt)
    txt = re.sub(r"\s+", " ", txt).strip(" ,.-")
    return txt or transliterate_remaining_latin(mfr_en.strip())


def main():
    conn = sqlite3.connect(DB_PATH)
    cache = load_cache()

    # 0. Report current monograph coverage
    eg_tot = conn.execute("SELECT COUNT(*) FROM products WHERE market='EG'").fetchone()[0]
    uk_tot = conn.execute("SELECT COUNT(*) FROM products WHERE market='UK'").fetchone()[0]
    eg_cov = conn.execute("""
        SELECT COUNT(DISTINCT p.id) FROM products p
        JOIN product_ingredients pi ON pi.product_id = p.id
        JOIN ingredient_monographs m ON m.ingredient_id = pi.ingredient_id AND m.lang = 'en'
        WHERE p.market = 'EG'
    """).fetchone()[0]
    uk_cov = conn.execute("""
        SELECT COUNT(DISTINCT p.id) FROM products p
        JOIN product_ingredients pi ON pi.product_id = p.id
        JOIN ingredient_monographs m ON m.ingredient_id = pi.ingredient_id AND m.lang = 'en'
        WHERE p.market = 'UK'
    """).fetchone()[0]
    print("=== Current Clinical Monograph Coverage ===")
    print(f"  EG products with full clinical monograph: {eg_cov:,}/{eg_tot:,} ({eg_cov*100/eg_tot:.1f}%)")
    print(f"  UK products with full clinical monograph: {uk_cov:,}/{uk_tot:,} ({uk_cov*100/uk_tot:.1f}%)")
    print(f"  Combined coverage: {eg_cov+uk_cov:,}/{eg_tot+uk_tot:,} ({(eg_cov+uk_cov)*100/(eg_tot+uk_tot):.1f}%)\n")

    # 1. Translate BNF sections (111) & paragraphs (383)
    print("1) Translating BNF Tree (sections & paragraphs)...")
    sec_rows = conn.execute("SELECT code, name_en FROM bnf_sections").fetchall()
    par_rows = conn.execute("SELECT code, name_en FROM bnf_paragraphs").fetchall()
    translate_many("BNF Sections", [r[1] for r in sec_rows], cache)
    translate_many("BNF Paragraphs", [r[1] for r in par_rows], cache)

    conn.executemany(
        "UPDATE bnf_sections SET name_ar = ? WHERE code = ?",
        [(cache.get(n.strip(), transliterate_remaining_latin(n)), c) for c, n in sec_rows],
    )
    conn.executemany(
        "UPDATE bnf_paragraphs SET name_ar = ? WHERE code = ?",
        [(cache.get(n.strip(), transliterate_remaining_latin(n)), c) for c, n in par_rows],
    )
    conn.commit()

    # 2. Translate all active ingredient names
    print("\n2) Translating Active Ingredients (8,097)...")
    ing_rows = conn.execute("SELECT id, display_name_en, drug_class_en FROM ingredients").fetchall()
    translate_many("Ingredients", [r[1] for r in ing_rows], cache, max_items=30)

    # 3. Translate all unique drug classes across ingredients & products
    print("\n3) Translating Drug Classes...")
    dclasses = set()
    for _, _, dc in ing_rows:
        if dc and dc.strip():
            dclasses.add(dc.strip())
    for (dc,) in conn.execute("SELECT DISTINCT drug_class_en FROM products WHERE drug_class_en IS NOT NULL"):
        if dc and dc.strip():
            dclasses.add(dc.strip())
    translate_many("Drug Classes", sorted(dclasses), cache, max_items=30)

    ing_updates = []
    ing_ar_map = {}
    ing_en_map = {}
    for iid, disp_en, dc_en in ing_rows:
        disp_ar = cache.get((disp_en or "").strip(), transliterate_remaining_latin(disp_en or ""))
        dc_ar = cache.get((dc_en or "").strip(), transliterate_remaining_latin(dc_en or "")) if dc_en else None
        ing_updates.append((disp_ar, dc_ar, iid))
        ing_ar_map[iid] = disp_ar
        ing_en_map[iid] = disp_en
    conn.executemany(
        "UPDATE ingredients SET display_name_ar = ?, drug_class_ar = ? WHERE id = ?",
        ing_updates,
    )
    conn.commit()

    # 4. Localize all 54,131 products (UK & EG)
    print("\n4) Localizing all 54,131 products to 100% Arabic...")
    prod_ings = {}
    for pid, iid in conn.execute("SELECT product_id, ingredient_id FROM product_ingredients"):
        prod_ings.setdefault(pid, []).append(iid)

    prod_rows = conn.execute("""
        SELECT id, market, trade_name_en, trade_name_ar, scientific_name_en,
               manufacturer_en, drug_class_en, route_en, route_ar
        FROM products
    """).fetchall()

    prod_updates = []
    for pid, mkt, tn_en, tn_ar, sci_en, mfr_en, dc_en, rt_en, rt_ar in prod_rows:
        iids = prod_ings.get(pid, [])
        ing_pairs = [(ing_en_map.get(i, ""), ing_ar_map.get(i, "")) for i in iids]
        if iids:
            sci_ar = " + ".join(dict.fromkeys(ing_ar_map[i] for i in iids if ing_ar_map.get(i)))
        elif sci_en:
            sci_ar = transliterate_remaining_latin(sci_en)
        else:
            sci_ar = None

        dc_ar = cache.get((dc_en or "").strip(), transliterate_remaining_latin(dc_en or "")) if dc_en else None

        if mkt == "UK":
            new_tn_ar = localize_uk_trade_name(tn_en, ing_pairs)
            new_rt_en, new_rt_ar = infer_uk_route(tn_en)
            new_mfr_ar = None
        else:
            new_tn_ar = localize_eg_trade_name(tn_ar, tn_en)
            new_rt_en, new_rt_ar = rt_en, rt_ar
            new_mfr_ar = localize_manufacturer(mfr_en)

        prod_updates.append((new_tn_ar, sci_ar, new_mfr_ar, dc_ar, new_rt_en, new_rt_ar, pid))

    conn.executemany("""
        UPDATE products
        SET trade_name_ar = ?, scientific_name_ar = ?, manufacturer_ar = ?,
            drug_class_ar = ?, route_en = ?, route_ar = ?
        WHERE id = ?
    """, prod_updates)
    conn.commit()

    # 5. Rebuild bilingual FTS5 search indexes
    print("5) Rebuilding bilingual FTS5 indexes...")
    conn.execute("INSERT INTO products_fts(products_fts) VALUES('rebuild');")
    conn.execute("INSERT INTO ingredients_fts(ingredients_fts) VALUES('rebuild');")
    conn.commit()

    # 6. Verification checks (zero Latin chars in Arabic columns)
    latin_uk = conn.execute("SELECT COUNT(*) FROM products WHERE market='UK' AND trade_name_ar GLOB '*[A-Za-z]*'").fetchone()[0]
    latin_eg = conn.execute("SELECT COUNT(*) FROM products WHERE market='EG' AND trade_name_ar GLOB '*[A-Za-z]*'").fetchone()[0]
    latin_par = conn.execute("SELECT COUNT(*) FROM bnf_paragraphs WHERE name_ar GLOB '*[A-Za-z]*'").fetchone()[0]
    print(f"\nDone! Leftover Latin check -> UK trade_name_ar: {latin_uk} | EG trade_name_ar: {latin_eg} | BNF paragraphs: {latin_par}")

    print("\n--- Sample Localized BNF Tree ---")
    for r in conn.execute("SELECT name_en, name_ar FROM bnf_paragraphs LIMIT 5"):
        print(" ", r)

    print("\n--- Sample Localized Products (Search: 'أملوديبين') ---")
    for r in conn.execute("""
        SELECT p.market, p.trade_name_ar, p.scientific_name_ar, p.route_ar, p.price_egp
        FROM products_fts f JOIN products p ON p.id = f.rowid
        WHERE products_fts MATCH 'أملوديبين'
        LIMIT 6
    """):
        print(" ", r)

    conn.close()


if __name__ == "__main__":
    main()
