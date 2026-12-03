"""Offer the bundled fictional class when the upload field is empty."""
from io import BytesIO
from pathlib import Path

import streamlit as st

from utils.translations import current_lang, t


SAMPLES = Path(__file__).resolve().parents[1] / "data" / "key_stage_5"


def exam_paper_download():
    if current_lang() == "dz":
        filename, label = "grade_9_dzongkha_I.pdf", "Download Grade 9 Dzongkha I sample paper"
    else:
        filename, label = "grade_7_maths.pdf", "Download Grade 7 Maths sample paper"
    paper = SAMPLES.parent / "exam_papers" / filename
    st.download_button(t(label), paper.read_bytes(), filename, mime="application/pdf",
                       width="stretch", on_click="ignore")


def sample_download(filename, panel=st):
    from utils.localized_templates import download_bytes

    path = SAMPLES / filename
    panel.download_button(
        t("Download Class XI sample workbook"),
        download_bytes(path), filename,
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        width="stretch", on_click="ignore",
    )


def sample_or_upload(upload, filename):
    if upload is not None:
        return upload
    if st.toggle(t("Use a fictional sample class"), key=f"demo_{filename}"):
        sample = BytesIO((SAMPLES / filename).read_bytes())
        sample.name = filename
        return sample
    return None
