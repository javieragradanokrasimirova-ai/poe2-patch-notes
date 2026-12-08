import json
import re
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\Javi\.t3\projects\personal\poe2-patch-notes")
CHUNKS_DIR = ROOT / "data" / "chunks"
TRANS_DIR = ROOT / "data" / "translated"
TOOLTIPS_PATH = ROOT / "data" / "processed" / "tooltips.json"
KEYWORDS_PATH = ROOT / "data" / "processed" / "keywords.json"

ENGLISH_LEAK_RE = re.compile(
    r"\b(?:previously|No longer|Now grants|Now has|Supported Skills|increased by|deals \d+% more|While active|instead of|cannot be|Enemies|Target's)\b"
)
CORRUPT_UTF8_RE = re.compile(
    r"[A-Za-záéíóúñÁÉÍÓÚÑ]\?[A-Za-záéíóúñÁÉÍÓÚÑ]|\s\?[A-Za-záéíóúñÁÉÍÓÚÑ]+|\ufffd"
)


def verify_one(chunk_id: str) -> list[str]:
    errors = []
    src_path = CHUNKS_DIR / f"{chunk_id}.json"
    dst_path = TRANS_DIR / f"{chunk_id}.json"
    if not src_path.exists():
        return [f"Missing source chunk: {src_path}"]
    if not dst_path.exists():
        return [f"Missing translated chunk: {dst_path}"]

    try:
        src = json.loads(src_path.read_text(encoding="utf-8"))
        dst = json.loads(dst_path.read_text(encoding="utf-8"))
    except Exception as e:
        return [f"Invalid JSON in {dst_path}: {e}"]

    valid_slugs = set()
    if TOOLTIPS_PATH.exists():
        valid_slugs.update(json.loads(TOOLTIPS_PATH.read_text(encoding="utf-8")).keys())
    if KEYWORDS_PATH.exists():
        valid_slugs.update(json.loads(KEYWORDS_PATH.read_text(encoding="utf-8")).keys())
    for g in src.get("glossary", []):
        valid_slugs.add(g["slug"])

    src_secs = {s["id"]: s for s in src.get("sections", [])}
    dst_secs = {s["id"]: s for s in dst.get("sections", [])}
    if set(src_secs.keys()) != set(dst_secs.keys()):
        missing = sorted(set(src_secs) - set(dst_secs))
        extra = sorted(set(dst_secs) - set(src_secs))
        errors.append(f"Section ID mismatch: missing={missing}, extra={extra}")
    for sid, s in dst_secs.items():
        t_es = (s.get("title_es") or "").strip()
        if not t_es:
            errors.append(f"Section {sid} has empty title_es")
        elif CORRUPT_UTF8_RE.search(t_es):
            errors.append(f"Corrupted UTF-8 '?' in section {sid}: {t_es}")

    src_items = {it["id"]: it for it in src.get("items", [])}
    dst_items = {it["id"]: it for it in dst.get("items", [])}
    if set(src_items.keys()) != set(dst_items.keys()):
        missing = sorted(set(src_items) - set(dst_items))[:10]
        extra = sorted(set(dst_items) - set(src_items))[:10]
        errors.append(
            f"Item ID mismatch (src={len(src_items)}, dst={len(dst_items)}): missing={missing}, extra={extra}"
        )

    unclosed_count = 0
    bad_slugs = set()
    english_leaks = []

    for iid, it in dst_items.items():
        txt = (it.get("text_es") or "").strip()
        if not txt:
            errors.append(f"Item {iid} has empty text_es")
            continue
        # Check balanced {{...}}
        opens = txt.count("{{")
        closes = txt.count("}}")
        if opens != closes:
            unclosed_count += 1
            errors.append(f"Unbalanced braces in {iid}: {txt[:120]}")
        for m in re.finditer(r"\{\{([^}]*)\}\}", txt):
            inner = m.group(1)
            if "|" not in inner:
                errors.append(f"Missing '|' in marker {{{{{inner}}}}} at {iid}")
                continue
            slug, label = inner.split("|", 1)
            if not slug.strip() or not label.strip():
                errors.append(f"Empty slug or label in marker at {iid}: {{{{{inner}}}}}")
            elif valid_slugs and slug not in valid_slugs:
                bad_slugs.add(slug)

        # Strip {{...|...}} markers before English leak check (in case an entity name is English)
        plain = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", txt)
        if CORRUPT_UTF8_RE.search(plain):
            errors.append(f"Corrupted UTF-8 '?' in {iid}: {plain[:120]}")
        if ENGLISH_LEAK_RE.search(plain):
            english_leaks.append((iid, plain[:120]))

    if bad_slugs:
        errors.append(f"Unknown tooltip slugs ({len(bad_slugs)}): {sorted(bad_slugs)[:15]}")
    if len(english_leaks) > 3:
        errors.append(f"Possible untranslated English phrases ({len(english_leaks)}): {english_leaks[:5]}")
    elif english_leaks:
        print(f"  [WARN] {chunk_id} minor English phrase matches (check manually): {english_leaks}")

    return errors


def main():
    args = sys.argv[1:]
    if not args:
        targets = sorted(p.stem for p in TRANS_DIR.glob("chunk_*.json"))
    else:
        targets = [a.replace(".json", "") for a in args]

    if not targets:
        print("No chunks specified or found.")
        sys.exit(1)

    all_ok = True
    for cid in targets:
        errs = verify_one(cid)
        if errs:
            all_ok = False
            print(f"[FAIL] {cid}:")
            for e in errs:
                print(f"  - {e}")
        else:
            dst = json.loads((TRANS_DIR / f"{cid}.json").read_text(encoding="utf-8"))
            print(f"[OK]   {cid}: {len(dst.get('sections', []))} sections, {len(dst.get('items', []))} items verified.")
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
