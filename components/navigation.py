from html import escape
from base64 import b64encode
from functools import lru_cache
from pathlib import Path

import streamlit as st
from utils.translations import t, LANGUAGES, current_lang
import json

PAGES = {}   # filled by app.py: key -> st.Page

MENU_KEYS = ["home", "about", "how", "guide", "rules", "stat_tests",
             "data_format", "samples", "methodology", "contact", "feedback"]

ASSETS = Path(__file__).resolve().parent.parent / "assets"


@lru_cache(maxsize=1)
def tibetan_font_style():
    data = b64encode((ASSETS / "tibetan.woff2").read_bytes()).decode("ascii")
    return ("<style>@font-face{font-family:'IA Tibetan';font-display:swap;font-weight:100 900;"
            "unicode-range:U+0F00-0FFF;src:url(data:font/woff2;base64," + data + ") format('woff2')}"
            "[data-testid=stPopoverBody] button p{font-family:system-ui,'IA Tibetan',sans-serif}</style>")


def go(key):
    st.switch_page(PAGES[key])


def _select_language(code):
    st.session_state["lang"] = code


def header(portal=False):
    st.html(ASSETS / "theme.css")
    st.html(tibetan_font_style())
    st.html(ASSETS / "header.css")
    script = (ASSETS / "native_locale.js").read_text().replace("__LANGUAGE__", json.dumps(current_lang()))
    st.html("<script>" + script + "</script>", unsafe_allow_javascript=True)
    
    artwork = ASSETS.parent / "static"
    with st.container(key="valley_art"):
        st.image(str(artwork / "valley.jpg"), width="stretch")
    with st.container(key="school_header"):
        with st.container(key="classroom_art"):
            st.image(str(artwork / "classroom.jpg"), width="stretch")
        with st.container(key="header_tools", horizontal=True, gap="xsmall", horizontal_alignment="right", vertical_alignment="center"):
            st.page_link(PAGES["portal"], label=t("home"), icon=":material/home:", width="content")
            with st.popover(t("language"), icon=":material/language:"):
                for code, name in LANGUAGES.items():
                    active = code == st.session_state.get("lang", "en")
                    st.button(t(name), key=f"language_{code}", width="stretch",
                              icon=":material/check:" if active else None,
                              on_click=_select_language, args=(code,))
            with st.popover(t("menu"), icon=":material/menu:"):
                from components.workspace import workspace_links
                workspace_links()
                st.divider()
                for key in ("question_labelling", "question_guide"):
                    page = PAGES[key]
                    st.page_link(page, label=page.title)
                st.divider()
                for k in MENU_KEYS:
                    if k != "home" and k in PAGES:
                        st.page_link(PAGES[k], label=t(k))
        header_text(t("Assessment workspace") if portal else t("app_title"), t("subtitle"))


def header_text(title, subtitle):
    """Use the same title/subtitle order and language-aware layout in both tools."""
    lang = "dz" if current_lang() == "dz" else "en"
    st.markdown(
        f'<div class="ia-heading-group" lang="{lang}">'
        f'<p class="ia-title" lang="{lang}">{escape(title)}</p>'
        f'<p class="ia-sub">{escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )
