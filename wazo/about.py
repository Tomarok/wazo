"""Portrait of a species: a text and a large photo from Wikipedia, or a photo from iNaturalist.

Fetched the first time someone asks for it, then kept on disk.
"""

import html
import io
import json
import re
import urllib.request
import uuid
from collections.abc import Callable
from pathlib import Path

from PIL import Image

from . import regions
from .motion import Box

WIKIPEDIA = "https://{}.wikipedia.org/w/api.php"
MAX_PHOTO_BYTES = 20_000_000
LARGE = 1200
WIDTH, LIGHT_WIDTH = 1920, 480
INTRO_LENGTH, DETAIL_LENGTH = 450, 330
# Headings of the articles, in both languages, from the most to the least precise.
TOPICS = {
    "looks": r"descri|morpholog|mensur|dimension|plumage|appearance",
    "food": r"alimentation|régime alim|nourriture|diet|food|feeding",
    "habitat": r"habitat|répartition|distribution|range",
    "nest": r"nidification|reproduction|breeding|nest",
    "song": r"vocal|chant|voix|voice|song|call",
}
OFF_TOPIC = re.compile(r"sous-esp|subspecies|dégradation|perte|loss|succès|similar", re.IGNORECASE)


Locate = Callable[[list[Image.Image]], list[Box | None]]


def portrait(species: str, language: str, directory: Path, locate: Locate) -> dict:
    """Text and details in the language if possible, and the credits of the photo."""
    saved = directory / f"{_slug(species)}.{language}.json"
    if saved.exists():
        return json.loads(saved.read_text())
    current = _current_name(species)
    article = None
    for candidate in dict.fromkeys((language, *regions.LANGUAGES)):
        if article := _article(current, candidate):
            break
    photo = _photo(species, current, directory, locate)
    if not article and not photo:
        raise LookupError(species)
    result = (article or {"text": "", "details": [], "source": ""}) | {"photo": photo}
    _write(saved, json.dumps(result, ensure_ascii=False).encode())
    return result


def photo_file(species: str, directory: Path, light: bool = False) -> Path:
    return directory / f"{_slug(species)}{'.light' if light else ''}.webp"


def _slug(species: str) -> str:
    return re.sub(r"[^a-z]+", "-", species.lower()).strip("-")


def _write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{uuid.uuid4().hex}.part")
    partial.write_bytes(content)
    partial.replace(path)


def _current_name(species: str) -> str:
    """Name used today for a bird that the model still knows by an older one."""
    renamed = regions.load(regions.RENAMED_FILE)
    return next((new for new, old in renamed.items() if old == species), species)


def _article(species: str, language: str) -> dict | None:
    page = regions.fetch(
        WIKIPEDIA.format(language),
        action="query",
        format="json",
        formatversion=2,
        prop="extracts|info|pageprops",
        inprop="url",
        explaintext=1,
        redirects=1,
        titles=species,
    )["query"]["pages"][0]
    text = page.get("extract", "")
    if not text or "disambiguation" in page.get("pageprops", {}):
        return None
    intro, sections = _sections(text)
    details = []
    for topic, pattern in TOPICS.items():
        if found := _topic(sections, pattern):
            details.append({"topic": topic, "text": found})
    return {
        "text": _shorten(intro, INTRO_LENGTH),
        "details": details,
        "source": page.get("fullurl", ""),
    }


def _sections(text: str) -> tuple[str, list[tuple[int, str, str]]]:
    """Introduction, then level, heading and own text of each section."""
    parts = re.split(r"^(=+) (.+?) \1[ \t]*$", text, flags=re.MULTILINE)
    levels, headings, bodies = parts[1::3], parts[2::3], parts[3::3]
    return parts[0], [
        (len(level), heading, body)
        for level, heading, body in zip(levels, headings, bodies, strict=True)
    ]


def _topic(sections: list[tuple[int, str, str]], pattern: str) -> str:
    for word in pattern.split("|"):
        for index, (level, heading, body) in enumerate(sections):
            if not re.search(word, heading, re.IGNORECASE) or OFF_TOPIC.search(heading):
                continue
            if text := _shorten(body, DETAIL_LENGTH):
                return text
            # Only a title above smaller sections: the first of them opens the subject.
            for below, title, inner in sections[index + 1 :]:
                if below <= level:
                    break
                if not OFF_TOPIC.search(title) and (text := _shorten(inner, DETAIL_LENGTH)):
                    return text
    return ""


def _shorten(text: str, length: int) -> str:
    """Whole sentences only, at least one, without lists nor remains of the page layout."""
    # Some articles break their lines in the middle of a sentence.
    text = re.sub(r"(?<![.!?:;\s])[ \t]*\n+[ \t]*(?=[a-zà-ÿ])", " ", text)
    lines = [line.strip() for line in text.splitlines()]
    kept = [
        line
        for line in lines
        if len(line) > 25 and line[-1] in ".!?»)" and not line[0].islower() and line[0] != "("
    ]
    clean = re.sub(r"\(\s*[,;]?\s*\)", "", " ".join(kept))
    clean = re.sub(r"\s+([,.])", r"\1", re.sub(r"\s+", " ", clean)).strip()
    # A single letter before the point is an abbreviation, as in "T. m. merula".
    sentences = re.split(r"(?<=[\w)»%]{2}[.!?])\s+(?=[A-ZÀ-Ý«])", clean)
    result = sentences[0]
    for sentence in sentences[1:]:
        if len(result) + len(sentence) >= length:
            break
        result += f" {sentence}"
    return result


def _webp(image: Image.Image, width: int) -> bytes:
    copy = image.copy()
    copy.thumbnail((width, width))
    output = io.BytesIO()
    copy.save(output, "WEBP", quality=80)
    return output.getvalue()


def _photo(species: str, current: str, directory: Path, locate: Locate) -> dict | None:
    """Saves a large photo that may be shown, and returns its credits.

    The one of the English article is preferred: it is chosen to show a typical adult,
    where iNaturalist may start with a young bird of another colour.
    """
    found = _wikipedia_photo(current) or _inaturalist_photo(current)
    if not found:
        return None
    address, credits = found
    request = urllib.request.Request(address, headers=regions.HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        content = response.read(MAX_PHOTO_BYTES)
    with Image.open(io.BytesIO(content)) as opened:
        image = opened.convert("RGB")
    for light, width in ((True, LIGHT_WIDTH), (False, WIDTH)):
        _write(photo_file(species, directory, light), _webp(image, width))
    return credits | {"box": locate([image])[0]}


def _wikipedia_photo(species: str) -> tuple[str, dict] | None:
    query = {"action": "query", "format": "json", "formatversion": 2}
    site = WIKIPEDIA.format("en")
    lead = regions.fetch(
        site,
        **query,
        prop="pageimages",
        piprop="name",
        pilicense="free",
        redirects=1,
        titles=species,
    )["query"]["pages"][0].get("pageimage")
    if not lead:
        return None
    page = regions.fetch(
        site,
        **query,
        prop="imageinfo",
        iiprop="url|size|mime|extmetadata",
        iiurlwidth=1920,
        titles=f"File:{lead}",
    )["query"]["pages"][0]
    image = page.get("imageinfo", [{}])[0]
    if image.get("mime") != "image/jpeg" or max(image["width"], image["height"]) < LARGE:
        return None
    details = image.get("extmetadata", {})
    author = html.unescape(re.sub(r"<[^>]+>", "", details.get("Artist", {}).get("value", "")))
    return image.get("thumburl") or image["url"], {
        "author": " ".join(author.split())[:80],
        "site": "Wikimedia Commons",
        "license": details.get("LicenseShortName", {}).get("value", ""),
        "source": image.get("descriptionurl", ""),
    }


def _inaturalist_photo(species: str) -> tuple[str, dict] | None:
    found = regions.fetch(f"{regions.API}taxa", q=species, rank="species", per_page=10)["results"]
    taxon = next((taxon for taxon in found if taxon["name"] == species), None)
    if not taxon:
        return None
    details = regions.fetch(f"{regions.API}taxa/{taxon['id']}")["results"][0]
    photos = [
        entry["photo"]
        for entry in details.get("taxon_photos", [])
        # Shown cropped: the licenses that forbid changes are left out.
        if entry["photo"].get("license_code") and "nd" not in entry["photo"]["license_code"]
    ]
    if not photos:
        return None

    def side(photo: dict) -> int:
        size = photo.get("original_dimensions") or {}
        return max(size.get("width") or 0, size.get("height") or 0)

    photo = next((photo for photo in photos if side(photo) >= LARGE), max(photos, key=side))
    author = re.match(r"\(c\) (.+?), (?:some|all|no) rights", photo.get("attribution", ""))
    code = photo["license_code"]
    return photo["url"].replace("/square.", "/original."), {
        "author": author[1] if author else "",
        "site": "iNaturalist",
        "license": "CC0" if code == "cc0" else code.upper().replace("CC-", "CC "),
        "source": f"https://www.inaturalist.org/photos/{photo['id']}",
    }
