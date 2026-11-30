"""Prepare the visible exam content for an in-memory Gemini request."""
from base64 import b64encode
from io import BytesIO
from pathlib import Path, PurePosixPath
from zipfile import BadZipFile, ZipFile

from defusedxml import ElementTree
from pypdf import PdfReader

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _word_parts(raw):
    try:
        with ZipFile(BytesIO(raw)) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > 10 * 1024 * 1024:
                raise ValueError
            root = ElementTree.fromstring(archive.read(info))
            images = {}
            blip = "{http://schemas.openxmlformats.org/drawingml/2006/main}blip"
            embed = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"
            image_ids = {node.get(embed) for node in root.iter(blip)}
            if image_ids:
                rels = archive.getinfo("word/_rels/document.xml.rels")
                if rels.file_size > 1024 * 1024:
                    raise ValueError
                total = 0
                for rel in ElementTree.fromstring(archive.read(rels)):
                    identifier = rel.get("Id")
                    target = PurePosixPath(rel.get("Target", ""))
                    if (identifier not in image_ids or rel.get("TargetMode") == "External"
                            or target.is_absolute() or ".." in target.parts):
                        continue
                    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}.get(target.suffix.lower())
                    if not mime:
                        continue
                    entry = archive.getinfo("word/" + str(target))
                    total += entry.file_size
                    if total > 10 * 1024 * 1024:
                        raise ValueError
                    images[identifier] = {"inlineData": {"mimeType": mime,
                                          "data": b64encode(archive.read(entry)).decode("ascii")}}
            numbering = ""
            if "word/numbering.xml" in archive.namelist():
                definition = archive.getinfo("word/numbering.xml")
                if definition.file_size > 1024 * 1024:
                    raise ValueError
                tree = ElementTree.fromstring(archive.read(definition))
                # Retain list formats, starts and overrides to reconstruct printed numbers.
                for level in tree.iter(W + "lvl"):
                    for child in list(level):
                        if child.tag not in {W + "start", W + "numFmt", W + "lvlText", W + "lvlRestart", W + "pStyle"}:
                            level.remove(child)
                numbering = ElementTree.tostring(tree, encoding="unicode")
        body = root.find(W + "body")
        if body is None:
            raise ValueError
    except (BadZipFile, KeyError, ValueError, RuntimeError, ElementTree.ParseError):
        raise ValueError("Open the document in Word and save it again as .docx or PDF.") from None

    lines = []
    for element in body.iter():
        if element.tag == blip and element.get(embed) in images:
            lines.append(f"[Figure {element.get(embed)}]")
        elif ((element.tag == W + "drawing" and element.find(".//" + blip) is None)
              or element.tag in {blip, W + "pict", W + "object", W + "sym",
                           "{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"}):
            raise ValueError("This Word paper contains visual content. Export it as PDF to preserve the questions.")
        if element.tag == W + "tr":
            lines.append("\n")
        elif element.tag == W + "tc":
            lines.append(" | ")
        elif element.tag == W + "p":
            lines.append("\n")
            props = element.find(W + "pPr")
            if props is not None:
                for field in ("pStyle", "numPr/numId", "numPr/ilvl"):
                    entry = props.find("/".join(W + name for name in field.split("/")))
                    if entry is not None:
                        lines.append(f"[{field}={entry.get(W + 'val', '')}] ")
        elif element.tag == W + "t":
            lines.append(element.text or "")
        elif element.tag in (W + "br", W + "tab"):
            lines.append(" ")
    text = "".join(lines).strip()
    if not any(c.isalnum() for c in text):
        raise ValueError("No readable questions were found. Try a PDF of the paper.")
    text = f"Word list definitions:\n{numbering}\nExam paper:\n{text}" if numbering else text
    parts = [{"text": text}]
    for identifier, image in images.items():
        parts.extend([{"text": f"Figure {identifier}"}, image])
    return parts


def paper_parts(filename, raw):
    if not raw or len(raw) > 10 * 1024 * 1024:
        raise ValueError("Upload a PDF or Word paper up to 10 MB.")
    extension = Path(filename).suffix.lower()
    if extension == ".docx":
        return _word_parts(raw)
    if extension != ".pdf":
        raise ValueError("Upload a PDF or Word paper up to 10 MB.")
    try:
        reader = PdfReader(BytesIO(raw))
        if reader.is_encrypted or not reader.pages:
            raise ValueError
    except Exception:
        raise ValueError("Upload a readable PDF without a password.") from None
    return [{"inlineData": {"mimeType": "application/pdf", "data": b64encode(raw).decode("ascii")}}]
