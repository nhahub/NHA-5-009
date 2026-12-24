from ui import asset_uri, footer, html, icon, nav


def render():
    about_img = asset_uri("about")
    nav("")
    html('<a class="back" href="?page=home" target="_self">← Back to Home</a>')
    html(f"""
    <div style="text-align:center;margin-top:20px">
    <span class="badge">● About EchoSign</span>
    </div>

    <div class="about-h">
    Breaking the silence between<br>signers and speakers.
    </div>

    <p class="sub" style="max-width:560px;margin:0 auto 40px">
    EchoSign is an AI-powered web app that
    translates Arabic Sign Language into Arabic text in real time, right from your browser.
    </p>

    <div class="grid" style="grid-template-columns:1.2fr 1fr;gap:40px;align-items:center">
      <div class="legal" style="display:block">
      
      <h3>Our mission</h3>
        <p>Across the Arab world, millions of deaf and hard-of-hearing individuals rely on Arabic Sign
        Language (ArSL) every day, yet most digital tools and public services still assume spoken or
        written Arabic alone.</p>
        <p>EchoSign exists to bridge that gap without friction—turning any standard webcam into an
        instant, privacy-first translator so signers and speakers can connect naturally in classrooms,
        clinics, and workplaces.
        </p>
        </div>

      <div class="card about-image" style="text-align:center;padding:20px;overflow:hidden">
        <img 
            src="{about_img}"
            alt="EchoSign Arabic Sign Language Recognition"
            style="
                width:100%;
                height:320px;
                object-fit:cover;
                border-radius:14px;
                display:block;
            "
        >
      </div>
    </div>
    <h2 class="sec" style="text-align:left;font-size:18px;margin-top:50px">What EchoSign does</h2>
    <div class="grid g3">

        <div class="card"><div class="ico">{icon('bolt','⚡')}</div>
        <h4>Real-time recognition</h4>
        <p>Continuous hand and pose tracking interprets Arabic Sign Language gestures as you sign with minimal latency.</p></div>
      
      <div class="card"><div class="ico">{icon('text','🔤')}</div>
      <h4>Arabic RTL and English output</h4>
        <p>Displays crisp right-to-left Arabic text alongside English translations and optional spoken audio playback.</p></div>
      
      <div class="card"><div class="ico">{icon('globe','🌐')}</div><h4>Works in any browser</h4>
        <p>No downloads, plugins, or specialized gloves required—open EchoSign on desktop or mobile and start signing.</p></div>
    </div>
    
    <h2 class="sec" style="text-align:left;font-size:18px;margin-top:50px">How it works under the hood</h2>
    <div class="grid g4">
      <div class="card"><div class="ico">{icon('camera','🎥')}</div><h4>Camera</h4><p>Captures live webcam frames locally in your browser after permission.</p></div>
      <div class="card"><div class="ico">{icon('hand','✋')}</div><h4>Hand &amp; pose landmarks</h4><p>MediaPipe extracts 3D hand and upper-body keypoints per frame.</p></div>
      <div class="card"><div class="ico">{icon('brain','🧠')}</div><h4>Deep learning model</h4><p>Sequence neural network classifies temporal sign trajectories.</p></div>
      <div class="card"><div class="ico">{icon('chat','💬')}</div><h4>Arabic text</h4><p>Streams formatted Arabic RTL and English text to the screen.</p></div>
    </div>""")
    footer()