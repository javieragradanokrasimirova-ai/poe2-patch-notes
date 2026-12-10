import json
import os
import re
import urllib.request
from io import BytesIO
from pathlib import Path
import pymupdf
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
PDF_PATH = ROOT / "source" / "poe2-1.0.pdf"
OUT_PATH = ROOT / "data" / "raw" / "patch-notes-en.json"
TREES_DIR = ROOT / "public" / "images" / "trees"
WEBP_SIZE_LIMIT = 1_500_000
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

CHAPTERS = [
    ("overview", "Overview & League", "Resumen y Nueva Liga"),
    ("new-classes", "New Classes & Skills", "Nuevas Clases y Habilidades"),
    ("uniques", "Unique Items", "Objetos Únicos"),
    ("player", "Player Changes", "Cambios al Jugador"),
    ("ascendancies", "Ascendancy Changes", "Cambios de Ascendencia"),
    ("passive-tree", "Passive Skill Tree", "Árbol de Habilidades Pasivas"),
    ("skills", "Skill Changes", "Cambios de Habilidades"),
    ("supports", "Support Gem Changes", "Gemas de Asistencia"),
    ("items", "Item Changes", "Cambios de Objetos"),
    ("endgame", "Endgame & Leagues", "Endgame y Ligas"),
    ("world-ui", "World, UI & General", "Mundo, Interfaz y General"),
    ("bugfixes", "Bug Fixes", "Corrección de Errores"),
    ("updates", "Updated Patch Notes (8 Dec)", "Actualizaciones (8 de diciembre)"),
]
CHAPTER_META = {cid: (en, es) for cid, en, es in CHAPTERS}

TREE_IMAGE_SPECS = {
    4: ("Knight1.webp", "Knight Ascendancy Tree — Part 1", "Árbol de Ascendencia: Caballero (Parte 1)"),
    5: ("Knight2.webp", "Knight Ascendancy Tree — Part 2", "Árbol de Ascendencia: Caballero (Parte 2)"),
    8: ("Assassin_Tree_Part1.webp", "Assassin Ascendancy Tree — Part 1", "Árbol de Ascendencia: Asesino (Parte 1)"),
    9: ("Assassin_Tree_Part2.webp", "Assassin Ascendancy Tree — Part 2", "Árbol de Ascendencia: Asesino (Parte 2)"),
    11: ("Infiltrator_Part1.webp", "Infiltrator Ascendancy Tree — Part 1", "Árbol de Ascendencia: Infiltrador (Parte 1)"),
    12: ("Infiltrator_Part2.webp", "Infiltrator Ascendancy Tree — Part 2", "Árbol de Ascendencia: Infiltrador (Parte 2)"),
}

ASCENDANCY_TITLES = {
    "Ascendancy Changes", "Warbringer", "Smith of Kitava", "Titan", "Oracle",
    "Tactician", "Witch Hunter", "Gemling Legionnaire", "Deadeye", "Pathfinder",
    "Spirit Walker", "Ritualist", "Blood Mage", "Infernalist", "Lich",
    "Abyssal Lich", "Disciple of Varashta", "Acolyte of Chayula",
    "Martial Artist", "Invoker",
}

SKILL_SUB_TITLES = {
    "Skill Changes", "Bow Skill Changes", "Crossbow Skill Changes",
    "Elemental Skill Changes", "Mace Skill Changes", "Occult Skill Changes",
    "Primal Skill Changes", "Spear Skill Changes", "Quarterstaff Skill Changes",
    "Kalguuran Skill Changes", "Spirit Skill Changes", "Item Skill Changes",
}


def assign_chapter(title: str, in_updates: bool) -> str:
    if in_updates or title == "Updated Patch Notes:":
        return "updates"
    if title in ("Introduction", "The Complete Six-Act Campaign", "Conquerors of Wraeclast League", "New Platforms and Languages"):
        return "overview"
    if title in ("New Class: The Duelist", "New Class: The Shadow", "Other New Skills"):
        return "new-classes"
    if title == "Unique Items":
        return "uniques"
    if title == "Player Changes":
        return "player"
    if title in ASCENDANCY_TITLES:
        return "ascendancies"
    if title == "Passive Skill Tree Changes":
        return "passive-tree"
    if title in SKILL_SUB_TITLES:
        return "skills"
    if title == "Support Gem Changes":
        return "supports"
    if title == "Item Changes":
        return "items"
    if title in ("Endgame Changes", "League Changes"):
        return "endgame"
    if title in ("Monster Changes", "Quest Changes", "User Interface Changes", "Microtransaction Changes", "General Changes and Improvements"):
        return "world-ui"
    if title.startswith("Bug Fixes"):
        return "bugfixes"
    raise ValueError(f"Unmapped section title: {title!r}")


def join_lines(lines: list[str]) -> str:
    if not lines:
        return ""
    out = lines[0].strip()
    for nxt in lines[1:]:
        nxt_clean = nxt.strip()
        if not nxt_clean:
            continue
        if out.endswith(("-", "–", "—", "/")):
            out = out + nxt_clean
        else:
            out = out + " " + nxt_clean
    out = re.sub(r"\s{2,}", " ", out).strip()
    return out


def strip_leading_tag(lines: list[str], first_line_tag: str | None) -> tuple[str | None, str]:
    joined = join_lines(lines)
    if not first_line_tag:
        return None, joined
    tag_word = first_line_tag.capitalize()  # Buff, Nerf, Change
    if joined == tag_word:
        return first_line_tag, ""
    if joined.startswith(tag_word + " "):
        return first_line_tag, joined[len(tag_word) + 1:].lstrip()
    return first_line_tag, joined


def download_tree_images(doc: pymupdf.Document) -> dict[int, dict]:
    TREES_DIR.mkdir(parents=True, exist_ok=True)
    result = {}
    for pno_1, (fname, cap_en, cap_es) in TREE_IMAGE_SPECS.items():
        page = doc[pno_1 - 1]
        uris = [l["uri"] for l in page.get_links() if "uri" in l and fname in l["uri"]]
        if not uris:
            raise RuntimeError(f"Expected link containing {fname} on page {pno_1}")
        url = uris[0]
        dest = TREES_DIR / fname
        if not dest.exists() or dest.stat().st_size < 10_000:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = resp.read()
            dest.write_bytes(data)
        size = dest.stat().st_size
        if size < 10_000:
            raise RuntimeError(f"Downloaded image {dest} unexpectedly small ({size} bytes)")
        result[pno_1] = {
            "src": f"/images/trees/{fname}",
            "sourceUrl": url,
            "captionEn": cap_en,
            "captionEs": cap_es,
            "bytes": size,
        }
    return result


def master_at_arms_tree_images() -> list[dict]:
    # GGG published these five parts on 10 December, after the source PDF.
    images = []
    for part in range(1, 6):
        url = f"https://web.poecdn.com/public/news/2026-12-10/Master{part}.png"
        dest = TREES_DIR / f"Master_at_Arms_Part{part}.webp"
        if not dest.exists():
            request = urllib.request.Request(url, headers={"User-Agent": BROWSER_USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                png = BytesIO(response.read())
            with Image.open(png, formats=["PNG"]) as source, BytesIO() as webp:
                source.save(webp, format="WEBP", quality=90, method=6)
                data = webp.getvalue()
            if len(data) >= WEBP_SIZE_LIMIT:
                raise RuntimeError(f"{dest.name} exceeds the 1.5 MB size limit")
            dest.write_bytes(data)
        size = dest.stat().st_size
        if not 0 < size < WEBP_SIZE_LIMIT:
            raise RuntimeError(f"{dest.name} has an unexpected size ({size} bytes)")
        images.append({
            "src": f"/images/trees/{dest.name}",
            "sourceUrl": url,
            "captionEn": f"Master-at-Arms Ascendancy Tree — Part {part}",
            "captionEs": f"Árbol de Ascendencia: Maestro de Armas (Parte {part})",
            "bytes": size,
        })
    return images


def parse_pdf() -> dict:
    doc = pymupdf.open(PDF_PATH)
    tree_images = download_tree_images(doc)

    # Extract raw typed lines across all pages
    events = []
    for pno_0, page in enumerate(doc):
        pno = pno_0 + 1
        d = page.get_text("dict")
        for b in d["blocks"]:
            if b["type"] != 0:
                continue
            for l in b["lines"]:
                spans = l["spans"]
                txt = "".join(s["text"] for s in spans).strip()
                if not txt:
                    continue
                x0 = round(l["bbox"][0])
                fonts = [s["font"] for s in spans if s["text"].strip()]
                all_bold = bool(fonts) and all("Bold" in f for f in fonts)
                all_calibri = bool(fonts) and all("Calibri" in f for f in fonts)

                # Skip bare image caption lines on pages 4,5,8,9,11,12 (replaced by actual tree image nodes)
                if pno in TREE_IMAGE_SPECS and all_calibri and "Ascendancy tree" in txt:
                    continue

                if x0 <= 90 and all_bold:
                    events.append(("heading", pno, txt, None))
                elif x0 <= 90:
                    events.append(("para_line", pno, txt, None))
                elif x0 == 103 and txt == "•":
                    events.append(("bullet_marker", pno, txt, None))
                elif x0 == 121:
                    first_bold = spans[0]["font"] if spans else ""
                    first_txt = spans[0]["text"].strip() if spans else ""
                    tag = first_txt.lower() if ("Bold" in first_bold and first_txt in ("Buff", "Nerf", "Change")) else None
                    events.append(("bullet_line", pno, txt, tag))
                elif x0 == 139 and txt.startswith("o "):
                    # 'o ' marker at start of span
                    first_tag = None
                    for s in spans:
                        st = s["text"].strip()
                        if not st or st == "o":
                            continue
                        if "Bold" in s["font"] and st in ("Buff", "Nerf", "Change"):
                            first_tag = st.lower()
                        break
                    clean_txt = txt[2:].strip()
                    events.append(("subbullet_start", pno, clean_txt, first_tag))
                elif x0 == 139 and txt == "o":
                    events.append(("subbullet_start", pno, "", None))
                elif x0 == 157:
                    first_bold = spans[0]["font"] if spans else ""
                    first_txt = spans[0]["text"].strip() if spans else ""
                    tag = first_txt.lower() if ("Bold" in first_bold and first_txt in ("Buff", "Nerf", "Change")) else None
                    events.append(("subbullet_cont", pno, txt, tag))
                else:
                    raise RuntimeError(f"Unexpected line format p.{pno} x0={x0} fonts={fonts}: {txt!r}")

    # Build structured sections & blocks
    sections = []
    cur_sec = None
    in_updates = False

    def new_section(title: str, pno: int):
        nonlocal cur_sec, in_updates
        flush_block()
        if title == "Updated Patch Notes:":
            in_updates = True
        cid = assign_chapter(title, in_updates)
        ch_en, ch_es = CHAPTER_META[cid]
        sec_idx = len(sections) + 1
        cur_sec = {
            "id": f"s{sec_idx:02d}",
            "chapterId": cid,
            "chapterTitleEn": ch_en,
            "chapterTitleEs": ch_es,
            "titleEn": title,
            "pageStart": pno,
            "pageEnd": pno,
            "blocks": [],
            "_p_count": 0,
            "_b_count": 0,
        }
        sections.append(cur_sec)

    cur_kind = None  # "para" | "bullet" | "subbullet"
    cur_lines = []
    cur_tag = None
    cur_page = 1
    last_bullet = None

    def flush_block():
        nonlocal cur_kind, cur_lines, cur_tag, last_bullet
        if not cur_kind or not cur_sec:
            cur_kind = None
            cur_lines = []
            cur_tag = None
            return
        if cur_kind == "para":
            cur_sec["_p_count"] += 1
            text = join_lines(cur_lines)
            if text:
                cur_sec["blocks"].append({
                    "id": f"{cur_sec['id']}_p{cur_sec['_p_count']:02d}",
                    "kind": "paragraph",
                    "page": cur_page,
                    "textEn": text,
                })
        elif cur_kind == "bullet":
            cur_sec["_b_count"] += 1
            tag, text = strip_leading_tag(cur_lines, cur_tag)
            b = {
                "id": f"{cur_sec['id']}_b{cur_sec['_b_count']:03d}",
                "kind": "bullet",
                "page": cur_page,
                "tag": tag,
                "textEn": text,
                "children": [],
            }
            cur_sec["blocks"].append(b)
            last_bullet = b
        elif cur_kind == "subbullet":
            if last_bullet is None:
                # Defensive fallback if a subbullet ever appears without parent
                cur_sec["_b_count"] += 1
                tag, text = strip_leading_tag(cur_lines, cur_tag)
                b = {
                    "id": f"{cur_sec['id']}_b{cur_sec['_b_count']:03d}",
                    "kind": "bullet",
                    "page": cur_page,
                    "tag": tag,
                    "textEn": text,
                    "children": [],
                }
                cur_sec["blocks"].append(b)
                last_bullet = b
            else:
                c_idx = len(last_bullet["children"]) + 1
                tag, text = strip_leading_tag(cur_lines, cur_tag)
                last_bullet["children"].append({
                    "id": f"{last_bullet['id']}_c{c_idx:02d}",
                    "kind": "subbullet",
                    "page": cur_page,
                    "tag": tag,
                    "textEn": text,
                })
        cur_kind = None
        cur_lines = []
        cur_tag = None

    # Implicit Introduction section for p.1 opening paragraph
    new_section("Introduction", 1)

    expect_bullet_start = False
    for ev_type, pno, txt, tag in events:
        cur_sec["pageEnd"] = max(cur_sec["pageEnd"], pno)
        if ev_type == "heading":
            expect_bullet_start = False
            last_bullet = None
            new_section(txt, pno)
        elif ev_type == "para_line":
            expect_bullet_start = False
            if cur_kind != "para":
                flush_block()
                cur_kind = "para"
                cur_page = pno
            cur_lines.append(txt)
        elif ev_type == "bullet_marker":
            flush_block()
            expect_bullet_start = True
            cur_kind = "bullet"
            cur_page = pno
        elif ev_type == "bullet_line":
            if expect_bullet_start:
                expect_bullet_start = False
                cur_tag = tag
                cur_lines.append(txt)
            elif cur_kind == "bullet":
                cur_lines.append(txt)
            else:
                # Bullet continuation across page without marker
                flush_block()
                cur_kind = "bullet"
                cur_page = pno
                cur_tag = tag
                cur_lines.append(txt)
        elif ev_type == "subbullet_start":
            flush_block()
            expect_bullet_start = False
            cur_kind = "subbullet"
            cur_page = pno
            cur_tag = tag
            if txt:
                cur_lines.append(txt)
        elif ev_type == "subbullet_cont":
            if cur_kind != "subbullet":
                flush_block()
                cur_kind = "subbullet"
                cur_page = pno
                cur_tag = tag
            cur_lines.append(txt)

    flush_block()
    sections = [section for section in sections if section["blocks"]]

    # Attach the PDF trees and the later Master-at-Arms reveal to their bullets.
    attach_map = {
        "New Ascendancy: The Knight": [tree_images[4], tree_images[5]],
        "New Ascendancy: The Master at Arms": master_at_arms_tree_images(),
        "New Ascendancy: The Assassin": [tree_images[8], tree_images[9]],
        "New Ascendancy: The Infiltrator": [tree_images[11], tree_images[12]],
    }
    attached_count = 0
    for sec in sections:
        sec.pop("_p_count", None)
        sec.pop("_b_count", None)
        for blk in sec["blocks"]:
            if blk["kind"] == "bullet" and blk["textEn"] in attach_map:
                blk["images"] = attach_map[blk["textEn"]]
                attached_count += len(blk["images"])

    assert attached_count == 11, f"Expected 11 tree images attached, got {attached_count}"

    # Compute stats and assertions
    total_paras = 0
    total_bullets = 0
    total_subbullets = 0
    tag_counts = {"buff": 0, "nerf": 0, "change": 0}
    for sec in sections:
        for blk in sec["blocks"]:
            if blk["kind"] == "paragraph":
                total_paras += 1
            elif blk["kind"] == "bullet":
                total_bullets += 1
                if blk["tag"]:
                    tag_counts[blk["tag"]] += 1
                for ch in blk["children"]:
                    total_subbullets += 1
                    if ch["tag"]:
                        tag_counts[ch["tag"]] += 1

    payload = {
        "meta": {
            "sourcePdf": "source/poe2-1.0.pdf",
            "pages": len(doc),
            "sectionsCount": len(sections),
            "paragraphsCount": total_paras,
            "bulletsCount": total_bullets,
            "subbulletsCount": total_subbullets,
            "totalListItems": total_bullets + total_subbullets,
            "tagCounts": tag_counts,
            "treeImagesCount": attached_count,
            "chapters": [{"id": cid, "titleEn": en, "titleEs": es} for cid, en, es in CHAPTERS],
        },
        "sections": sections,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload["meta"]


if __name__ == "__main__":
    meta = parse_pdf()
    print(json.dumps(meta, indent=2, ensure_ascii=False))
    assert meta["pages"] == 132
    assert meta["sectionsCount"] == 70, f"sections={meta['sectionsCount']}"
    assert meta["totalListItems"] == 1738, f"items={meta['totalListItems']}"
    assert meta["tagCounts"] == {"buff": 523, "nerf": 307, "change": 400}, f"tags={meta['tagCounts']}"
    print("STEP 1 VERIFICATION PASSED!")
