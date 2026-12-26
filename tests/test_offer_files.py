"""An offer dropped as a file: its text is read by code, and the user reads it before the
intake. Every file here is built by the test, with fictional text."""

import base64
import io
import subprocess
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jobingo.services import offer_files
from jobingo.services.offer_files import OfferFile, UnreadableFileError, read_offer_file

OFFER = "Développeur Python — Stratus, Lyon"


def _upload(data: bytes) -> OfferFile:
    return OfferFile(data_base64=base64.b64encode(data).decode())


def _read(data: bytes) -> str:
    return read_offer_file(1, _upload(data)).text


def _zip(files: dict[str, str | bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def _docx(body: str) -> bytes:
    return _zip(
        {
            "[Content_Types].xml": "<Types/>",
            "word/document.xml": (
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                f"<w:body>{body}</w:body></w:document>"
            ),
        }
    )


def _odt(body: str) -> bytes:
    return _zip(
        {
            "mimetype": "application/vnd.oasis.opendocument.text",
            "content.xml": (
                "<office:document-content"
                ' xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0"'
                ' xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0">'
                f"<office:body><office:text>{body}</office:text></office:body>"
                "</office:document-content>"
            ),
        }
    )


def _pdf(*lines: str) -> bytes:
    """A one-page PDF with real text, its offsets computed so that any reader accepts it."""
    stream = "BT /F1 12 Tf 72 720 Td 14 TL " + " ".join(f"({line}) '" for line in lines) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R"
        " /Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = b"%PDF-1.4\n"
    offsets: list[int] = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return out


def test_plain_text_and_markdown_are_read_as_they_are():
    assert _read(f"# {OFFER}\n\nCDI, télétravail partiel.\n".encode()) == (
        f"# {OFFER}\n\nCDI, télétravail partiel."
    )
    assert _read("Poste à Lyon".encode("cp1252")) == "Poste à Lyon"
    assert _read(b"\xef\xbb\xbfAvec BOM\r\n\r\n\r\n\r\nFin") == "Avec BOM\n\nFin"


def test_a_word_document_keeps_its_paragraphs_tabs_and_breaks():
    body = (
        f"<w:p><w:r><w:t>{OFFER}</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>Salaire</w:t><w:tab/><w:t>55 000 €</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>Ligne un</w:t><w:br/><w:t>Ligne deux</w:t></w:r></w:p>"
    )
    assert _read(_docx(body)) == f"{OFFER}\nSalaire\t55 000 €\nLigne un\nLigne deux"


def test_a_libreoffice_document_keeps_headings_spaces_and_spans():
    body = (
        f"<text:h>{OFFER}</text:h>"
        '<text:p>Contrat :<text:s text:c="2"/><text:span>CDI</text:span> à Lyon</text:p>'
        "<text:list><text:list-item><text:p>Python</text:p></text:list-item></text:list>"
    )
    assert _read(_odt(body)) == f"{OFFER}\nContrat :  CDI à Lyon\nPython"


def test_a_pdf_gives_its_text():
    text = _read(_pdf("Developpeur Python", "Stratus, Lyon"))
    assert "Developpeur Python" in text
    assert "Stratus, Lyon" in text


def test_the_kind_comes_from_the_bytes_not_the_name():
    """A .docx renamed .txt, or the reverse: the content decides."""
    assert _read(_docx(f"<w:p><w:r><w:t>{OFFER}</w:t></w:r></w:p>")) == OFFER


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"\x89PNG\r\n\x1a\n\x00\x00", "n'est pas du texte"),
        (b"{\\rtf1\\ansi Bonjour}", "RTF"),
        (b"   \n\n ", "pas de texte lisible"),
        (_pdf(), "pas de texte lisible"),
        (b"%PDF-1.4 cut", "abîmé"),
        (b"PK\x03\x04 cut", "abîmé"),
        (_zip({"autre.xml": "<a/>"}), "ni un fichier Word"),
        (_docx("<w:p>"), "abîmé"),
        (("x" * 50_001).encode(), "plus de 50 000 caractères"),
    ],
)
def test_an_unreadable_file_is_refused_with_a_reason(data: bytes, message: str):
    with pytest.raises(UnreadableFileError, match=message):
        _read(data)


def test_a_zip_bomb_is_refused_before_it_is_inflated():
    bomb = _zip({"word/document.xml": b"\x00" * (offer_files.MAX_XML_BYTES + 1)})
    assert len(bomb) < 100_000
    with pytest.raises(UnreadableFileError, match="trop gros"):
        _read(bomb)


def test_a_file_over_the_limit_is_refused():
    with pytest.raises(UnreadableFileError, match="trop lourd"):
        _read(b"a" * (offer_files.MAX_FILE_BYTES + 1))


_DOC = bytes.fromhex("d0cf11e0a1b11ae1") + b"\x00" * 504


def _found(_: str) -> str:
    return "/usr/bin/antiword"


def _missing(_: str) -> None:
    return None


def test_an_old_word_document_goes_through_antiword(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(offer_files.shutil, "which", _found)
    calls: list[list[str]] = []

    def antiword(argv: list[str]) -> subprocess.CompletedProcess[bytes]:
        calls.append(argv)
        assert Path(argv[-1]).read_bytes() == _DOC
        return subprocess.CompletedProcess(argv, 0, stdout=f"{OFFER}\n".encode())

    assert read_offer_file(1, _upload(_DOC), run=antiword).text == OFFER
    assert calls[0][:-1] == ["/usr/bin/antiword", "-m", "UTF-8.txt", "-w", "0"]
    assert not Path(calls[0][-1]).exists()  # the temporary copy is gone


def test_an_old_word_document_says_what_went_wrong(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(offer_files.shutil, "which", _missing)
    with pytest.raises(UnreadableFileError, match=r"\.doc ne sont pas lus sur ce serveur"):
        _read(_DOC)

    monkeypatch.setattr(offer_files.shutil, "which", _found)

    def failing(argv: list[str]) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(argv, 1, stdout=b"")

    def slow(argv: list[str]) -> subprocess.CompletedProcess[bytes]:
        raise subprocess.TimeoutExpired(argv, 20)

    with pytest.raises(UnreadableFileError, match="bien un document Word"):
        read_offer_file(1, _upload(_DOC), run=failing)
    with pytest.raises(UnreadableFileError, match="trop long"):
        read_offer_file(1, _upload(_DOC), run=slow)


def test_the_route_gives_the_text_or_the_reason(client: TestClient):
    def post(data: bytes):
        return client.post(
            "/api/offers/file", json={"data_base64": base64.b64encode(data).decode()}
        )

    answer = post(_docx(f"<w:p><w:r><w:t>{OFFER}</w:t></w:r></w:p>"))
    assert answer.status_code == 200, answer.text
    assert answer.json() == {"text": OFFER}

    refused = post(b"{\\rtf1 Bonjour}")
    assert refused.status_code == 400
    assert "RTF" in refused.json()["message"]

    assert (
        client.post("/api/offers/file", json={"data_base64": "pas du base64 !"}).status_code == 400
    )
