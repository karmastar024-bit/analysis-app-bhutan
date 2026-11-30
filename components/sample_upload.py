"""Offer the bundled fictional class when the upload field is empty."""
from io import BytesIO
from pathlib import Path

import streamlit as st

from utils.translations import t


def sample_or_upload(upload, filename):
    if upload is not None:
        return upload
    if st.toggle(t("Use a fictional sample class"), key=f"demo_{filename}"):
        sample = BytesIO((Path(__file__).resolve().parents[1] / "data" / filename).read_bytes())
        sample.name = filename
        return sample
    return None
