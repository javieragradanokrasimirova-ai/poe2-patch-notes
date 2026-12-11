import json
import re
from pathlib import Path


SITE = "https://poe2-notas.pages.dev"
TITLE = "Conquistadores de Wraeclast · Path of Exile 2 Parche 1.0"
CHAPTER_SLUGS = {
    "overview": "resumen-y-liga",
    "new-classes": "nuevas-clases-y-habilidades",
    "uniques": "objetos-unicos",
    "player": "cambios-al-jugador",
    "ascendancies": "cambios-de-ascendencia",
    "passive-tree": "arbol-de-habilidades-pasivas",
    "skills": "cambios-de-habilidades",
    "supports": "gemas-de-asistencia",
    "items": "cambios-de-objetos",
    "endgame": "endgame-y-ligas",
    "world-ui": "mundo-interfaz-y-general",
    "bugfixes": "correccion-de-errores",
    "updates": "actualizaciones-8-dic",
}
COMPLETE = "poe2-1.0-completo.md"
TAGS = {"buff": "MEJORA", "nerf": "NERF", "change": "CAMBIO", None: "CAMBIO"}
MARKER = re.compile(r"\{\{([^{}|]+)\|([^{}]+)\}\}")


def bilingual(label: str, english: str | None) -> str:
    return f"{label} ({english})" if english and english != label else label


def render_patch_sections(sections: list, cards: dict, heading: str) -> tuple[str, set[str]]:
    cited = set()

    def render_marker(match: re.Match) -> str:
        slug, label = match.groups()
        card = cards[slug]
        cited.add(slug)
        return bilingual(label, card.get("nameEn"))

    def render_block(block: dict, level: int = 0) -> list[str]:
        label = TAGS[block.get("tag")]
        body = MARKER.sub(render_marker, block["textEs"])
        indent = "  " * level
        if target := block.get("supersededBy"):
            body = f"[Revisado después]({SITE}/#{target}) · {body}"
        lines = [f"{indent}- [{label}] {body}"]
        for image in block.get("images", []):
            caption = image.get("captionEs") or image["captionEn"]
            lines.append(f"{indent}  - [{caption}]({SITE}/{image['src'].lstrip('/')})")
        for child in block.get("children", []):
            lines.extend(render_block(child, level + 1))
        return lines

    lines = []
    for section in sections:
        lines.extend([f"{heading} {section['titleEs']}", ""])
        if source := section.get("sourceUrl"):
            lines.extend([f"{section['sourceDate']} · [Publicación de GGG]({source})", ""])
        for block in section["blocks"]:
            lines.extend(render_block(block))
        lines.append("")
    return "\n".join(lines), cited


def render_appendix(cited: set[str], cards: dict, keywords: dict) -> str:
    lines = ["## Apéndice de fichas PoE2DB mencionadas en este capítulo", ""]
    for slug in sorted(cited, key=lambda key: (cards[key]["nameEs"].casefold(), key)):
        card = cards[slug]
        name = bilingual(card["nameEs"], card.get("nameEn"))
        version = "vista previa 1.0" if card.get("isPreview10") else "pre-1.0"

        def compact(text: str) -> str:
            return " ".join(MARKER.sub(lambda m: m[2], text).split())

        details = []
        if card.get("typeLineEs") and card["category"] != "keyword":
            details.append(compact(card["typeLineEs"]))
        for field in ("properties", "requirements", "implicits", "explicits"):
            details.extend(compact(line) for line in card.get(field, []))
        if grant := card.get("grantsSkill"):
            details.append(compact(grant.get("rawText") or f"Otorga la habilidad {grant['nameEs']}"))
        description = card.get("description") or keywords.get(slug, {}).get("bodyEs")
        if description:
            details.append(compact(description))
        suffix = " — " + " · ".join(dict.fromkeys(details)) if details else ""
        lines.append(f"- **{name}** (`{slug}`) · {card['categoryLabelEs']} · {version}{suffix}")
    return "\n".join(lines)


def write_ai_reference(public: Path, patch: dict, cards: dict, keywords: dict) -> None:
    directory = public / "ai"
    directory.mkdir(parents=True, exist_ok=True)
    index = []
    complete_chapters = []
    for number, chapter in enumerate(patch["meta"]["chapters"], 1):
        chapter_id = chapter["id"]
        title = chapter["titleEs"]
        sections = [section for section in patch["sections"] if section["chapterId"] == chapter_id]
        filename = f"{number:02d}-{CHAPTER_SLUGS[chapter_id]}.md"
        body, cited = render_patch_sections(sections, cards, "##")
        heading = [
            f"# {number:02d}. {title}",
            f"> {TITLE}.",
            "> Notas del parche en español de España, con los nombres ingleses de las entidades entre paréntesis.",
            "> Los apéndices distinguen las fichas pre-1.0 de las fichas de vista previa 1.0.",
            f"> [Guía de lectura y todos los capítulos]({SITE}/llms.txt).",
        ]
        chapter_text = "\n".join(heading) + "\n\n" + body + "\n" + render_appendix(cited, cards, keywords) + "\n"
        path = directory / filename
        path.write_text(chapter_text, encoding="utf-8", newline="\n")
        index.append(f"- [{title}]({SITE}/ai/{filename}) — {len(sections)} "
                     f"{'sección' if len(sections) == 1 else 'secciones'}, aprox. {path.stat().st_size / 1024:.0f} KiB.")
        complete_chapters.append(f"## {title}\n\n" + render_patch_sections(sections, cards, "###")[0])

    complete_text = (
        f"# {TITLE}\n\n"
        f"> Edición completa en español de España, con {len(patch['sections'])} secciones.\n"
        f"> [Índice de capítulos, fichas y guía de lectura]({SITE}/llms.txt).\n\n"
        + "\n".join(complete_chapters)
    )
    (directory / COMPLETE).write_text(complete_text, encoding="utf-8", newline="\n")

    guide = [
        f"# {TITLE}",
        "",
        "> Notas del parche en español de España. La terminología del juego sigue las fichas en castellano de PoE2DB (/sp/).",
        "",
        "Los bloques usan [MEJORA], [NERF] o [CAMBIO]. [CAMBIO] también identifica novedades, correcciones y párrafos sin etiqueta en el original.",
        "En la terminología de Path of Exile, «aumentado» y «reducido» se combinan de forma aditiva. «Más» y «menos» son multiplicadores.",
        "Las revisiones del 10 y 11 de diciembre usan la fecha de Nueva Zelanda (NZT). «Revisado después» enlaza al texto vigente.",
        "Las fichas de PoE2DB sin la etiqueta «Vista previa 1.0» contienen datos pre-1.0. Si las cifras difieren, usa la nota del parche para interpretar la versión 1.0.",
        "",
        "## Capítulos",
        "",
        *index,
        "",
        "## Lectura completa y datos",
        "",
        f"- [Notas completas del parche]({SITE}/ai/{COMPLETE}) — todas las secciones en un solo archivo.",
        f"- [Notas del parche en JSON]({SITE}/data/patch-notes.json) — secciones, etiquetas y textos en inglés y español.",
        f"- [Fichas en JSON]({SITE}/data/tooltips.json) — datos de entidades, habilidades concedidas e indicadores de versión.",
        f"- [Palabras clave en JSON]({SITE}/data/keywords.json) — glosario de mecánicas.",
    ]
    (public / "llms.txt").write_text("\n".join(guide) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    public = Path(__file__).resolve().parent.parent / "public"
    patch, cards, keywords = (
        json.loads((public / "data" / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("patch-notes", "tooltips", "keywords")
    )
    write_ai_reference(public, patch, cards, keywords)
