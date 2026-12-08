import concurrent.futures
import hashlib
import html as html_mod
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

from tooltip_audit_fixes import fix_card_categories

ROOT = Path(__file__).resolve().parent.parent
RAW_PATH = ROOT / "data" / "raw" / "patch-notes-en.json"
CACHE_DIR = ROOT / "data" / "cache" / "poe2db"
PAGES_DIR = CACHE_DIR / "pages"
ENTITIES_CACHE = CACHE_DIR / "entities"
HOVER_CACHE = CACHE_DIR / "hovers"
PROC_DIR = ROOT / "data" / "processed"
CHUNKS_DIR = ROOT / "data" / "chunks"

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

# Categories in autocompletecb_us that should NEVER be auto-linked in patch prose
EXCLUDE_CATEGORIES = {
    "Achievements",
    "Stashtab",
    "Wiki",
    "Gem Tags",
    "Archnemesis",
    "UncutReservationGem_OLD",
}

# Words too generic as standalone English prose tokens unless explicitly a longer phrase
STOPWORD_LABELS = {
    "Act", "All", "Allies", "Attack", "Attacks", "Area", "Aura", "Banner", "Bear",
    "Belt", "Block", "Bow", "Buff", "Buffs", "Chance", "Channel", "Chaos", "Cold",
    "Command", "Confluence", "Cooldown", "Corrupted", "Critical", "Curse", "Curses",
    "Damage", "Darkness", "Defiance", "Diamond", "Dominion", "Duration", "Endurance",
    "Energy", "Exploit", "Fire", "Flare", "Flask", "Flasks", "Flow", "Flurry", "Forge",
    "Fortress", "Grenade", "Hallowed", "Hit", "Hunter", "Immolation", "Impact",
    "Inferno", "Item", "Items", "Level", "Life", "Lightning", "Magic", "Mana", "Map",
    "Maps", "Normal", "Opportunity", "Order", "Overgrown", "Passive", "Physical", "Pit",
    "Player", "Precision", "Punch", "Quality", "Quest", "Radius", "Range", "Rare",
    "Relentless", "Reservoir", "Ricochet", "Rip", "Shade", "Shattering", "Shockwaves",
    "Shrapnel", "Siphon", "Skill", "Skills", "Slash", "Sniper", "Speed", "Spell",
    "Spells", "Splinters", "Stealth", "Sundering", "Support", "Swarm", "Target", "Tear",
    "The Master", "Tier", "Unique", "Use", "Vengeance", "Void", "Volt", "Zealot",
}

# Explicit manual/1.0 fallbacks where autocompletecb_us/sp might not exist or needs remapping
MANUAL_ALIASES = {
    "The Knight": ("Knight", "El Caballero", "ascendancy"),
    "Knight": ("Knight", "Caballero", "ascendancy"),
    "The Master at Arms": ("Master_at_Arms", "El Maestro de Armas", "ascendancy"),
    "Master at Arms": ("Master_at_Arms", "Maestro de Armas", "ascendancy"),
    "The Assassin": ("Assassin", "El Asesino", "ascendancy"),
    "The Infiltrator": ("Infiltrator", "El Infiltrador", "ascendancy"),
    "Infiltrator": ("Infiltrator", "Infiltrador", "ascendancy"),
    "The Duelist": ("Duelist", "El Duelista", "character"),
    "The Shadow": ("Shadow", "La Sombra", "character"),
    "Decay": ("kw_Decay", "Decaimiento", "keyword"),
    "Pledge of Absolution": ("Pledge_of_Absolution", "Promesa de absolución", "unique"),
}

CUSTOM_FALLBACK_CARDS = {
    "Knight": {
        "slug": "Knight",
        "nameEn": "The Knight",
        "nameEs": "El Caballero",
        "typeLineEs": "Clase de Ascendencia (Duelista)",
        "category": "ascendancy",
        "categoryLabelEs": "Ascendencia",
        "rarity": "ascendancy",
        "iconUrl": None,
        "bgUrl": None,
        "properties": ["Personaje: {{kw:kw_Duelist|Duelista}}"],
        "requirements": [],
        "grantsSkill": None,
        "implicits": [],
        "explicits": ["Nueva clase de Ascendencia del Duelista añadida en Path of Exile 2 (1.0)."],
        "description": "Consulta los dos árboles de Ascendencia adjuntos en la sección del Duelista para ver todas sus pasivas notables.",
        "flavourEs": None,
        "poe2dbUrl": "https://poe2db.tw/sp/Knight",
        "isEnglishOnly": False,
        "isPreview10": True,
    },
    "Master_at_Arms": {
        "slug": "Master_at_Arms",
        "nameEn": "The Master at Arms",
        "nameEs": "El Maestro de Armas",
        "typeLineEs": "Clase de Ascendencia (Duelista)",
        "category": "ascendancy",
        "categoryLabelEs": "Ascendencia",
        "rarity": "ascendancy",
        "iconUrl": "https://cdn.poe2db.tw/image/1.0.0/Master-at-Arms.webp",
        "bgUrl": None,
        "properties": ["Personaje: {{kw:kw_Duelist|Duelista}}"],
        "requirements": [],
        "grantsSkill": None,
        "implicits": [],
        "explicits": ["Nueva clase de Ascendencia del Duelista añadida en Path of Exile 2 (1.0)."],
        "description": None,
        "flavourEs": None,
        "poe2dbUrl": "https://poe2db.tw/sp/Master_at_Arms",
        "isEnglishOnly": False,
        "isPreview10": True,
    },
    "Infiltrator": {
        "slug": "Infiltrator",
        "nameEn": "The Infiltrator",
        "nameEs": "El Infiltrador",
        "typeLineEs": "Clase de Ascendencia (Sombra)",
        "category": "ascendancy",
        "categoryLabelEs": "Ascendencia",
        "rarity": "ascendancy",
        "iconUrl": None,
        "bgUrl": None,
        "properties": ["Personaje: {{kw:kw_Shadow|Sombra}}"],
        "requirements": [],
        "grantsSkill": None,
        "implicits": [],
        "explicits": ["Nueva clase de Ascendencia de la Sombra añadida en Path of Exile 2 (1.0)."],
        "description": "Consulta los dos árboles de Ascendencia adjuntos en la sección de la Sombra para ver todas sus pasivas notables.",
        "flavourEs": None,
        "poe2dbUrl": "https://poe2db.tw/sp/Infiltrator",
        "isEnglishOnly": False,
        "isPreview10": True,
    },
}


def fetch_url(url: str, timeout: int = 20) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", errors="replace")


def normalize_category(desc: str) -> tuple[str, str]:
    d = desc.strip()
    if d == "Unique":
        return "unique", "Objeto único"
    if d in ("Skill Gems", "Meta Skill Gem"):
        return "skill", "Gema de habilidad"
    if d == "Support Gems":
        return "support", "Gema de asistencia"
    if d == "Conquerors of Wraeclast":
        return "preview10", "Novedad 1.0"
    if d == "Ascendancy":
        return "ascendancy", "Ascendencia"
    if d == "Character":
        return "character", "Clase"
    if d == "Passive":
        return "passive", "Habilidad pasiva"
    if d in ("Augment", "Stackable Currency", "Omen"):
        labels = {"Augment": "Mejora / Runa", "Stackable Currency": "Objeto monetario", "Omen": "Augurio"}
        return "currency", labels[d]
    if d == "Keywords":
        return "keyword", "Palabra clave"
    if d in ("Monster",):
        return "monster", "Jefe / Monstruo"
    if d in ("Quest", "Quest Items"):
        return "quest", "Misión"
    if d == "WorldAreas":
        return "area", "Zona"
    return "base", d or "Objeto base"


def map_popup_category(popup_classes: str, fallback_cat: str, fallback_label: str) -> tuple[str, str, str]:
    c = popup_classes.lower()
    if "uniquepopup" in c:
        return "unique", "Objeto único", "unique"
    if "gempopup" in c:
        if fallback_cat == "support":
            return "support", "Gema de asistencia", "gem"
        return "skill", "Gema de habilidad", "gem"
    if "currencypopup" in c:
        return "currency", "Objeto monetario", "currency"
    if "notablepopup" in c or "keystonepopup" in c or "ascendancypassivepopup" in c:
        return "passive", "Habilidad pasiva", "passive"
    if "keywordpopups" in c:
        return "keyword", "Palabra clave", "keyword"
    return fallback_cat, fallback_label, fallback_cat


def slugify_name(name: str) -> str:
    s = name.strip().replace("’", "'")
    s = s.replace("'", "")
    s = re.sub(r"\s+", "_", s)
    return s


def parse_keywords_page() -> dict[str, dict]:
    kw_html = (PAGES_DIR / "Keywords.html").read_text(encoding="utf-8")
    kw_entries = re.findall(
        r'<div class="col"><div class="d-flex border-top rounded"><div class="flex-shrink-0"></div><div class="flex-grow-1 ms-2"><a href="([^"]+)" class="strong fontinSmallCaps">(.*?)</a><div class="fontinRegular">([\s\S]*?)</div></div></div>',
        kw_html,
    )
    keywords = {}
    for slug_raw, name_raw, body_html in kw_entries:
        slug = urllib.parse.unquote(slug_raw).strip()
        name_es = html_mod.unescape(re.sub(r"<[^>]+>", "", name_raw)).strip()
        body_clean = clean_inline_html(body_html, kw_collector={})
        body_clean = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", body_clean).strip()
        kw_id = f"kw_{slug}"
        keywords[kw_id] = {
            "id": kw_id,
            "slug": slug,
            "nameEs": name_es,
            "nameEn": slug.replace("_", " "),
            "bodyEs": body_clean,
            "poe2dbUrl": f"https://poe2db.tw/sp/{urllib.parse.quote(slug)}",
        }
    return keywords


class PopupSnippetParser(HTMLParser):
    """Extracts structured text with {{v|...}} and {{kw:id|...}} markers from a PoE2DB popup HTML fragment."""

    def __init__(self, kw_url_map: dict[str, str]):
        super().__init__(convert_charrefs=True)
        self.kw_url_map = kw_url_map
        self.tokens: list[str] = []
        self.stack: list[str] = []
        self.in_kw = False
        self.kw_id = ""
        self.kw_buf: list[str] = []
        self.in_val = False
        self.val_depth = 0
        self.val_buf: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        attr_dict = dict(attrs)
        cls = (attr_dict.get("class") or "").split()
        if tag == "br":
            self.tokens.append("\n")
            return
        self.stack.append(tag)
        if "KeywordPopups" in cls and not self.in_kw:
            dh = attr_dict.get("data-hover") or ""
            href = attr_dict.get("href") or ""
            kw_key = ""
            if href and not href.startswith("http"):
                kw_key = "kw_" + urllib.parse.unquote(href.split("/")[-1])
            elif dh:
                kw_key = self.kw_url_map.get(dh) or ("hover:" + dh)
            if kw_key:
                self.in_kw = True
                self.kw_id = kw_key
                self.kw_buf = []
                return
        if self.in_val and tag == "span":
            self.val_depth += 1
        elif any(c in cls for c in ("mod-value", "colourAugmented", "colourDefault")) and not self.in_kw and not self.in_val:
            self.in_val = True
            self.val_depth = 1
            self.val_buf = []

    def handle_endtag(self, tag: str):
        if self.stack:
            self.stack.pop()
        if self.in_kw and tag in ("span", "a"):
            txt = "".join(self.kw_buf).strip()
            if txt:
                self.tokens.append(f"{{{{kw:{self.kw_id}|{txt}}}}}")
            self.in_kw = False
            self.kw_id = ""
            self.kw_buf = []
        elif self.in_val and tag == "span":
            self.val_depth -= 1
            if self.val_depth <= 0:
                txt = "".join(self.val_buf).strip()
                if txt:
                    self.tokens.append(f"{{{{v|{txt}}}}}")
                self.in_val = False
                self.val_depth = 0
                self.val_buf = []

    def handle_data(self, data: str):
        if self.in_kw:
            self.kw_buf.append(data)
        elif self.in_val:
            self.val_buf.append(data)
        else:
            self.tokens.append(data)

    def get_text(self) -> str:
        raw = "".join(self.tokens)
        raw = re.sub(r"[ \t]+", " ", raw)
        raw = re.sub(r"\n\s+", "\n", raw)
        return raw.strip()


def clean_inline_html(fragment: str, kw_collector: dict[str, str], kw_url_map: dict[str, str] | None = None) -> str:
    if kw_url_map is None:
        kw_url_map = {}
    # Record any data-hover KeywordPopups URLs we encounter
    for m in re.finditer(r'class=["\'][^"\']*KeywordPopups[^"\']*["\'][^>]*data-hover=["\']([^"\']+)["\']|data-hover=["\']([^"\']+)["\'][^>]*class=["\'][^"\']*KeywordPopups', fragment):
        dh = m.group(1) or m.group(2)
        if dh:
            kw_collector[dh] = dh
    p = PopupSnippetParser(kw_url_map)
    p.feed(fragment)
    p.close()
    return p.get_text()


def extract_balanced_div(html_str: str, start_idx: int) -> str:
    """Extract a <div ...>...</div> block starting at start_idx."""
    pos = start_idx
    depth = 0
    tag_re = re.compile(r"<(/?)div\b[^>]*>", re.I)
    for m in tag_re.finditer(html_str, start_idx):
        if m.group(1) == "/":
            depth -= 1
            if depth == 0:
                return html_str[start_idx : m.end()]
        else:
            depth += 1
    return html_str[start_idx : start_idx + 6000]


def is_text_english(lines: list[str]) -> bool:
    joined = " ".join(lines)
    if not joined.strip():
        return False
    plain = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", joined)
    plain = re.sub(r"\bRequiere:\s*", "", plain)
    es_hits = len(re.findall(r"\b(?:Nivel|Daño|aumentado|aumentada|reducido|reducida|maná|Espíritu|Otorga|habilidad|Mientras|activas?|enemigos|objetivo|segundos|Asistencia|Categoría|Grado|Costo|Probabilidad|Resistencia|Armadura|Evasión|Escudo)\b", plain, re.I))
    en_hits = len(re.findall(r"\b(?:Level|Cost|Mana|Spirit|Deals|While|active|enemies|target|seconds|Attack|Spell|Support|Grants|Requires|increased|more|Cooldown|Reservation|Duration|AoE|Projectile|Melee|Trigger|Physical|Buff|Critical|Chance|Damage|with|your)\b", plain))
    return en_hits >= 2 and en_hits > es_hits * 2


def parse_popup_card(
    html_str: str,
    slug: str,
    name_en: str,
    name_es_fallback: str,
    cat_key: str,
    cat_label_es: str,
    icon_url: str | None,
    kw_collector: dict[str, str],
    kw_url_map: dict[str, str],
) -> dict | None:
    idx = html_str.find('<div class="newItemPopup')
    if idx == -1:
        return None
    card_html = extract_balanced_div(html_str, idx)
    class_m = re.match(r'<div class="([^"]+)"([^>]*)>', card_html, re.S)
    popup_classes = class_m.group(1) if class_m else ""
    open_attrs = class_m.group(2) if class_m else ""

    bg_m = re.search(r"background-image:\s*url\(([^)]+)\)", open_attrs)
    bg_url = bg_m.group(1).strip("'\"") if bg_m else None

    # Icon from .itemboximage on full entity page (overrides catalog icon if SkillGem art exists!)
    ib_idx = html_str.find('<div class="itemboximage">')
    if ib_idx != -1:
        ib_html = extract_balanced_div(html_str, ib_idx)
        imgs = re.findall(r'<img[^>]+src=["\']([^"\']+)["\']', ib_html)
        valid_imgs = [u for u in imgs if not any(x in u.lower() for x in ("minimap", "atlasscreen", "maplegend", "endgamemap", "patreon"))]
        if valid_imgs:
            # Prefer 2DItems art over UIImages Common icon if multiple
            art_2d = [u for u in valid_imgs if "2ditems" in u.lower() or "baseclassillustrations" in u.lower() or "/1.0.0/" in u.lower()]
            icon_url = art_2d[0] if art_2d else valid_imgs[0]

    # Ascendancy illustration fallback on full entity page
    if not icon_url:
        bci = re.search(r'https://cdn\.poe2db\.tw/image/(?:Art/2DArt/BaseClassIllustrations|1\.0\.0)/[^"\'\s<>]+', html_str)
        if bci:
            icon_url = bci.group(0)

    # Title & typeLine
    name_es = name_es_fallback
    type_line_es = None
    header_idx = card_html.find('<div class="itemHeader')
    if header_idx != -1:
        header_html = extract_balanced_div(card_html, header_idx)
        names = re.findall(r'<div class="itemName([^"]*)">\s*<span class="lc">([\s\S]*?)</span>\s*</div>', header_html)
        if len(names) >= 2:
            name_es = clean_inline_html(names[0][1], kw_collector, kw_url_map)
            name_es = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", name_es).strip()
            type_line_es = clean_inline_html(names[1][1], kw_collector, kw_url_map)
            type_line_es = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", type_line_es).strip()
        elif len(names) == 1:
            txt = clean_inline_html(names[0][1], kw_collector, kw_url_map)
            txt = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", txt).strip()
            name_es = txt or name_es_fallback

    # Extract Stats lines inside .Stats
    properties = []
    requirements = []
    grants_skill = None
    implicits = []
    explicits = []
    description = None
    flavour_es = None

    # Find each typed div inside .content
    content_idx = card_html.find('<div class="content">')
    content_html = extract_balanced_div(card_html, content_idx) if content_idx != -1 else card_html

    div_re = re.compile(r'<div class="([^"]+)">', re.I)
    pos = 0
    while True:
        m = div_re.search(content_html, pos)
        if not m:
            break
        cls_raw = m.group(1).strip()
        cls_set = set(cls_raw.split())
        if cls_set & {"content", "Stats", "separator", "itemHeader"}:
            pos = m.end()
            continue
        block = extract_balanced_div(content_html, m.start())
        inner = block[len(m.group(0)) : -6]  # strip outer <div ...>...</div>
        pos = m.start() + len(block)

        if "property" in cls_set:
            t = clean_inline_html(inner, kw_collector, kw_url_map)
            if t:
                properties.append(t)
        elif "requirements" in cls_set:
            t = clean_inline_html(inner, kw_collector, kw_url_map)
            if t:
                requirements.append(t)
        elif "secDescrText" in cls_set:
            t = clean_inline_html(inner, kw_collector, kw_url_map)
            if t:
                description = t
        elif "FlavourText" in cls_set:
            t = clean_inline_html(inner, kw_collector, kw_url_map)
            t = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", t).strip()
            if t:
                flavour_es = t
        elif "implicitMod" in cls_set and "grantsSkill" in inner:
            g_img = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', inner)
            g_a = re.search(r'<a[^>]+href=["\'](?:/sp/)?([^"\']+)["\'][^>]*>([\s\S]*?)</a>', inner)
            g_name = clean_inline_html(g_a.group(2), kw_collector, kw_url_map) if g_a else clean_inline_html(inner, kw_collector, kw_url_map)
            g_name = re.sub(r"\{\{[^|]+\|([^}]+)\}\}", r"\1", g_name).strip()
            grants_skill = {
                "nameEs": g_name,
                "slug": urllib.parse.unquote(g_a.group(1)).strip() if g_a else None,
                "iconUrl": g_img.group(1) if g_img else None,
                "rawText": clean_inline_html(inner, kw_collector, kw_url_map),
            }
        elif cls_set & {"implicitMod", "enchantMod"}:
            t = clean_inline_html(inner, kw_collector, kw_url_map)
            if t:
                implicits.append(t)
        elif cls_set & {"explicitMod", "desecratedMod", "fracturedMod", "craftedMod"}:
            t = clean_inline_html(inner, kw_collector, kw_url_map)
            if t:
                explicits.append(t)

    final_cat, final_label, rarity = map_popup_category(popup_classes, cat_key, cat_label_es)
    all_lines = properties + requirements + implicits + explicits + ([description] if description else [])
    english_only = is_text_english(all_lines)

    return {
        "slug": slug,
        "nameEn": name_en,
        "nameEs": name_es,
        "typeLineEs": type_line_es,
        "category": final_cat,
        "categoryLabelEs": final_label,
        "rarity": rarity,
        "iconUrl": icon_url,
        "bgUrl": bg_url,
        "properties": properties,
        "requirements": requirements,
        "grantsSkill": grants_skill,
        "implicits": implicits,
        "explicits": explicits,
        "description": description,
        "flavourEs": flavour_es,
        "poe2dbUrl": f"https://poe2db.tw/sp/{urllib.parse.quote(slug)}",
        "isEnglishOnly": english_only,
        "isPreview10": cat_key == "preview10" or english_only,
    }


def extract_catalog_maps() -> tuple[dict[str, str], dict[str, str]]:
    slug_hover: dict[str, str] = {}
    slug_icon: dict[str, str] = {}
    for p in sorted(PAGES_DIR.glob("*.html")):
        if p.name in ("Keywords.html", "Items.html"):
            continue
        txt = p.read_text(encoding="utf-8")
        for m in re.finditer(r"<a\s+([^>]+)>([\s\S]*?)</a>", txt):
            attrs, inner = m.group(1), m.group(2)
            hm = re.search(r'href=["\'](?:/sp/)?([^"\'#?]+)["\']', attrs)
            if not hm:
                continue
            slug = urllib.parse.unquote(hm.group(1)).strip()
            dh = re.search(r'data-hover=["\']([^"\']+)["\']', attrs)
            if dh and slug not in slug_hover:
                slug_hover[slug] = dh.group(1)
            im = re.search(r'<img[^>]+src=["\'](https://cdn\.poe2db\.tw/image/[^"\']+)["\']', inner)
            if im:
                src = im.group(1)
                if not any(x in src.lower() for x in ("minimap", "uiimages", "atlasscreen", "maplegend", "endgamemap", "patreon")):
                    if slug not in slug_icon:
                        slug_icon[slug] = src
    return slug_hover, slug_icon


ORIGIN_SEM = threading.Semaphore(4)


def fetch_cached(url: str, cache_path: Path) -> str | None:
    if cache_path.exists():
        return cache_path.read_text(encoding="utf-8", errors="replace")
    marker_404 = cache_path.with_suffix(cache_path.suffix + ".404")
    if marker_404.exists():
        return None
    is_origin = "://poe2db.tw/" in url
    for attempt, delay in enumerate((1.0, 2.5, 5.0)):
        try:
            if is_origin:
                with ORIGIN_SEM:
                    data = fetch_url(url, timeout=18)
            else:
                data = fetch_url(url, timeout=18)
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(data, encoding="utf-8")
            return data
        except urllib.error.HTTPError as e:
            if e.code == 404:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                marker_404.write_text("404", encoding="utf-8")
                return None
            if attempt < 2:
                time.sleep(delay)
        except Exception:
            if attempt < 2:
                time.sleep(delay)
    return None


def main():
    PROC_DIR.mkdir(parents=True, exist_ok=True)
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)
    ENTITIES_CACHE.mkdir(parents=True, exist_ok=True)
    HOVER_CACHE.mkdir(parents=True, exist_ok=True)

    raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    cb_us = json.loads((CACHE_DIR / "autocompletecb_us.json").read_text(encoding="utf-8"))
    cb_sp = json.loads((CACHE_DIR / "autocompletecb_sp.json").read_text(encoding="utf-8"))
    sp_by_slug = {x["value"]: x for x in cb_sp}

    print("1. Parsing Keywords.html and cached catalog pages...")
    keywords = parse_keywords_page()
    slug_hover, slug_icon = extract_catalog_maps()
    print(f"   Keywords={len(keywords)}, cached hover_urls={len(slug_hover)}, cached icons={len(slug_icon)}")

    # Build lookup of matchable English labels -> entity info
    match_map: dict[str, dict] = {}
    for x in cb_us:
        lbl = x["label"].strip()
        desc = x["desc"]
        slug = x["value"]
        if len(lbl) < 3 or desc in EXCLUDE_CATEGORIES or lbl in STOPWORD_LABELS:
            continue
        cat_key, cat_label_es = normalize_category(desc)
        sp_entry = sp_by_slug.get(slug)
        name_es = sp_entry["label"].strip() if sp_entry else lbl
        match_map[lbl] = {
            "en": lbl,
            "es": name_es,
            "slug": slug,
            "category": cat_key,
            "categoryLabelEs": cat_label_es,
            "desc": desc,
        }

    # Add manual aliases (like The Knight, The Master at Arms, The Assassin, The Infiltrator, Decay, etc.)
    for alias, (slug, es_name, cat_key) in MANUAL_ALIASES.items():
        if alias not in match_map:
            match_map[alias] = {
                "en": alias,
                "es": es_name,
                "slug": slug,
                "category": cat_key,
                "categoryLabelEs": cat_key.capitalize(),
                "desc": "Manual",
            }

    # Build compiled regex sorted longest-first for greedy non-overlapping scanning
    sorted_labels = sorted(match_map.keys(), key=lambda s: (-len(s), s))
    # Split into batches if huge, or compile single regex (~6500 terms is fine in Python re? Wait: let's test or use trie/aho/char index!)
    by_first = {}
    for lbl in sorted_labels:
        by_first.setdefault(lbl[0], []).append(lbl)
    # Also scan explicit 1.0 item announcements not yet in match_map
    explicit_new_slugs: dict[str, dict] = {}
    for sec in raw["sections"]:
        for blk in sec["blocks"]:
            texts = [blk["textEn"]] + [c["textEn"] for c in blk.get("children", [])]
            for t in texts:
                m = re.match(r"^(?:New Unique item|Reworked Unique item|New Skill|New Support|Added new Socketable):\s*([^\.(,]+)", t)
                if m:
                    nm = m.group(1).strip().rstrip(".")
                    if nm not in match_map and 3 <= len(nm) <= 50:
                        cat_k = "unique" if "Unique" in t[:25] else ("support" if "Support" in t[:20] else ("skill" if "Skill" in t[:20] else "currency"))
                        sl = slugify_name(nm)
                        explicit_new_slugs[nm] = {
                            "en": nm,
                            "es": nm,
                            "slug": sl,
                            "category": cat_k,
                            "categoryLabelEs": {"unique": "Objeto único", "support": "Gema de asistencia", "skill": "Gema de habilidad", "currency": "Mejora"}[cat_k],
                            "desc": "New1.0",
                        }
    for nm, info in explicit_new_slugs.items():
        match_map[nm] = info
        by_first.setdefault(nm[0], []).append(nm)
    for k in by_first:
        by_first[k].sort(key=lambda s: (-len(s), s))

    def detect_entities(text: str, sec_id: str) -> list[dict]:
        found = {}
        i = 0
        n = len(text)
        while i < n:
            ch = text[i]
            # Check word boundary before i
            if i > 0 and (text[i - 1].isalnum() or text[i - 1] == "'"):
                i += 1
                continue
            cands = by_first.get(ch)
            matched_lbl = None
            if cands:
                for lbl in cands:
                    L = len(lbl)
                    if i + L <= n and text[i : i + L] == lbl:
                        # Check trailing word boundary
                        if i + L == n or not (text[i + L].isalnum() or text[i + L] == "'"):
                            matched_lbl = lbl
                            break
            if matched_lbl:
                ent = dict(match_map[matched_lbl])
                # Section-context override for Requiem (unique in s08 vs skill elsewhere)
                if sec_id == "s08" and matched_lbl == "Requiem":
                    ent["category"] = "unique"
                found[ent["slug"]] = ent
                i += len(matched_lbl)
            else:
                i += 1
        return list(found.values())

    print("2. Scanning all 71 sections for PoE2DB entities...")
    section_entities: dict[str, dict[str, dict]] = {}
    all_detected: dict[str, dict] = {}
    for sec in raw["sections"]:
        sec_ents = {}
        for ent in detect_entities(sec["titleEn"], sec["id"]):
            sec_ents[ent["slug"]] = ent
            all_detected[ent["slug"]] = ent
        for blk in sec["blocks"]:
            for t in [blk["textEn"]] + [c["textEn"] for c in blk.get("children", [])]:
                for ent in detect_entities(t, sec["id"]):
                    sec_ents[ent["slug"]] = ent
                    all_detected[ent["slug"]] = ent
        section_entities[sec["id"]] = sec_ents

    print(f"   Detected {len(all_detected)} unique entities across patch notes!")

    # Separate keywords vs card entities
    card_entities = {s: e for s, e in all_detected.items() if not s.startswith("kw_") and e["category"] != "keyword"}
    kw_entities = {s: e for s, e in all_detected.items() if s.startswith("kw_") or e["category"] == "keyword"}

    # Ensure every detected keyword is in keywords.json
    kw_collector: dict[str, str] = {}
    kw_url_map: dict[str, str] = {}
    for kw_id, kw in keywords.items():
        kw_url_map[kw["slug"]] = kw_id

    # Fetch missing keyword pages/hovers if any detected keyword isn't in Keywords.html
    missing_kws = []
    for slug, ent in kw_entities.items():
        if slug == "kw_Decay":
            keywords["kw_Decay"] = {
                "id": "kw_Decay",
                "slug": "Decay",
                "nameEs": "Decaimiento",
                "nameEn": "Decay",
                "bodyEs": "Nueva mecánica de daño en el tiempo de caos introducida en Path of Exile 2 (1.0). Es una desventaja aplicada por ciertas habilidades de caos que inflige daño de caos por segundo hasta que expira o es consumida.",
                "poe2dbUrl": "https://poe2db.tw/sp/Decay",
            }
            continue
        kw_id = f"kw_{slug}"
        if kw_id not in keywords:
            missing_kws.append((slug, ent))

    print(f"   Card entities={len(card_entities)}, Keyword entities={len(kw_entities)} (missing from Keywords.html: {len(missing_kws)})")

    # Fetch card entities concurrently (prefer full /sp/{slug} ONLY if hover_url missing OR missing iconUrl OR unique/skill/support needing full art; actually cache2/sp hover URLs are ultra fast!)
    # Wait: let's check how fast fetching /sp/{slug} vs hover_url is:
    # For entities with hover_url AND iconUrl already from catalog pages (~800+), fetching hover_url from cdn.poe2db.tw is tiny (~2KB) & instant!
    # For entities missing hover_url OR missing iconUrl (base items, ascendancy, new 1.0), fetch https://poe2db.tw/sp/{slug}.
    def load_entity(item):
        slug, ent = item
        if slug in CUSTOM_FALLBACK_CARDS:
            return slug, CUSTOM_FALLBACK_CARDS[slug]
        hurl = slug_hover.get(slug)
        iurl = slug_icon.get(slug)
        ent_cache_file = ENTITIES_CACHE / f"{slug}.html"

        # 1. Use already cached full entity page if available on disk
        if ent_cache_file.exists():
            html_str = ent_cache_file.read_text(encoding="utf-8", errors="replace")
            card = parse_popup_card(
                html_str, slug, ent["en"], ent["es"], ent["category"], ent["categoryLabelEs"], iurl, kw_collector, kw_url_map
            )
            if card:
                return slug, card

        # 2. Prioritize static CDN hover payload when available + icon from catalog
        is_cdn_hover = bool(hurl and ("cdn.poe2db.tw/cache" in hurl or hurl.startswith("/cache")))
        need_art_page = (not iurl) and ent["category"] in ("unique", "ascendancy", "base", "currency", "preview10")
        if is_cdn_hover and not need_art_page:
            full_h = ("https://cdn.poe2db.tw" + hurl) if hurl.startswith("/") else hurl
            h_hash = hashlib.md5(full_h.encode("utf-8")).hexdigest()
            html_str = fetch_cached(full_h, HOVER_CACHE / f"{h_hash}.html")
            if html_str:
                card = parse_popup_card(
                    html_str, slug, ent["en"], ent["es"], ent["category"], ent["categoryLabelEs"], iurl, kw_collector, kw_url_map
                )
                if card:
                    return slug, card

        # 3. Fetch full /sp/{slug} page (with origin semaphore + retries)
        url = f"https://poe2db.tw/sp/{urllib.parse.quote(slug)}"
        html_str = fetch_cached(url, ent_cache_file)
        if html_str:
            card = parse_popup_card(
                html_str, slug, ent["en"], ent["es"], ent["category"], ent["categoryLabelEs"], iurl, kw_collector, kw_url_map
            )
            if card:
                return slug, card

        # 4. Fallback to dynamic ?s= or CDN hover URL if full page lacked popup
        if hurl:
            if hurl.startswith("?"):
                full_h = "https://poe2db.tw/sp/hover" + hurl
            elif hurl.startswith("/"):
                full_h = "https://cdn.poe2db.tw" + hurl
            else:
                full_h = hurl
            h_hash = hashlib.md5(full_h.encode("utf-8")).hexdigest()
            html_str = fetch_cached(full_h, HOVER_CACHE / f"{h_hash}.html")
            if html_str:
                card = parse_popup_card(
                    html_str, slug, ent["en"], ent["es"], ent["category"], ent["categoryLabelEs"], iurl, kw_collector, kw_url_map
                )
                if card:
                    return slug, card
        return slug, None

    print("3. Fetching and parsing PoE2DB tooltips (10 workers, origin max 4)...")
    tooltips: dict[str, dict] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for idx, (slug, card) in enumerate(ex.map(load_entity, list(card_entities.items())), 1):
            if card:
                tooltips[slug] = card
            if idx % 300 == 0:
                print(f"   ...processed {idx}/{len(card_entities)} cards ({len(tooltips)} parsed)")

    # Also resolve missing keywords from /sp/{slug}
    for slug, ent in missing_kws:
        html_str = fetch_cached(f"https://poe2db.tw/sp/{urllib.parse.quote(slug)}", ENTITIES_CACHE / f"kw_{slug}.html")
        body_es = ""
        if html_str:
            m = re.search(r'<div class="keyword-body">([\s\S]*?)</div>', html_str)
            if m:
                body_es = clean_inline_html(m.group(1), kw_collector, kw_url_map)
        kw_id = f"kw_{slug}"
        keywords[kw_id] = {
            "id": kw_id,
            "slug": slug,
            "nameEs": ent["es"],
            "nameEn": ent["en"],
            "bodyEs": body_es or f"Mecánica oficial de Path of Exile 2 ({ent['es']}).",
            "poe2dbUrl": f"https://poe2db.tw/sp/{urllib.parse.quote(slug)}",
        }

    # Resolve ?s=... and cache2/sp/Poe_Data_KeywordPopups_hover/... collected inside cards!
    print(f"4. Resolving {len(kw_collector)} embedded keyword hover references...")
    def resolve_kw_hover(dh: str):
        if dh.startswith("?"):
            url = "https://poe2db.tw/sp/hover" + dh
        elif dh.startswith("/"):
            url = "https://cdn.poe2db.tw" + dh
        else:
            url = dh
        h_hash = hashlib.md5(url.encode("utf-8")).hexdigest()
        html_str = fetch_cached(url, HOVER_CACHE / f"kw_{h_hash}.html")
        if not html_str:
            return dh, None
        hdr = re.search(r'<h5 class="card-header"><a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', html_str, re.S)
        if not hdr:
            hdr = re.search(r'<h5 class="card-header">(.*?)</h5>', html_str, re.S)
            if not hdr:
                return dh, None
            slug = "h_" + h_hash[:10]
            name_es = html_mod.unescape(re.sub(r"<[^>]+>", "", hdr.group(1))).strip()
        else:
            slug = urllib.parse.unquote(hdr.group(1).split("/")[-1]).strip()
            name_es = html_mod.unescape(re.sub(r"<[^>]+>", "", hdr.group(2))).strip()
        body_m = re.search(r'<div class="keyword-body">([\s\S]*?)</div>', html_str)
        body_es = ""
        if body_m:
            # Strip nested KeywordPopups tags cleanly to plain text inside nested keyword explanations
            raw_b = re.sub(r"<div class=\"ItemRareSeparator\"></div>", "", body_m.group(1))
            raw_b = raw_b.replace("<br />", "\n").replace("<br>", "\n")
            body_es = html_mod.unescape(re.sub(r"<[^>]+>", "", raw_b))
            body_es = re.sub(r"[ \t]+", " ", body_es).strip()
        kw_id = f"kw_{slug}"
        return dh, {
            "id": kw_id,
            "slug": slug,
            "nameEs": name_es,
            "nameEn": slug.replace("_", " "),
            "bodyEs": body_es,
            "poe2dbUrl": f"https://poe2db.tw/sp/{urllib.parse.quote(slug)}",
        }

    dh_to_kwid = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for dh, kw_obj in ex.map(resolve_kw_hover, list(kw_collector.keys())):
            if kw_obj:
                dh_to_kwid[dh] = kw_obj["id"]
                if kw_obj["id"] not in keywords or not keywords[kw_obj["id"]].get("bodyEs"):
                    keywords[kw_obj["id"]] = kw_obj

    # Rewrite {{kw:hover:<dh>|text}} placeholders inside tooltips to real kw_id!
    def rewrite_kw_refs(s: str | None) -> str | None:
        if not s:
            return s
        def repl(m):
            ref, label = m.group(1), m.group(2)
            if ref.startswith("hover:"):
                real_id = dh_to_kwid.get(ref[6:])
                if real_id:
                    return f"{{{{kw:{real_id}|{label}}}}}"
                return label
            return m.group(0)
        return re.sub(r"\{\{kw:([^|]+)\|([^}]+)\}\}", repl, s)

    for card in tooltips.values():
        card["properties"] = [rewrite_kw_refs(x) for x in card["properties"]]
        card["requirements"] = [rewrite_kw_refs(x) for x in card["requirements"]]
        card["implicits"] = [rewrite_kw_refs(x) for x in card["implicits"]]
        card["explicits"] = [rewrite_kw_refs(x) for x in card["explicits"]]
        card["description"] = rewrite_kw_refs(card["description"])
        if card.get("grantsSkill") and card["grantsSkill"].get("rawText"):
            card["grantsSkill"]["rawText"] = rewrite_kw_refs(card["grantsSkill"]["rawText"])

    # Also add every matched keyword from patch notes into tooltips lookup (with category='keyword') OR keep keywords.json + let frontend resolve kw_ prefixes cleanly.
    # Let's store keywords cleanly in keywords.json AND expose keyword entries in tooltips only for non-keyword entities, OR normalize both!
    # Keeping tooltips.json for items/gems/passives/ascendancy/currency AND keywords.json for kw_* makes both clean; let's also add top-level matched keywords from patch notes into tooltips.json under slug=kw_<slug> so {{kw_Armour|Armadura}} works identically!
    for slug, ent in kw_entities.items():
        kw_id = slug if slug.startswith("kw_") else f"kw_{slug}"
        kw_obj = keywords.get(kw_id)
        if kw_obj:
            tooltips[kw_id] = {
                "slug": kw_id,
                "nameEn": kw_obj["nameEn"],
                "nameEs": kw_obj["nameEs"],
                "typeLineEs": "Mecánica / Palabra clave",
                "category": "keyword",
                "categoryLabelEs": "Palabra clave",
                "rarity": "keyword",
                "iconUrl": None,
                "bgUrl": None,
                "properties": [],
                "requirements": [],
                "grantsSkill": None,
                "implicits": [],
                "explicits": [],
                "description": kw_obj["bodyEs"],
                "flavourEs": None,
                "poe2dbUrl": kw_obj["poe2dbUrl"],
                "isEnglishOnly": False,
                "isPreview10": False,
            }

    fix_card_categories(tooltips)

    # Export preview_tooltips_en.json for cards still in English
    preview_en = {
        slug: {
            "slug": slug,
            "nameEn": c["nameEn"],
            "nameEs": c["nameEs"],
            "typeLineEs": c["typeLineEs"],
            "properties": c["properties"],
            "requirements": c["requirements"],
            "implicits": c["implicits"],
            "explicits": c["explicits"],
            "description": c["description"],
        }
        for slug, c in tooltips.items()
        if c.get("isEnglishOnly")
    }

    (PROC_DIR / "tooltips.json").write_text(json.dumps(tooltips, ensure_ascii=False, indent=2), encoding="utf-8")
    (PROC_DIR / "keywords.json").write_text(json.dumps(keywords, ensure_ascii=False, indent=2), encoding="utf-8")
    (PROC_DIR / "preview_tooltips_en.json").write_text(json.dumps(preview_en, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"   Saved tooltips.json ({len(tooltips)}), keywords.json ({len(keywords)}), preview_tooltips_en.json ({len(preview_en)})")

    # 5. Generate balanced translation chunks
    print("5. Generating translation chunks...")
    # Clear old chunk files
    for old in CHUNKS_DIR.glob("chunk_*.json"):
        old.unlink()

    sec_by_id = {s["id"]: s for s in raw["sections"]}

    def flatten_section_items(sec, b_slice=None):
        blocks = sec["blocks"][b_slice] if b_slice is not None else sec["blocks"]
        items = []
        for blk in blocks:
            items.append({
                "id": blk["id"],
                "kind": blk["kind"],
                "tag": blk.get("tag"),
                "text_en": blk["textEn"],
            })
            for ch in blk.get("children", []):
                items.append({
                    "id": ch["id"],
                    "kind": ch["kind"],
                    "tag": ch.get("tag"),
                    "text_en": ch["textEn"],
                })
        return items

    def block_chars(blk: dict) -> int:
        return len(blk["textEn"]) + sum(len(c["textEn"]) for c in blk.get("children", []))

    def split_blocks_by_chars(sec: dict, num_parts: int) -> list[slice]:
        blocks = sec["blocks"]
        total = sum(block_chars(b) for b in blocks)
        slices = []
        start = 0
        acc = 0
        target = total / num_parts
        for idx, blk in enumerate(blocks):
            acc += block_chars(blk)
            if len(slices) < num_parts - 1 and acc >= target * (len(slices) + 1):
                slices.append(slice(start, idx + 1))
                start = idx + 1
        slices.append(slice(start, None))
        return slices

    s08_slices = split_blocks_by_chars(sec_by_id["s08"], 3)
    s43_slices = split_blocks_by_chars(sec_by_id["s43"], 2)
    s44_slices = split_blocks_by_chars(sec_by_id["s44"], 2)

    chunk_specs = [
        ("chunk_01", [f"s{i:02d}" for i in range(1, 8)], None),  # Overview + Duelist + Shadow + Other New Skills
        ("chunk_02", ["s08"], s08_slices[0]),                      # Unique Items 1/3
        ("chunk_03", ["s08"], s08_slices[1]),                      # Unique Items 2/3
        ("chunk_04", ["s08"], s08_slices[2]),                      # Unique Items 3/3
        ("chunk_05", ["s09"], None),                              # Player Changes
        ("chunk_06", [f"s{i:02d}" for i in range(10, 18)], None), # Ascendancy Changes..Gemling
        ("chunk_07", [f"s{i:02d}" for i in range(18, 30)], None), # Deadeye..Invoker
        ("chunk_08", ["s30", "s31"], None),                       # Passive Tree + Skill Changes
        ("chunk_09", [f"s{i:02d}" for i in range(32, 37)], None), # Bow..Occult Skill Changes
        ("chunk_10", [f"s{i:02d}" for i in range(37, 43)], None), # Primal..Item Skill Changes
        ("chunk_11", ["s43"], s43_slices[0]),                      # Support Gem Changes 1/2
        ("chunk_12", ["s43"], s43_slices[1]),                      # Support Gem Changes 2/2
        ("chunk_13", ["s44"], s44_slices[0]),                      # Item Changes 1/2
        ("chunk_14", ["s44"], s44_slices[1]),                      # Item Changes 2/2
        ("chunk_15", [f"s{i:02d}" for i in range(45, 52)], None), # Endgame..General
        ("chunk_16", [f"s{i:02d}" for i in range(53, 60)], None), # Bug Fixes..Items
        ("chunk_17", [f"s{i:02d}" for i in range(60, 72)], None), # Bug Fixes Campaign..Updates 8 Dec
    ]

    manifest = []
    for cid, sec_ids, b_slice in chunk_specs:
        chunk_sections = []
        chunk_items = []
        glossary_map = {}
        seen_sec_titles = set()
        for sid in sec_ids:
            sec = sec_by_id[sid]
            items = flatten_section_items(sec, b_slice if len(sec_ids) == 1 else None)
            chunk_items.extend(items)
            # Only ask to translate section title on first part of split sections
            include_title = (b_slice is None) or (b_slice.start in (None, 0))
            if include_title and sid not in seen_sec_titles:
                chunk_sections.append({"id": sid, "title_en": sec["titleEn"]})
                seen_sec_titles.add(sid)
            # Collect entities actually present in chunk_items (and title)
            chunk_text_blob = (sec["titleEn"] if include_title else "") + "\n" + "\n".join(it["text_en"] for it in items)
            for slug, ent in section_entities[sid].items():
                if ent["en"] in chunk_text_blob:
                    # Only include in glossary if we have a tooltip for it (or it's a useful official term)
                    tt = tooltips.get(slug) or tooltips.get(f"kw_{slug}")
                    es_name = tt["nameEs"] if tt else ent["es"]
                    use_slug = tt["slug"] if tt else slug
                    glossary_map[use_slug] = {
                        "en": ent["en"],
                        "es": es_name,
                        "slug": use_slug,
                        "category": tt["category"] if tt else ent["category"],
                    }

        chunk_obj = {
            "chunkId": cid,
            "sections": chunk_sections,
            "glossary": sorted(glossary_map.values(), key=lambda x: (-len(x["en"]), x["en"])),
            "items": chunk_items,
        }
        out_f = CHUNKS_DIR / f"{cid}.json"
        out_f.write_text(json.dumps(chunk_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        chars = sum(len(it["text_en"]) for it in chunk_items)
        manifest.append((cid, len(chunk_sections), len(chunk_items), len(glossary_map), chars))
        print(f"   {cid}: {len(chunk_sections):2d} sections, {len(chunk_items):3d} items, {len(glossary_map):3d} glossary terms, {chars:5d} chars")

    total_items_in_chunks = sum(m[2] for m in manifest)
    expected = raw["meta"]["paragraphsCount"] + raw["meta"]["totalListItems"]
    assert total_items_in_chunks == expected, f"Mismatch: chunks have {total_items_in_chunks}, expected {expected}"
    print(f"STEP 2 COMPLETE! Total chunk items = {total_items_in_chunks} (matches {expected} exactly)")


if __name__ == "__main__":
    main()
