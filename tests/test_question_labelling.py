from io import BytesIO
import json
from unittest.mock import patch
from zipfile import ZipFile

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from streamlit.testing.v1 import AppTest

from analysis.question_labels import COMPETENCY
from report_extras import create_question_labels_pdf
from utils.exam_paper import paper_parts


def document(extension):
    buf = BytesIO()
    lines = ["Section A", "1. Bhutan's capital is ___.", "2. What is 5 + 2?", "Section B", "1. Explain how rainfall affects crops."]
    if extension == "pdf":
        canvas = Canvas(buf)
        for i, line in enumerate(lines):
            canvas.drawString(40, 740 - 20 * i, line)
        canvas.save()
    else:
        with ZipFile(buf, "w") as archive:
            body = "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in lines)
            archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + body + "</w:body></w:document>")
    return buf.getvalue()


@pytest.mark.parametrize("extension,language", [("pdf", "en"), ("docx", "dz")])
def test_exam_review_and_pdf(extension, language, tmp_path):
    raw = document(extension)
    app = AppTest.from_string("from pages.question_labelling import render; render()")
    app.session_state["lang"] = language
    app.run()
    app.file_uploader[0].set_value((f"exam.{extension}", raw, "application/octet-stream")).run()
    assert not app.error and not app.get("download_button")
    app.text_input[0].set_value("test")
    rows = [dict(section=section, kind=kind, identifier=identifier, question=stem,
                 bloom="Understand", competency=COMPETENCY[0], rationale="Interpret the prompt.")
            for section, kind, identifier, stem in (
                ("Section A", "Fill in the blanks", "1", "Bhutan's capital is ___."),
                ("Section A", "Short answer", "2", "What is 5 + 2?"),
                ("Section B", "Short answer", "1", "Explain how rainfall affects crops."))]

    def respond(request, timeout):
        payload = json.loads(request.data)
        assert payload["generationConfig"]["responseJsonSchema"]["items"]["properties"]["competency"]["enum"][:3] == list(COMPETENCY)
        assert payload["contents"][0]["parts"] == paper_parts(f"exam.{extension}", raw)
        return BytesIO(json.dumps({"candidates": [{"finishReason": "STOP", "content": {
            "parts": [{"text": json.dumps(rows)}]}}]}).encode())

    def capture(groups):
        pdf = create_question_labels_pdf(groups)
        (tmp_path / "report.pdf").write_bytes(pdf)
        return pdf

    with patch("analysis.question_labels.urlopen", side_effect=respond), patch(
            "pages.question_labelling.create_question_labels_pdf", side_effect=capture) as report:
        app.button[0].click().run()
        assert not app.exception and not app.error
        app.session_state["exam_editor_1_1"] = {"edited_rows": {"0": {"rationale": "Edited reason."}},
                                                "added_rows": [], "deleted_rows": []}
        assert not report.called and not app.get("download_button")
        app.button(key="confirm_questions").click().run(timeout=45)
        assert app.session_state["teacher_label_examples"][0]["rationale"] == "Edited reason."
        groups = report.call_args.args[0]
        assert [g.split(" · ")[0] for g, _ in groups] == ["Section A", "Section A", "Section B"]
        assert groups[1][1][0]["rationale"] == "Edited reason."
    reader = PdfReader(tmp_path / "report.pdf")
    assert len(reader.pages) >= 1
    if language == "en":
        text = "".join(p.extract_text() for p in reader.pages)
        assert "Questions by assessment objective" in text and "AO1" in text
        assert text.index("capital") < text.index("Edited reason.") < text.index("rainfall")


@pytest.mark.parametrize("name", ["paper.pdf", "paper.docx", "paper.xlsx"])
def test_invalid_paper(name):
    with pytest.raises(ValueError):
        paper_parts(name, b"invalid")


def test_word_figure_keeps_its_position():
    source = BytesIO(document("docx"))
    updated = BytesIO()
    with ZipFile(source) as original, ZipFile(updated, "w") as out:
        xml = original.read("word/document.xml").replace(b"</w:p>", b'''<w:drawing><a:blip xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:embed="rId1"/></w:drawing></w:p>''', 1)
        out.writestr("word/document.xml", xml)
        out.writestr("word/_rels/document.xml.rels", '<Relationships><Relationship Id="rId1" Target="media/pic.png"/></Relationships>')
        out.writestr("word/media/pic.png", b"image bytes")
    text, caption, image = paper_parts("exam.docx", updated.getvalue())
    assert text["text"].index("[Figure rId1]") < text["text"].index("capital")
    assert caption["text"] == "Figure rId1" and image["inlineData"]["mimeType"] == "image/png"


def test_blueprint_check_counts_reviewed_labels_and_excludes_unclassified():
    from analysis.question_labels import BLOOM, COMPETENCY, REVIEW
    from analysis.question_mix import question_mix, WARNING, SMALL

    rows = [{"identifier": str(i), "question": "Sample question", "rationale": "Sample reason",
             "bloom": level, "competency": COMPETENCY[0]}
            for level, count in zip(BLOOM, (1, 3, 6, 6, 3, 1)) for i in range(count)]
    rows.append(dict(rows[0], bloom=REVIEW, competency=REVIEW))
    groups = [("Section A", rows)]
    counts, note = question_mix(groups)
    assert not note
    assert [n for _, n in counts[0][1]] == [1, 3, 6, 6, 3, 1, 1]
    assert [n for _, n in counts[1][1]] == [20, 0, 0, 1]
    for row in rows[:-1]:
        row["bloom"] = BLOOM[-1]
    assert question_mix(groups)[1] == WARNING
    assert question_mix([("A", rows[:5])])[1] == SMALL
    report = PdfReader(BytesIO(create_question_labels_pdf(groups)))
    assert "bell-shaped target" in report.pages[0].extract_text()
