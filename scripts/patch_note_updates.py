import json
from collections import Counter
from pathlib import Path


UPDATES_PATH = Path(__file__).resolve().parent.parent / "data" / "patch-note-updates.json"


def flatten(blocks):
    for block in blocks:
        yield block
        yield from flatten(block.get("children", []))


def apply_patch_updates(patch: dict) -> list[dict]:
    updates = json.loads(UPDATES_PATH.read_text(encoding="utf-8"))
    sections = patch["sections"]
    original = {
        block["id"]: block for section in sections for block in flatten(section["blocks"])
    }
    updated = {
        block["id"]: block for section in updates["sections"] for block in flatten(section["blocks"])
    }
    for old_id, new_id in updates["superseded"].items():
        assert new_id in updated, f"Destino de revisión desconocido: {new_id}"
        original[old_id]["supersededBy"] = new_id

    chapter = updates["chapter"]
    chapter_fields = {"chapterTitleEs": chapter["titleEs"], "chapterTitleEn": chapter["titleEn"]}
    for entry in patch["meta"]["chapters"]:
        if entry["id"] == chapter["id"]:
            entry.update(chapter)
    for section in sections:
        if section["chapterId"] == chapter["id"]:
            section.update(chapter_fields)
    for section in updates["sections"]:
        section.update(chapter_fields)
    sections.extend(updates["sections"])

    meta = patch["meta"]
    blocks = [block for section in sections for block in flatten(section["blocks"])]
    kinds = Counter(block["kind"] for block in blocks)
    tags = Counter(block.get("tag") for block in blocks)
    meta.update({
        "sectionsCount": len(sections),
        "paragraphsCount": kinds["paragraph"],
        "bulletsCount": kinds["bullet"],
        "subbulletsCount": kinds["subbullet"],
        "totalListItems": kinds["bullet"] + kinds["subbullet"],
        "tagCounts": {tag: tags[tag] for tag in meta["tagCounts"]},
    })
    return list(updated.values())
