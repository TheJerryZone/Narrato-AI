"""Downloads built from released versions: EPUB, PDF, CBZ and image ZIP."""

import io
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from html import escape
from typing import Any
from uuid import UUID

from PIL import Image

from app.core.errors import AppError
from app.storage.base import AssetStorage

LIMIT = 300 * 1024 * 1024
MIME = "application/epub+zip"


@dataclass(frozen=True, slots=True)
class Work:
    id: UUID
    title: str
    author: str
    language: str
    description: str
    cover_key: str | None
    direction: str
    chapters: list[tuple[str, dict[str, Any]]]


def pages(work: Work) -> list[dict[str, Any]]:
    found = [p for _, content in work.chapters for p in content.get("pages") or [] if p]
    if not found:
        raise AppError("nothing_to_export", "This work has no pages to export", 422)
    if sum(p["size"] for p in found) > LIMIT:
        raise AppError("export_too_large", "Export fewer chapters at once", 422)
    return found


def images(work: Work, storage: AssetStorage, comic: bool) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as pack:
        for i, page in enumerate(pages(work), 1):
            kind = page["type"].split("/")[1].replace("jpeg", "jpg")
            pack.writestr(f"{i:04d}.{kind}", storage.get(page["key"]))
        if comic:
            manga = "YesAndRightToLeft" if work.direction == "rtl" else "No"
            pack.writestr(
                "ComicInfo.xml",
                '<?xml version="1.0" encoding="utf-8"?>\n<ComicInfo>'
                f"<Title>{escape(work.title)}</Title>"
                f"<Summary>{escape(work.description)}</Summary>"
                f"<Writer>{escape(work.author)}</Writer>"
                f"<PageCount>{len(pages(work))}</PageCount>"
                f"<Manga>{manga}</Manga></ComicInfo>",
            )
    return out.getvalue()


def pdf(work: Work, storage: AssetStorage) -> bytes:
    def sheets() -> Any:
        for page in pages(work):
            with Image.open(io.BytesIO(storage.get(page["key"]))) as art:
                yield art.convert("RGB")

    rest = sheets()
    out = io.BytesIO()
    next(rest).save(
        out,
        "PDF",
        save_all=True,
        append_images=rest,
        resolution=144,
        quality=95,
        title=work.title,
        author=work.author,
    )
    return out.getvalue()


CODES = {
    "english": "en", "japanese": "ja", "korean": "ko", "chinese": "zh",
    "spanish": "es", "french": "fr", "german": "de", "hindi": "hi",
    "portuguese": "pt", "arabic": "ar", "italian": "it", "russian": "ru",
}  # fmt: skip


def epub(work: Work, storage: AssetStorage) -> bytes:
    texts = [(t, c["blocks"]) for t, c in work.chapters if c.get("blocks")]
    if not texts:
        raise AppError("nothing_to_export", "This work has no text to export", 422)
    lang = CODES.get(work.language.lower(), "und")
    head = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<html xmlns="http://www.w3.org/1999/xhtml" '
        f'xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="{lang}" lang="{lang}">'
    )
    items, spine, nav = [], [], []
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as book:
        book.writestr("mimetype", MIME, zipfile.ZIP_STORED)
        book.writestr(
            "META-INF/container.xml",
            '<?xml version="1.0"?><container version="1.0" '
            'xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
            '<rootfile full-path="OEBPS/book.opf" '
            'media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        if work.cover_key:
            book.writestr("OEBPS/cover.jpg", storage.get(work.cover_key))
            items.append(
                '<item id="cover" href="cover.jpg" media-type="image/jpeg" '
                'properties="cover-image"/>'
            )
        for i, (title, content) in enumerate(texts, 1):
            body = "".join(
                "<hr/>"
                if b["kind"] == "break"
                else "<p>" + escape(b["text"]).replace("\n", "<br/>") + "</p>"
                for b in content
            )
            book.writestr(
                f"OEBPS/c{i}.xhtml",
                f"{head}<head><title>{escape(title)}</title></head>"
                f"<body><h1>{escape(title)}</h1>{body}</body></html>",
            )
            items.append(
                f'<item id="c{i}" href="c{i}.xhtml" '
                'media-type="application/xhtml+xml"/>'
            )
            spine.append(f'<itemref idref="c{i}"/>')
            nav.append(f'<li><a href="c{i}.xhtml">{escape(title)}</a></li>')
        book.writestr(
            "OEBPS/nav.xhtml",
            f"{head}<head><title>{escape(work.title)}</title></head><body>"
            f'<nav epub:type="toc"><h1>{escape(work.title)}</h1>'
            f"<ol>{''.join(nav)}</ol></nav></body></html>",
        )
        about = (
            f"<dc:description>{escape(work.description)}</dc:description>"
            if work.description.strip()
            else ""
        )
        now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        book.writestr(
            "OEBPS/book.opf",
            '<?xml version="1.0" encoding="utf-8"?>\n'
            '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
            'unique-identifier="id">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
            f'<dc:identifier id="id">urn:uuid:{work.id}</dc:identifier>'
            f"<dc:title>{escape(work.title)}</dc:title>"
            f"<dc:creator>{escape(work.author)}</dc:creator>"
            f"<dc:language>{lang}</dc:language>{about}"
            f'<meta property="dcterms:modified">{now}</meta></metadata>'
            '<manifest><item id="nav" href="nav.xhtml" '
            'media-type="application/xhtml+xml" properties="nav"/>'
            f"{''.join(items)}</manifest><spine>{''.join(spine)}</spine></package>",
        )
    return out.getvalue()
