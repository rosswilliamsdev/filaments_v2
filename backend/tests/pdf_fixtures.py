"""Small PDFs built in memory with pypdf, so upload tests need no binary files or network.

`make_pdf([["line 1", "line 2"], ["page 2 line"]])` writes one page per list, each line
as its own text line in Helvetica. An empty list is a page with no text at all (what a
scanned page looks like to a text extractor).
"""

import io

from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page_stream(lines: list[str]) -> bytes:
    if not lines:
        return b""
    ops = ["BT", "/F1 11 Tf", "14 TL", "72 720 Td"]
    for line in lines:
        ops.append(f"({_escape(line)}) Tj T*")
    ops.append("ET")
    return "\n".join(ops).encode("latin-1")


def make_pdf(
    pages: list[list[str]], *, password: str | None = None, owner_password: str | None = None
) -> bytes:
    """`password` is needed to open the PDF; `password=""` with an `owner_password` makes a
    PDF that's encrypted only to restrict printing and copying, and opens without one."""
    writer = PdfWriter()
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
            NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
        }
    )
    font_ref = writer._add_object(font)
    for lines in pages:
        page = writer.add_blank_page(width=612, height=792)
        stream = DecodedStreamObject()
        stream.set_data(_page_stream(lines))
        page[NameObject("/Contents")] = writer._add_object(stream)
        page[NameObject("/Resources")] = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
    if password is not None:
        writer.encrypt(user_password=password, owner_password=owner_password)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


LEASE_PDF_LINES = ["Lease terms", "Deposit: $1,200"]
