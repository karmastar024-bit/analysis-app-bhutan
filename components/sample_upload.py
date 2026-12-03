"""Offer the bundled fictional class when the upload field is empty."""
from io import BytesIO
from pathlib import Path

import streamlit as st

from utils.translations import t


SAMPLES = Path(__file__).resolve().parents[1] / "data" / "key_stage_5"


def sample_download(filename, panel=st):
    from utils.localized_templates import download_bytes

    path = SAMPLES / filename
    paper = path.suffix == ".pdf"
    panel.download_button(
        t("Download Class XI sample paper" if paper else "Download Class XI sample workbook"),
        path.read_bytes() if paper else download_bytes(path), filename,
        mime="application/pdf" if paper else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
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
