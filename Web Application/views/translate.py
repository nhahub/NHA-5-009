import os
import time
from html import escape as esc

import streamlit as st

import engine as E
from ui import footer, html, nav


def render():
    nav("translate")
    html('<div class="tt">Sign → Text Translator</div>'
        '<div class="ts">Real-time Arabic Sign Language (ArSL) ' \
        'recognition with instant Arabic RTL and English output.</div>')

    ss = st.session_state
    ss.setdefault("history", [])      
    ss.setdefault("last", None)     
    ss.setdefault("paused", False)
    ss.setdefault("threshold", 0.5)

    left, right = st.columns([2, 1], gap="large")

    with right:
        panel = st.empty()
        html('<div style="height: 20px;"></div>')
        b1, b2 = st.columns(2, gap="small")
        if b1.button("▶ Resume" if ss.paused else "⏸ Pause", use_container_width=True):
            ss.paused = not ss.paused
        if b2.button("🗑 Clear", use_container_width=True):
            ss.history, ss.last = [], None
        st.slider("Minimum confidence to add a word", 0.0, 1.0, step=0.05, key="threshold")
        st.caption("Use the camera's Stop button to turn the camera off.")

    def draw_panel(kind="off", n=0):
        if ss.paused and kind != "off":
            kind = "paused"
        text, active = {
            "off": ("Camera is off", False),
            "paused": ("Paused", False),
            "idle": ("Ready - raise your hands to start signing", False),
            "recording": (f"● Recording sign... {n} / {E.SIGN_FRAMES} frames", True),
            "thinking": ("● Translating gestures...", True),
            "cooldown": ("Lower your hands before the next sign", False),
        }[kind]
        ar = esc(" ".join(a for a, _ in ss.history)) or "…"
        en = esc(" ".join(e for _, e in ss.history if e))
        note = ""
        if ss.last:
            word, prob, ok = ss.last
            note = (f"Last sign: {esc(word)} ({prob * 100:.0f}%)"
                    + ("" if ok else " - low confidence, not added"))
        with panel.container():
            html(f"""<div class="panel"><b style="font-size:14px">Translation</b>
            <div class="out ar">{ar}</div>
            <div class="en">{en}</div>
            <div class="en" style="font-size:12px;margin-top:10px">{note}</div>
            <div class="{'pill' if active else 'pill idle'}">{text}</div></div>""")

    with left:
        needed = (E.MODEL_PATH, E.STATS_PATH, E.CLASSES_PATH)
        missing = [os.path.basename(p) for p in needed if not os.path.exists(p)]
        if missing:
            st.error("Missing files in the model/ folder: " + ", ".join(missing))
            draw_panel("off")
        else:
            try:
                from streamlit_webrtc import WebRtcMode, webrtc_streamer
            except ImportError:
                st.warning("Install `streamlit-webrtc`: `pip install streamlit-webrtc`")
                draw_panel("off")
            else:
                model, mean, std, classes = E.load_assets()
                ice_servers = [
                    {"urls": ["stun:stun.l.google.com:19302"]},
                    {"urls": ["stun:stun1.l.google.com:19302"]},
                ]
                if "TURN_USERNAME" in st.secrets and "TURN_CREDENTIAL" in st.secrets:
                    ice_servers.append({
                        "urls": [
                            "turn:a.relay.metered.ca:80",
                            "turn:a.relay.metered.ca:443",
                            "turn:a.relay.metered.ca:443?transport=tcp",
                        ],
                        "username": st.secrets["TURN_USERNAME"],
                        "credential": st.secrets["TURN_CREDENTIAL"],
                    })

                ctx = webrtc_streamer(
                    key="echosign",
                    mode=WebRtcMode.SENDRECV,
                    video_processor_factory=lambda: E.SignProcessor(model, mean, std),
                    media_stream_constraints={"video": {"width": {"ideal": 640}, "height": {"ideal": 480}},
                                            "audio": False},
                    rtc_configuration={"iceServers": ice_servers},
                    async_processing=True,
                )
                draw_panel("idle" if ctx.state.playing else "off")
                shown = None
                while ctx.state.playing:
                    proc = ctx.video_processor
                    if proc:
                        proc.paused = ss.paused
                        for top in proc.pop_results():
                            i, p = top[0]
                            ok = p >= ss.threshold
                            ss.last = (E.label(classes[i]), p, ok)
                            if ok:
                                ss.history = [(E.label(classes[i]), E.label_en(classes[i]))]
                        state = (proc.status, proc.progress, len(ss.history), ss.last)
                        if state != shown:
                            draw_panel(proc.status, proc.progress)
                            shown = state
                    time.sleep(0.15)
                draw_panel("off")
    footer()