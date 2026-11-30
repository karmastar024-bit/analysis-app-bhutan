"""Teacher review of Bloom and competency-demand suggestions."""
from hashlib import sha256
from pathlib import Path

import pandas as pd
import streamlit as st

from analysis.question_labels import BLOOM, COMPETENCY, MAX_QUESTIONS, REVIEW, LabellingError, suggest_labels
from pages.home import BLOOM_BRANCH
from report_extras import create_question_labels_pdf
from utils.localized_templates import download_bytes
from utils.question_workbook import read_questions
from utils.translations import current_lang, t

TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "question_labelling_template.xlsx"


def render():
    st.header(t(BLOOM_BRANCH))
    st.caption(t("Review what each question asks students to do. Use the full stem and any answer options or marking criteria."))
    with st.expander(t("Competency rubric")):
        for label, meaning in zip(COMPETENCY, (
            "Recall or basic understanding.",
            "Use a taught method in a familiar situation.",
            "Choose or adapt a method, justify a decision, or solve a nonroutine problem.",
        )):
            st.markdown(f"**{t(label)}** · {t(meaning)}")
        st.caption(t("These labels describe question demand. Use your subject blueprint to confirm the classification."))

    instructions, download = st.columns([3, 1.4])
    instructions.caption(t("Start with the Excel template. Enter one question per row, with its ID and any answer options or marking criteria."))
    download.download_button(
        t("Download Excel template"), download_bytes(TEMPLATE), "Question_Labelling_Template.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch",
    )
    uploaded = st.file_uploader(t("Upload .xlsx"), type=["xlsx"], label_visibility="collapsed",
                                key="question_labelling_upload")
    if uploaded is None:
        return

    raw = uploaded.getvalue()
    signature = sha256(raw).hexdigest()
    try:
        questions = read_questions(raw)
    except ValueError as error:
        st.error(t(str(error)))
        return

    with st.form("question_labelling_form"):
        api_key = st.text_input(t("Gemini API key"), type="password", max_chars=256)
        st.markdown(f"[{t('Get a Gemini API key')}](https://aistudio.google.com/api-keys)")
        st.caption(t("Use a Gemini project on the free tier with billing disabled."))
        st.info(t("Submitting sends these questions to Google. Free-tier submissions may be used to improve Google products. Enter only questions you can share, without student data or confidential exam content."))
        submitted = st.form_submit_button(t("Suggest labels with Gemini"), type="primary")

    if submitted:
        if not api_key.strip():
            st.error(t("Enter your Gemini API key."))
        else:
            try:
                with st.spinner(t("Labelling questions…")):
                    rows = []
                    for start in range(0, len(questions), MAX_QUESTIONS):
                        prompts = [item.prompt() for item in questions[start:start + MAX_QUESTIONS]]
                        rows.extend(suggest_labels(api_key, prompts, dzongkha=current_lang() == "dz"))
            except LabellingError as error:
                st.error(t(str(error)))
            else:
                st.session_state["question_label_result"] = (signature, rows)
                st.session_state["question_label_revision"] = st.session_state.get("question_label_revision", 0) + 1

    saved_signature, rows = st.session_state.get("question_label_result", (None, None))
    if saved_signature != signature:
        return

    st.subheader(t("Review suggested labels"))
    st.caption(t("Review and edit the latest successful suggestions below."))
    edited = st.data_editor(
        pd.DataFrame([{
            "identifier": question.identifier,
            "question": question.text,
            "bloom": t(row["bloom"]),
            "competency": t(row["competency"]),
            "rationale": row["rationale"],
        } for question, row in zip(questions, rows)]),
        key=f"question_label_editor_{st.session_state['question_label_revision']}_{current_lang()}",
        hide_index=True,
        width="stretch",
        disabled=["identifier", "question"],
        column_config={
            "identifier": st.column_config.TextColumn(t("Question ID")),
            "question": st.column_config.TextColumn(t("Question text")),
            "bloom": st.column_config.SelectboxColumn(t("Bloom level"), options=[t(x) for x in (*BLOOM, REVIEW)], required=True),
            "competency": st.column_config.SelectboxColumn(t("Competency level"), options=[t(x) for x in (*COMPETENCY, REVIEW)], required=True),
            "rationale": st.column_config.TextColumn(t("Rationale"), max_chars=1500, required=True),
        },
    )
    st.download_button(
        t("Download PDF report"), create_question_labels_pdf(questions, edited.to_dict("records")),
        "Question_Labelling_Report.pdf", "application/pdf", icon=":material/download:", on_click="ignore",
    )
