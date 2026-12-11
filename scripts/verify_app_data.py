import json
import re
from pathlib import Path

from build_ai_reference import CHAPTER_SLUGS, COMPLETE, SITE, TAGS
from patch_note_updates import apply_patch_updates, flatten


ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "public"
MARKER = re.compile(r"\{\{([^{}|]+)\|([^{}]+)\}\}")
CORRUPTION = re.compile(r"[^\W\d_]\?[^\W\d_]|(?:^|\s)\?[^\W\d_]|\ufffd")
BLOCK_LINE = re.compile(r"^\s*- \[(?:MEJORA|NERF|CAMBIO)\] ", re.M)
FORBIDDEN = (
    "[DNT", "[12,969]", "[Weapon|", "[passive_", "[Targe|", "web.poecdn.com/protected",
    "BlankGem.png", "IconUnknownCharacter.webp", "Gender: M", "Gender: F", "Gender: {{v|",
)


def strings(node, path=""):
    if isinstance(node, str):
        yield path, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from strings(value, f"{path}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from strings(value, f"{path}/{index}")


def main() -> None:
    errors = []

    def check(label: str, actual, expected) -> None:
        print(f"{label}: {actual}")
        if actual != expected:
            errors.append(f"{label}: esperado {expected}, obtenido {actual}")

    def read_json(path: Path):
        return json.loads(path.read_text(encoding="utf-8"))

    patch, cards, keywords = (read_json(PUBLIC / "data" / f"{stem}.json")
                              for stem in ("patch-notes", "tooltips", "keywords"))
    raw = read_json(ROOT / "data" / "raw" / "patch-notes-en.json")
    raw["sections"] = [section for section in raw["sections"] if section["blocks"]]
    pdf_sections_count = len(raw["sections"])
    pdf_blocks_count = sum(len(list(flatten(section["blocks"]))) for section in raw["sections"])
    check("Secciones del PDF original", pdf_sections_count, 70)
    check("Bloques del PDF original", pdf_blocks_count, 1745)
    web_blocks = apply_patch_updates(raw)
    sections = patch["sections"]
    blocks = [block for section in sections for block in flatten(section["blocks"])]
    blocks_by_id = {block["id"]: block for block in blocks}
    section_count = len(raw["sections"])
    block_count = pdf_blocks_count + len(web_blocks)
    check("Secciones", len(sections), section_count)
    check("Secciones en metadatos", patch["meta"]["sectionsCount"], section_count)
    check("Identificadores únicos de sección", len({s["id"] for s in sections}), section_count)
    check("Secciones vacías", sum(not s["blocks"] for s in sections), 0)
    check("Bloques e hijos", len(blocks), block_count)
    check("Identificadores únicos de bloque", len(blocks_by_id), block_count)
    check("Bloques sin texto español", sum(not b.get("textEs", "").strip() for b in blocks), 0)
    check("Metadatos según el PDF y las revisiones",
          all(patch["meta"].get(key) == value for key, value in raw["meta"].items()), True)
    check("Revisiones sin destino válido", sum(
        "supersededBy" in block and block["supersededBy"] not in blocks_by_id for block in blocks
    ), 0)
    check("Bloques web sin traducción o etiqueta válida", sum(
        blocks_by_id[block["id"]].get("textEs") != block["textEs"] or block["tag"] is None or block["tag"] not in TAGS
        for block in web_blocks if block["id"] in blocks_by_id
    ), 0)

    def without_translation(node):
        if isinstance(node, dict):
            return {key: without_translation(value) for key, value in node.items()
                    if key not in {"textEs", "titleEs"}}
        if isinstance(node, list):
            return [without_translation(item) for item in node]
        return node

    check("Secciones, bloques, imágenes, etiquetas y texto EN según el PDF y las revisiones",
          without_translation(sections) == without_translation(raw["sections"]), True)

    broken = []
    dangling = []
    occurrences = dict.fromkeys(FORBIDDEN, 0)
    for dataset, node in (("notas", patch), ("fichas", cards), ("palabras clave", keywords)):
        for path, value in strings(node, dataset):
            if re.search(r"\{\{|\}\}", MARKER.sub("", value)):
                broken.append(path)
            for match in MARKER.finditer(value):
                slug = match[1]
                if dataset == "notas":
                    valid = slug in cards
                else:
                    valid = slug == "v" or (slug.startswith("kw:") and slug[3:] in keywords)
                if not valid:
                    dangling.append(f"{path} → {slug}")
            for term in FORBIDDEN:
                occurrences[term] += value.lower().count(term.lower())

    check("Marcadores rotos o desbalanceados", len(broken), 0)
    check("Marcadores con slug colgante", len(dangling), 0)
    errors.extend(broken + dangling)
    for term, count in occurrences.items():
        check(f"Apariciones de {term}", count, 0)

    restricted = {
        "s43_b116": "amuletos",
        "s43_b085": "{{kw_Shock|electrocución}}",
        "s43_b203": "{{kw_Shock|electrocución}}",
        "s44_b019": "Potencia lenta",
        "s53_b001": "Potencia lenta",
    }
    for block_id, term in restricted.items():
        check(f"Apariciones literales de {term} en {block_id}",
              blocks_by_id[block_id]["textEs"].count(term), 0)
    for block_id in ("s43_b085", "s43_b166", "s43_b203"):
        check(f"Marcador de Parálisis en {block_id}",
              "{{kw_Electrocution|" in blocks_by_id[block_id]["textEs"], True)
    check("Marcador de Viales en Bounty", blocks_by_id["s43_b116"]["textEs"].count("{{kw_Charms|viales}}"), 2)
    for gender, classes in {"Masculino": ("Duelist", "Shadow", "Mercenary", "Monk", "Warrior", "Druid"),
                            "Femenino": ("Sorceress", "Witch", "Huntress", "Ranger")}.items():
        check(f"Clases con Género: {gender}",
              sum(f"Género: {gender}" in cards[slug]["properties"] for slug in classes), len(classes))

    grants = [card["grantsSkill"] for card in cards.values() if card.get("grantsSkill")]
    check("Habilidades concedidas con destino colgante",
          sum(bool(g["slug"]) and g["slug"] not in cards for g in grants), 0)
    print(f"Habilidades concedidas con ficha: {sum(bool(g['slug']) for g in grants)}/{len(grants)}")
    icons = {url for card in cards.values() for entry in (card, card.get("grantsSkill") or {})
             for field in ("iconUrl", "bgUrl") if (url := entry.get(field)) and url.startswith("/images/icons/")}
    missing_icons = sorted(url for url in icons if not (PUBLIC / url.lstrip("/")).is_file())
    print(f"Iconos locales referenciados: {len(icons)}")
    check("Iconos locales ausentes", len(missing_icons), 0)
    errors.extend(missing_icons)

    directory = PUBLIC / "ai"
    expected_names = [f"{i:02d}-{CHAPTER_SLUGS[chapter['id']]}.md"
                      for i, chapter in enumerate(patch["meta"]["chapters"], 1)]
    expected_names.append(COMPLETE)
    actual_names = sorted(path.name for path in directory.glob("*.md"))
    check("Archivos Markdown de IA", len(actual_names), 14)
    check("Nombres de archivos Markdown esperados", sorted(expected_names) == actual_names, True)
    guide = PUBLIC / "llms.txt"
    guide_text = guide.read_text(encoding="utf-8")
    check("Tamaño de llms.txt inferior a 15 KB", guide.stat().st_size < 15000, True)
    for name in expected_names:
        check(f"Entrada en llms.txt para {name}", f"{SITE}/ai/{name}" in guide_text, True)
    outputs = [guide, *(directory / name for name in actual_names)]
    ai_broken = []
    for path in outputs:
        text = path.read_text(encoding="utf-8")
        if "{{" in text or "}}" in text or CORRUPTION.search(re.sub(r"https?://[^\s)]+", "", text)):
            ai_broken.append(path.name)
    check("Archivos IA con delimitadores o corrupción UTF-8", len(ai_broken), 0)
    errors.extend(ai_broken)

    complete = (directory / COMPLETE).read_text(encoding="utf-8")
    check("Secciones en la edición completa", len(re.findall(r"^### ", complete, re.M)), section_count)
    check("Bloques en la edición completa", len(BLOCK_LINE.findall(complete)), block_count)
    check("Apéndices en la edición completa", complete.count("Apéndice de fichas PoE2DB"), 0)
    for chapter, name in zip(patch["meta"]["chapters"], expected_names[:-1]):
        chapter_sections = [section for section in sections if section["chapterId"] == chapter["id"]]
        chapter_blocks = [block for section in chapter_sections for block in flatten(section["blocks"])]
        text = (directory / name).read_text(encoding="utf-8")
        check(f"Bloques Markdown en {name}", len(BLOCK_LINE.findall(text)), len(chapter_blocks))
        check(f"Secciones Markdown en {name}", len(re.findall(r"^## (?!Apéndice)", text, re.M)), len(chapter_sections))
        cites = {m[1] for block in chapter_blocks for m in MARKER.finditer(block["textEs"])}
        appendix_slugs = re.findall(r"^\- \*\*.*?\*\* \(`([^`]+)`\) · ", text, re.M)
        check(f"Fichas citadas presentes una vez en {name}",
              sorted(appendix_slugs) == sorted(cites), True)

    if errors:
        raise SystemExit("\n".join(errors))
    print(f"VERIFICACIÓN COMPLETA: {section_count} secciones, {block_count} bloques, {len(actual_names)} archivos Markdown y llms.txt.")


if __name__ == "__main__":
    main()
