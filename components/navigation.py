from html import escape
from base64 import b64encode
from functools import lru_cache
from pathlib import Path

import streamlit as st
from utils.translations import t, LANGUAGES, current_lang
import json

PAGES = {}   # filled by app.py: key -> st.Page

ITEM_TYPES = ("mcq", "true_false", "fill_blank", "matching", "written")
DIFFICULTY_GUIDES = ("guide", "rules", "data_format", "samples", "methodology")
MENU_SECTIONS = {
    "home": ("Item analysis", ("question_labelling", "item_statistics", "statistics"), ("how",)),
    "question_labelling": ("Question labelling", ("question_labelling", "question_guide"), ()),
    "question_guide": ("Question labelling", ("question_labelling", "question_guide"), ()),
    "item_statistics": ("Item analysis", ("item_statistics", *ITEM_TYPES), DIFFICULTY_GUIDES),
    "statistics": ("Test Distribution", ("statistics",), ("stat_tests", "data_format")),
    "stat_tests": ("Test Distribution", ("statistics",), ("stat_tests", "data_format")),
}


def menu_links(keys):
    for key in keys:
        page = PAGES[key]
        st.page_link(page, label=page.title)


def menu_footer():
    st.divider()
    menu_links(("feedback", "about", "contact"))


def item_menu(page_key):
    from components.workspace import workspace_links

    workspace_links()
    if page_key in ITEM_TYPES:
        section = ("Item analysis", (page_key, "item_statistics"), DIFFICULTY_GUIDES)
    elif page_key in DIFFICULTY_GUIDES:
        section = MENU_SECTIONS["item_statistics"]
    elif page_key == "how":
        section = MENU_SECTIONS["home"]
    else:
        section = MENU_SECTIONS.get(page_key)
    if section:
        label, actions, guides = section
        st.divider()
        st.caption(t(label))
        menu_links(actions)
        if guides:
            st.divider()
            menu_links(guides)
    menu_footer()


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


def header(page_key):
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
                with st.container(key="workspace_menu", gap="xsmall"):
                    item_menu(page_key)
        header_text(t("Assessment workspace") if page_key == "portal" else t("app_title"), t("subtitle"))



def header_text(title, subtitle):
    """Use the same title/subtitle order and language-aware layout in both tools."""
    lang = "dz" if current_lang() == "dz" else "en"
    st.markdown(
        f'<div class="ia-heading-group" lang="{lang}">'
        f'<p class="ia-title" lang="{lang}">{escape(title)}</p>'
        f'<p class="ia-sub">{escape(subtitle)}</p></div>',
        unsafe_allow_html=True,
    )
