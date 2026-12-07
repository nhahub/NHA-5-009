# EchoSign Live Webcam (Streamlit + WebRTC)

This app performs live webcam sign classification with the trained EchoSign CNN-BiLSTM model. It reuses the notebook's MediaPipe Tasks landmarks, normalization, feature construction, selected feature columns, and class ordering. It does **not** retrain the model.

## 1. Required files

Put these files in the same folder as `app.py`:

```text
EchoSign-Live/
├── app.py
├── requirements.txt
├── final_model.keras
├── feat_stats.npz
├── classes.json
├── pose_landmarker_lite.task
└── hand_landmarker.task
```

The notebook writes the model and stats under `results_signer_independent_v2` and writes `classes.json` separately. Copy the matching files from the **same training run**. The two `.task` files are the MediaPipe assets downloaded in notebook cell 2. If they are not on your computer, download the official files using the commands below.

```powershell
Invoke-WebRequest -Uri "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task" -OutFile "pose_landmarker_lite.task"
Invoke-WebRequest -Uri "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task" -OutFile "hand_landmarker.task"
```

The app checks that `feat_stats.npz`, model input dimensions, and class count match. In this notebook, the selected feature count is calculated from `USE_FACE=False`; the app derives it from the exact feature-selection logic rather than hardcoding it.

## 2. Run locally on Windows (recommended first)

Use **64-bit Python 3.10** for the least compatibility risk with this pinned stack. Open PowerShell inside the folder:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

Open `http://localhost:8501` in Chrome or Edge and allow camera access. If PowerShell blocks activation, run:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## 3. Live behavior and limitations

- The webcam stream is processed frame-by-frame by MediaPipe Tasks.
- The app keeps a rolling window of the latest 48 frames and predicts periodically.
- The current label and confidence are drawn on the live video; the Top-5 panel refreshes twice per second.
- Keep shoulders, upper body, and both hands visible with good lighting.
- The model was trained on complete sign-video sequences sampled to 48 frames. A rolling webcam window is a real-time approximation; test actual signs and adjust capture cadence/window duration if predictions are unstable.
- This is **isolated sign classification**, not continuous sentence translation or grammar reconstruction. It predicts a class from the current motion window; it does not automatically detect word boundaries or combine signs into a sentence.

## 4. Public deployment (after local test passes)

A public deployment must serve the app over HTTPS and allow WebRTC traffic. Add the same model/task assets to the host (use its large-file storage/Git LFS if needed). A public STUN server is configured, but some networks require TURN credentials or block peer-to-peer traffic. Test the public URL from a second device and a different network. Keep the local laptop version ready as the fallback for the presentation.

Do not commit private datasets or unrelated training files. The app only needs the five inference assets listed above.
