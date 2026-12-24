# EchoSign 🤟

Real-time Arabic Sign Language (ArSL) recognition from a webcam. EchoSign detects each sign and shows it as Arabic text with its English label.

![EchoSign user interface](assets/UI.png)

## Features

- Live webcam recognition with hand and upper-body landmarks drawn on the video
- Automatic detection of where each sign starts and ends
- 502 classes: numbers, letters, words and phrases
- Confidence score and adjustable minimum threshold
- Pause and Clear controls

## How it works

```
Webcam → WebRTC → MediaPipe landmarks → Sign segmentation → Features (48 × 409) → Conv1D + BiLSTM → Arabic / English text
```

Video frames are sent from the browser to the Python server, where all processing runs.

**Model:** two Conv1D layers (128 filters), two bidirectional LSTM layers (96 and 48 units), a dense layer and a 502-class softmax.

**Dataset:** [KArSL: Arabic Sign Language Database](https://hamzah-luqman.github.io/KArSL)

## Tech stack

Python, Streamlit, streamlit-webrtc, PyAV, OpenCV, MediaPipe, TensorFlow / Keras, NumPy

## Getting started

```bash
git clone https://github.com/salmakandill/EchoSign.git
cd EchoSign
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

On Linux, also install the system libraries listed in `packages.txt`.

Create `.streamlit/secrets.toml` (the Translate page currently requires this file):

```toml
# Optional TURN relay for restrictive networks
TURN_USERNAME = "your-username"
TURN_CREDENTIAL = "your-credential"
```

If you don't use a TURN server, replace those two lines with `placeholder = "1"`. Do not commit this file.

Run the app:

```bash
streamlit run app.py
```

Then open http://localhost:8501.

OR at : https://echo-sign.streamlit.app/

## Usage

1. Select **Try It Now**.
2. Press **Start** and allow camera access.
3. Keep your shoulders and hands visible, then perform one sign.
4. Lower your hands and wait for the result.

## Project structure

```
EchoSign/
├── app.py            
├── engine.py       
├── ui.py             
├── style.css         
├── views/            
├── model/            
├── assets/         
├── requirements.txt
└── packages.txt
```

## Limitations

- Recognizes isolated signs, not continuous sentences
- Shows only the latest accepted sign
- Translations may be wrong; do not rely on them for medical, legal or emergency communication

## Contact

[GitHub](https://github.com/salmakandill) · [LinkedIn](https://www.linkedin.com/in/salmakandill/)
