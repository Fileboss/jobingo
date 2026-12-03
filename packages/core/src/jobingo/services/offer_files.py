"""The text of an offer dropped as a file: plain text, Markdown, Word (.docx, and .doc
through antiword), LibreOffice (.odt) or PDF. The file is untrusted: its kind is read from
its bytes, not its name, and every reader has a size limit. The text then goes through
the same intake as a pasted one, so nothing here calls the model."""

import base64
import binascii
import io
import logging
import re
import shutil
import subprocess  # nosec B404: antiword, with a fixed argument list and no shell
import tempfile
import zipfile
from collections.abc import Callable
from pathlib import Path
from xml.etree import ElementTree

from pydantic import BaseModel, Field
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from jobingo.domain.offers import MAX_INTAKE_CHARS
from jobingo.logs import event

log = logging.getLogger(__name__)

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_XML_BYTES = 20 * 1024 * 1024  # uncompressed, against a zip bomb
MAX_PDF_PAGES = 50
ANTIWORD_TIMEOUT_S = 20
MAX_TEXT_CHARS = MAX_INTAKE_CHARS

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
_OLE_MAGIC = bytes.fromhex("d0cf11e0a1b11ae1")


class OfferFile(BaseModel):
    data_base64: str = Field(max_length=(MAX_FILE_BYTES + 2) // 3 * 4)


class OfferFileText(BaseModel):
    text: str


class UnreadableFileError(Exception):
    """The file cannot be read. The message is shown to the user."""


def _docx(archive: zipfile.ZipFile) -> str:
    paragraphs: list[str] = []
    for paragraph in _xml(archive, "word/document.xml").iter(f"{_W}p"):
        parts: list[str] = []
        for node in paragraph.iter():
            if node.tag == f"{_W}t":
                parts.append(node.text or "")
            elif node.tag == f"{_W}tab":
                parts.append("\t")
            elif node.tag in (f"{_W}br", f"{_W}cr"):
                parts.append("\n")
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs)


def _odt_inline(node: ElementTree.Element) -> str:
    parts = [node.text or ""]
    for child in node:
        if child.tag == f"{_TEXT}s":
            parts.append(" " * int(child.get(f"{_TEXT}c", "1")))
        elif child.tag == f"{_TEXT}tab":
            parts.append("\t")
        elif child.tag == f"{_TEXT}line-break":
            parts.append("\n")
        else:
            parts.append(_odt_inline(child))
        parts.append(child.tail or "")
    return "".join(parts)


def _odt(archive: zipfile.ZipFile) -> str:
    root = _xml(archive, "content.xml")
    blocks = (node for node in root.iter() if node.tag in (f"{_TEXT}p", f"{_TEXT}h"))
    return "\n".join(_odt_inline(block) for block in blocks)


def _xml(archive: zipfile.ZipFile, name: str) -> ElementTree.Element:
    try:
        info = archive.getinfo(name)
    except KeyError as missing:
        raise UnreadableFileError(
            "Ce document est incomplet : son texte est introuvable."
        ) from missing
    if info.file_size > MAX_XML_BYTES:
        raise UnreadableFileError("Ce document est trop gros une fois décompressé.")
    try:
        # The standard parser fetches no external entity, and expat caps entity expansion.
        return ElementTree.fromstring(archive.read(info))  # nosec B314
    except ElementTree.ParseError as broken:
        raise UnreadableFileError(
            "Ce document est abîmé : son texte n'a pas pu être lu."
        ) from broken


def _zipped(data: bytes) -> str:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as broken:
        raise UnreadableFileError("Ce document est abîmé : il n'a pas pu être ouvert.") from broken
    with archive:
        names = set(archive.namelist())
        if "word/document.xml" in names:
            return _docx(archive)
        if "content.xml" in names:
            return _odt(archive)
    raise UnreadableFileError(
        "Ce document n'est ni un fichier Word (.docx) ni un fichier LibreOffice (.odt)."
    )


def _pdf(data: bytes) -> str:
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UnreadableFileError("Ce PDF est protégé par un mot de passe.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise UnreadableFileError(f"Ce PDF a plus de {MAX_PDF_PAGES} pages.")
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    except (PyPdfError, ValueError, KeyError, TypeError) as broken:
        raise UnreadableFileError("Ce PDF est abîmé : son texte n'a pas pu être lu.") from broken


Runner = Callable[[list[str]], subprocess.CompletedProcess[bytes]]


def _run(argv: list[str]) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(  # nosec B603: a fixed program and a temporary path, no shell
        argv, capture_output=True, timeout=ANTIWORD_TIMEOUT_S, check=False
    )


def _doc(data: bytes, run: Runner) -> str:
    """The old Word format, through antiword: no Python library reads it."""
    program = shutil.which("antiword")
    if program is None:
        raise UnreadableFileError(
            "Les fichiers .doc ne sont pas lus sur ce serveur. Enregistrez l'annonce en .docx ou"
            " en PDF, ou collez son texte."
        )
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "annonce.doc"
        path.write_bytes(data)
        try:
            done = run([program, "-m", "UTF-8.txt", "-w", "0", str(path)])
        except subprocess.TimeoutExpired as slow:
            raise UnreadableFileError("Ce fichier .doc est trop long à lire.") from slow
    if done.returncode != 0:
        raise UnreadableFileError(
            "Ce fichier .doc n'a pas pu être lu : est-ce bien un document Word ?"
        )
    return done.stdout.decode("utf-8", errors="replace")


def _plain(data: bytes) -> str:
    if b"\x00" in data:
        raise UnreadableFileError(
            "Ce fichier n'est pas du texte. Les formats lus : .txt, .md, .doc, .docx, .odt et .pdf."
        )
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


def _tidy(text: str) -> str:
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def read_offer_file(user_id: int, upload: OfferFile, run: Runner = _run) -> OfferFileText:
    """The file's text, for the user to read before it is extracted. Raises
    `UnreadableFileError`."""
    try:
        data = base64.b64decode(upload.data_base64, validate=True)
    except (binascii.Error, ValueError) as broken:
        raise UnreadableFileError("Ce fichier n'a pas pu être reçu. Réessayez.") from broken
    if len(data) > MAX_FILE_BYTES:
        raise UnreadableFileError(
            f"Fichier trop lourd ({MAX_FILE_BYTES // (1024 * 1024)} Mo au maximum)."
        )
    if data.startswith(b"%PDF"):
        kind, text = "pdf", _pdf(data)
    elif data.startswith(b"PK\x03\x04"):
        kind, text = "zip", _zipped(data)
    elif data.startswith(_OLE_MAGIC):
        kind, text = "doc", _doc(data, run)
    elif data.lstrip().startswith(b"{\\rtf"):
        raise UnreadableFileError(
            "Les fichiers RTF ne sont pas lus. Enregistrez l'annonce en .docx ou en PDF."
        )
    else:
        kind, text = "text", _plain(data)
    text = _tidy(text)
    if not text:
        raise UnreadableFileError(
            "Ce fichier ne contient pas de texte lisible. Un PDF scanné est une image :"
            " copiez son texte à la main."
        )
    if len(text) > MAX_TEXT_CHARS:
        raise UnreadableFileError(
            f"Ce fichier contient plus de {MAX_TEXT_CHARS:,} caractères.".replace(",", " ")
            + " Gardez seulement l'annonce."
        )
    event(log, "offer_file.read", user_id=user_id, kind=kind, chars=len(text))
    return OfferFileText(text=text)
