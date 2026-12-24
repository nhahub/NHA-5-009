import base64
import functools
import os

import streamlit as st

BASE_DIR = os.path.dirname(__file__)
ASSETS = os.path.join(BASE_DIR, "assets")
CSS_PATH = os.path.join(BASE_DIR, "style.css")

_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".gif": "image/gif",
}


@functools.lru_cache(maxsize=None)
def asset_uri(stem):
    for ext, mime in _MIME.items():
        path = os.path.join(ASSETS, stem + ext)
        if os.path.exists(path):
            with open(path, "rb") as f:
                return f"data:{mime};base64," + base64.b64encode(f.read()).decode()
    return None


def logo_html():
    uri = asset_uri("logo")
    return f'<img src="{uri}" style="height:26px;width:auto;display:block">'


def icon(name, emoji):
    uri = asset_uri("icons/" + name)
    return f'<img class="icoimg" src="{uri}" alt="">' if uri else emoji


SOCIAL = [
    ("github", "GitHub", "https://github.com/salmakandill/EchoSign"),
    ("x", "X", "https://x.com/salomah_1"),
    ("linkedin", "LinkedIn", "https://www.linkedin.com/in/salmakandill/"),
]


def social_html():
    out = ""
    for name, label, url in SOCIAL:
        uri = asset_uri("icons/" + name)
        inner = f'<img class="soc" src="{uri}" alt="{label}">' if uri else label
        out += f'<a href="{url}" target="_blank" rel="noopener" title="{label}">{inner}</a>'
    return out


def hero_media():
    uri = asset_uri("hero")
    return f'<img class="hero" src="{uri}" alt="EchoSign live demo">'


def load_css():
    with open(CSS_PATH, "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


def setup():
    icon_path = os.path.join(ASSETS, "app_icon.png")  
    st.set_page_config(
        page_title="EchoSign",
        page_icon=icon_path if os.path.exists(icon_path) else "🤟",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    load_css()


def html(s: str):
    st.markdown("\n".join(l.strip() for l in s.splitlines()), unsafe_allow_html=True)


def nav(active: str):
    def cls(p):
        return "on" if p == active else ""

    html(f"""
    <div class="nav">
      <a class="brand" href="?page=home" target="_self">{logo_html()}</a>
      <div class="links">
        <a class="{cls('home')}" href="?page=home" target="_self">Home</a>
        <a href="mailto:s.o.kandill@gmail.com">Contact</a>
        <a class="btn" href="?page=translate" target="_self">Try It Now</a>
      </div>
    </div>""")


def footer():
    html(f"""
    <div class="foot">
      <a class="brand" href="?page=home" target="_self">{logo_html()}</a>
      <div class="fl">
        <a href="?page=about" target="_self">About</a>
        <a href="?page=privacy" target="_self">Privacy Policy</a>
        <a href="?page=terms" target="_self">Terms of Service</a>
        <a href="mailto:s.o.kandill@gmail.com">Contact</a>
      </div>
      <div class="fl">{social_html()}</div>
    </div>
    <div class="copy">© 2026 EchoSign. All rights reserved.</div>""")


def legal_page(title, subtitle, sections, note_after=None, note_text=""):
    nav("")
    html('<a class="back" href="?page=home" target="_self">← Back to Home</a>')
    html(
        f'<div class="page-title">{title}</div><div class="ts">{subtitle}<br>'
        f'<span style="color:#3b6cf6;font-size:12px">Last updated: December 2026</span></div>'
    )
    toc = "".join(f'<a href="#s{i}">{i}. {t}</a>' for i, (t, _) in enumerate(sections, 1))
    body = ""
    for i, (t, p) in enumerate(sections, 1):
        body += f'<h3 id="s{i}">{i}. {t}</h3><p>{p}</p>'
        if note_after == i:
            body += f'<div class="note">{note_text}</div>'
    html(f'<div class="legal"><div class="toc"><small>CONTENTS</small>{toc}</div><div>{body}</div></div>')
    footer()