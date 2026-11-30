from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from report_extras import create_question_labels_pdf
from utils.localized_templates import localized_bytes
from utils.translations import t

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "question_labelling_template.xlsx"


@pytest.mark.parametrize("language", ["en", "dz"])
def test_question_upload_batches_and_reviewed_pdf(language, tmp_path):
    workbook = load_workbook(BytesIO(localized_bytes(TEMPLATE.read_bytes(), ".xlsx", language)))
    stem = "འབྲུག་གི་དར་ཆའི་ཚོས་གཞི་ཚུ་བྲིས།" if language == "dz" else "Explain the difference using evidence."
    for number in range(1, 13):
        for column, value in enumerate((f"Q{number}", stem, "A. Copper\nB. Wood", "Use evidence."), 1):
            workbook.active.cell(number + 3, column, value)
    data = BytesIO()
    workbook.save(data)

    app = AppTest.from_string("from pages.question_labelling import render; render()")
    app.session_state["lang"] = language
    app.run()
    app.file_uploader[0].set_value(("questions.xlsx", data.getvalue(), "application/octet-stream")).run()
    assert not app.error
    app.text_input[0].set_value("fake-key")

    def classify(key, items, *, dzongkha):
        assert key == "fake-key" and dzongkha == (language == "dz")
        assert all(stem in item and "A. Copper\nB. Wood" in item and "Use evidence." in item for item in items)
        return [{"bloom": "Analyze", "competency": "Transfer and reasoning",
                 "rationale": "དཔང་པོ་ལུ་བརྟེན་ཏེ་རྒྱུ་མཚན་བཤད་དགོ།" if dzongkha else "The item requires comparing evidence."}
                for _ in items]

    def capture(questions, rows):
        result = create_question_labels_pdf(questions, rows)
        (tmp_path / "report.pdf").write_bytes(result)
        return result

    with patch("pages.question_labelling.suggest_labels", side_effect=classify) as call, \
         patch("pages.question_labelling.create_question_labels_pdf", side_effect=capture) as pdf:
        app.button[0].click().run()
        assert not app.exception
        assert [len(batch.args[1]) for batch in call.call_args_list] == [10, 2]
        assert [question.identifier for question in pdf.call_args.args[0]] == [f"Q{i}" for i in range(1, 13)]
        edited_label = t("Evaluate", language)
        app.session_state[f"question_label_editor_1_{language}"] = {
            "edited_rows": {"0": {"bloom": edited_label}}, "added_rows": [], "deleted_rows": [],
        }
        app.run()
        assert not app.exception
        assert pdf.call_args.args[1][0]["bloom"] == edited_label
    report = PdfReader(tmp_path / "report.pdf")
    assert len(report.pages) >= 1
    if language == "en":
        assert "Evaluate" in "".join(page.extract_text() for page in report.pages)


def test_original_download_recognized_without_sheet_dimensions():
    from utils.question_workbook import read_questions
    with pytest.raises(ValueError, match="Enter at least one question"):
        read_questions(TEMPLATE.read_bytes())
