"""Read the question-only template without accepting student-response columns."""
from dataclasses import dataclass
from io import BytesIO
from zipfile import ZipFile

from openpyxl import load_workbook

from utils.translations import t

HEADERS = ("Question ID", "Question text", "Answer options", "Marking criteria")
MAX_ITEMS = 50
MAX_LENGTHS = (60, 2000, 1500, 1000)


@dataclass(frozen=True)
class Question:
    identifier: str
    text: str
    options: str
    criteria: str

    def prompt(self):
        return "\n".join((
            f"Question: {self.text}",
            f"Answer options: {self.options}",
            f"Marking criteria: {self.criteria}",
        ))


def read_questions(raw):
    if len(raw) > 1024 * 1024:
        raise ValueError("The question workbook must be 1 MB or smaller.")
    try:
        with ZipFile(BytesIO(raw)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 8 * 1024 * 1024:
                raise ValueError
        book = load_workbook(BytesIO(raw), read_only=True, data_only=False)
    except Exception:
        raise ValueError("Open the workbook in Excel, save it as .xlsx, and upload it again.") from None
    try:
        if len(book.worksheets) != 1:
            raise ValueError("Use the question template with its single Questions sheet.")
        sheet = book.worksheets[0]
        if sheet.max_row is None or sheet.max_column is None:
            sheet.calculate_dimension(force=True)
        if sheet.title not in ("Questions", t("Questions", "dz")) or sheet.max_column != len(HEADERS):
            raise ValueError("Use the question template with its single Questions sheet.")
        rows = sheet.iter_rows(min_row=3, max_row=MAX_ITEMS + 3, max_col=len(HEADERS))
        columns = tuple(str(cell.value or "").strip() for cell in next(rows, ()))
        if columns not in (HEADERS, tuple(t(label, "dz") for label in HEADERS)):
            raise ValueError("Keep the four column headings from the question template.")
        if sheet.max_row > MAX_ITEMS + 3:
            raise ValueError("Use the first 50 rows under the template headings.")
        questions = []
        identifiers = set()
        for row_number, cells in enumerate(rows, 4):
            if all(cell.value is None for cell in cells):
                continue
            if any(cell.data_type == "f" for cell in cells):
                raise ValueError("Use plain text in the question workbook. Remove any formulas.")
            values = [str(cell.value).strip() if cell.value is not None else "" for cell in cells]
            identifier, stem, _, _ = values
            if not identifier or not stem:
                raise ValueError("Every filled row needs a question ID and question text.")
            if identifier.casefold() in identifiers:
                raise ValueError("Use a different question ID for each row.")
            if any(len(value) > limit for value, limit in zip(values, MAX_LENGTHS)):
                raise ValueError("One or more question fields are too long. Shorten the text and try again.")
            identifiers.add(identifier.casefold())
            questions.append(Question(*values))
        if not questions:
            raise ValueError("Enter at least one question in the workbook.")
        return questions
    finally:
        book.close()
