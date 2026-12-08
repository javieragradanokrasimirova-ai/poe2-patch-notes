import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def localize_tooltip_icons(tooltips: dict, public: Path) -> None:
    directory = public / "images" / "icons"
    directory.mkdir(parents=True, exist_ok=True)
    references = {}
    for card in tooltips.values():
        for entry in (card, card.get("grantsSkill") or {}):
            for field in ("iconUrl", "bgUrl"):
                url = entry.get(field)
                if not url:
                    continue
                if any(placeholder in url.lower() for placeholder in ("blankgem.png", "iconunknowncharacter.webp")):
                    entry[field] = None
                    continue
                parsed = urlsplit(url)
                if parsed.hostname in (None, "web.poecdn.com") and parsed.path.startswith("/protected/"):
                    if not parsed.hostname:
                        url = f"https://web.poecdn.com{url}"
                    references.setdefault(parsed.path, []).append((url, entry, field))

    def download(group: tuple) -> tuple:
        path, refs = group
        image = Path(path)
        name = re.sub(r"[^a-zA-Z0-9_-]+", "-", image.stem).strip("-")
        # Include the parent folder to keep equally named skill and item art distinct.
        folder = re.sub(r"[^a-zA-Z0-9_-]+", "-", image.parent.name)
        stem = f"{folder}-{name}"
        extensions = {b"\x89PNG\r\n\x1a\n": ".png", b"WEBP": ".webp"}
        for suffix in extensions.values():
            filename = f"{stem}{suffix}"
            if (directory / filename).is_file():
                return refs, filename
        for url in dict.fromkeys(url for url, _, _ in refs):
            try:
                request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urlopen(request, timeout=8) as response:
                    data = response.read()
            except OSError:
                continue
            signature = b"WEBP" if data.startswith(b"RIFF") and data[8:12] == b"WEBP" else data[:8]
            if signature in extensions:
                filename = stem + extensions[signature]
                (directory / filename).write_bytes(data)
                return refs, filename
        return refs, None

    missing = 0
    with ThreadPoolExecutor(max_workers=8) as pool:
        for refs, filename in pool.map(download, sorted(references.items())):
            missing += filename is None
            for _, entry, field in refs:
                entry[field] = f"/images/icons/{filename}" if filename else None
    print(f"Protected icons: {len(references) - missing} local, {missing} unavailable")
