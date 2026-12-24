from ui import legal_page


def render():
    legal_page("Privacy Policy", "How EchoSign handles your camera and your data.", [
        ("Overview", "EchoSign is built with a privacy-first architecture. Our goal is to translate Arabic Sign Language to Arabic and English text in real time without collecting personal profiles, storing video feeds, or tracking your activity across the web."),
        ("Camera access", "The camera is used only while you are on the Translate page and only after you explicitly allow access in your browser prompt. You can stop the camera at any time by clicking the Stop button on the Translate page or by revoking camera permissions in your browser settings."),
        ("What we process", "Video frames from your webcam are processed in real time to detect hand and pose landmarks and produce a sign language translation."),
        ("What we don't collect", "We do not require or create user accounts, and we do not store videos, still images, biometric templates, or translation history. Once you close or clear your session, translated text is gone."),
        ("Third-party services", "EchoSign relies only on essential web hosting infrastructure and the AI inference server that runs the sign-recognition model. We do not embed advertising networks, behavioral analytics, or cross-site trackers."),
        ("Cookies &amp; local storage", "Browser local storage is used strictly to remember your interface preferences, such as your selected language (English or Arabic) and theme mode. No tracking cookies are set."),
        ("Children's privacy", "Because EchoSign does not create accounts or retain personal data, we do not knowingly collect personal information from children. Parents and educators can use EchoSign with confidence in learning environments."),
        ("Changes to this policy", "We may update this Privacy Policy as EchoSign evolves. Any changes will be posted on this page with an updated revision date at the top."),
        ("Contact", 'If you have questions about this Privacy Policy or how EchoSign processes data, please email us at <a href="mailto:s.o.kandill@gmail.com">s.o.kandill@gmail.com</a>.'),
    ], note_after=3, note_text="Frames are processed transiently in memory and are not stored or recorded on disk or in any database.")
