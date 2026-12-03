"""Teacher review of Bloom and competency-demand suggestions."""
from hashlib import sha256
from html import escape
from itertools import groupby

import pandas as pd
import streamlit as st

from analysis.question_labels import AO_NOTE, BLOOM, COMPETENCY, COMPETENCY_DESCRIPTIONS, REVIEW, LabellingError, suggest_labels
from analysis.question_mix import question_mix, WARNING
from components.sample_upload import sample_download
from components.charts import question_counts
from pages.home import BLOOM_BRANCH
from report_extras import create_question_labels_pdf
from utils.exam_paper import paper_parts
from utils.translations import current_lang, t


def render():
    with st.container(key="pretest_review"):
        _render_check()


def _render_check():
    st.header(t(BLOOM_BRANCH))
    st.caption(t("Review what each question asks students to do. Use the full stem and any answer options or marking criteria."))
    with st.expander(t("Assessment objectives")):
        for label, meaning in zip(COMPETENCY, COMPETENCY_DESCRIPTIONS):
            st.markdown(f"**{t(label)}** · {t(meaning)}")
        st.caption(t(AO_NOTE))
        st.link_button(t("BCSEA assessment syllabuses"), "https://bcsea.gov.bt/downloads/assessment-syllabus")

    st.caption(t("Upload your school examination paper in its original order. For diagrams or equations, use PDF."))
    uploaded = st.file_uploader(t("Examination paper"), type=["pdf", "docx"],
                                max_upload_size=10, key="question_labelling_upload")
    if uploaded is None:
        sample_download("class_xi_statistics.pdf")
        return

    raw = uploaded.getvalue()
    signature = (sha256(raw).hexdigest(), current_lang(), COMPETENCY)
    try:
        paper = paper_parts(uploaded.name, raw)
    except ValueError as error:
        st.error(t(str(error)))
        return

    with st.form("question_labelling_form"):
        api_key = st.text_input(t("Gemini API key"), type="password", max_chars=256)
        st.markdown(f"[{t('Get a Gemini API key')}](https://aistudio.google.com/api-keys)")
        st.caption(t("Use a Gemini project on the free tier with billing disabled."))
        st.info(t("Submitting shares the exam paper with Google. Free-tier submissions may be used to improve Google products. Use a shareable paper without student data or confidential exam material."))
        examples = st.session_state.get("teacher_label_examples", [])
        share_examples = examples and st.checkbox(t("Include confirmed examples from this session in this Gemini request"))
        submitted = st.form_submit_button(t("Suggest labels with Gemini"), type="primary")

    if submitted:
        if not api_key.strip():
            st.error(t("Enter your Gemini API key."))
        else:
            try:
                with st.spinner(t("Labelling questions…")):
                    rows = suggest_labels(api_key, paper, dzongkha=current_lang() == "dz",
                                          examples=examples if share_examples else ())
            except LabellingError as error:
                st.error(t(str(error)))
            else:
                st.session_state["question_label_result"] = (signature, rows)
                st.session_state["question_label_revision"] = st.session_state.get("question_label_revision", 0) + 1

    saved_signature, rows = st.session_state.get("question_label_result", (None, None))
    if saved_signature != signature:
        return

    st.subheader(t("Review suggested labels"))
    st.caption(t("Check the questions against your paper, then review the labels before printing."))
    reviewed = []
    for index, ((section, kind), group) in enumerate(groupby(rows, key=lambda r: (r["section"], r["kind"]))):
        title = " · ".join(filter(None, (section, t(kind))))
        st.html(f"<h4>{escape(title)}</h4>")
        records = [{"identifier": row["identifier"], "question": row["question"],
                    "bloom": t(row["bloom"]), "competency": t(row["competency"]),
                    "rationale": row["rationale"]} for row in group]
        table_slot = st.empty()
        with st.expander(t("Edit questions and labels")):
            edited = st.data_editor(
                pd.DataFrame(records), key=f"exam_editor_{st.session_state['question_label_revision']}_{index}",
                hide_index=True, width="stretch",
                column_config={
                    "identifier": st.column_config.TextColumn(t("Question ID"), required=True),
                    "question": st.column_config.TextColumn(t("Question text"), required=True),
                    "bloom": st.column_config.SelectboxColumn(t("Bloom level"), options=[t(x) for x in (*BLOOM, REVIEW)], required=True),
                    "competency": st.column_config.SelectboxColumn(t("Assessment objective"), options=[t(x) for x in (*COMPETENCY, REVIEW)], required=True),
                    "rationale": st.column_config.TextColumn(t("Rationale"), required=True),
                },
            )
        headings = dict(zip(edited.columns, map(t, ("Question ID", "Question text", "Bloom level", "Assessment objective", "Rationale"))))
        table = edited.rename(columns=headings).to_html(index=False, border=0, escape=True)
        table_slot.html(f'<div class="ia-result-table" role="region" aria-label="{escape(title)}" tabindex="0">{table}</div>')
        reviewed.append((title, edited.to_dict("records")))
    revision = st.session_state["question_label_revision"]
    current_review = (revision, reviewed)
    if st.session_state.get("confirmed_label_review") != current_review:
        st.caption(t("Review each question and edit any labels or reasons before confirming the report."))
        if not st.button(t("Confirm reviewed questions"), key="confirm_questions", type="primary"):
            return
        st.session_state["confirmed_label_review"] = current_review
        levels = {t(level): level for level in (*BLOOM, *COMPETENCY, REVIEW)}
        examples = []
        for original, row in zip(rows, (r for _, group in reviewed for r in group)):
            example = {"question": row["question"][:1000], "bloom": levels[row["bloom"]],
                       "competency": levels[row["competency"]], "rationale": row["rationale"][:400]}
            changed = any(example[k] != original[k] for k in ("bloom", "competency", "rationale"))
            examples.append((changed, example))
        examples.sort(key=lambda pair: not pair[0])
        st.session_state["teacher_label_examples"] = [example for _, example in examples[:12]]
    st.success(t("Teacher review confirmed"))
    distributions, note = question_mix(reviewed)
    for (title, bins), level in zip(distributions, ("Bloom level", "Assessment objective")):
        st.subheader(t(title))
        st.altair_chart(question_counts(bins, level), theme=None, width="stretch")
    if note == WARNING:
        st.warning(t(note))
    elif note:
        st.info(t(note))
    st.download_button(
        t("Download PDF report"), create_question_labels_pdf(reviewed),
        "Question_Labelling_Report.pdf", "application/pdf", icon=":material/download:", on_click="ignore",
    )
