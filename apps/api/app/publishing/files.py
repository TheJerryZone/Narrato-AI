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
    """One JPEG per page, written as it is read so only one is ever decoded."""
    out = io.BytesIO()
    at: list[int] = []

    def add(body: str, stream: bytes | None = None) -> None:
        at.append(out.tell())
        out.write(f"{len(at)} 0 obj\n{body}\n".encode())
        if stream is not None:
            out.write(b"stream\n" + stream + b"\nendstream\n")
        out.write(b"endobj\n")

    def text(value: str) -> str:
        return f"<{(chr(0xFEFF) + value).encode('utf-16-be').hex()}>"

    found = pages(work)
    out.write(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    kids = " ".join(f"{4 + i * 3} 0 R" for i in range(len(found)))
    add("<< /Type /Catalog /Pages 2 0 R >>")
    add(f"<< /Type /Pages /Count {len(found)} /Kids [{kids}] >>")
    add(f"<< /Title {text(work.title)} /Author {text(work.author)} >>")
    for page in found:
        data = storage.get(page["key"])
        with Image.open(io.BytesIO(data)) as art:
            wide, high = art.size
            if art.format != "JPEG" or art.mode != "RGB":
                flat = io.BytesIO()
                art.convert("RGB").save(flat, "JPEG", quality=95)
                data = flat.getvalue()
        w, h, n = wide / 2, high / 2, len(at) + 1
        draw = f"q {w} 0 0 {h} 0 0 cm /P Do Q".encode()
        add(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w} {h}] /Contents {n + 1} "
            f"0 R /Resources << /XObject << /P {n + 2} 0 R >> >> >>"
        )
        add(f"<< /Length {len(draw)} >>", draw)
        add(
            f"<< /Type /XObject /Subtype /Image /Width {wide} /Height {high} "
            "/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode "
            f"/Length {len(data)} >>",
            data,
        )
    end = out.tell()
    out.write(f"xref\n0 {len(at) + 1}\n0000000000 65535 f \n".encode())
    out.write("".join(f"{x:010d} 00000 n \n" for x in at).encode())
    out.write(
        f"trailer\n<< /Size {len(at) + 1} /Root 1 0 R /Info 3 0 R >>\n"
        f"startxref\n{end}\n%%EOF\n".encode()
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
