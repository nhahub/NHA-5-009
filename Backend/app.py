"""EchoSign - live KArSL-502 sign recognition from the webcam (Streamlit).

Same pipeline as the notebook (MediaPipe pose+hands -> normalize -> 48 frames
-> features -> CNN + BiLSTM). A sign is cut from the live stream: it starts when
hands appear and ends when they leave the frame.
"""
import collections
import json
import os
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
import streamlit as st
from streamlit_webrtc import VideoProcessorBase, WebRtcMode, webrtc_streamer
import av

# ----------------------------------------------------------------- config
MODEL_DIR = os.path.join(os.path.dirname(__file__), "model")
MODEL_PATH = os.path.join(MODEL_DIR, "final_model.keras")
STATS_PATH = os.path.join(MODEL_DIR, "feat_stats.npz")
CLASSES_PATH = os.path.join(MODEL_DIR, "classes.json")
POSE_TASK = os.path.join(MODEL_DIR, "pose_landmarker_lite.task")
HAND_TASK = os.path.join(MODEL_DIR, "hand_landmarker.task")
TASK_URLS = {
    POSE_TASK: "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
    HAND_TASK: "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
}

# must match the notebook (sections 2, 3, 7)
T = 48
SAMPLE_N = 48
MAX_SIDE = 640
POSE_CONF, HAND_CONF, MAX_GAP = 0.5, 0.3, 6
USE_FACE = False

# live segmentation (tune these)
SIGN_FRAMES = T       # a sign is cut after exactly this many frames (the training length)
PRE_FRAMES = 4        # frames kept from before the hands appeared (count toward SIGN_FRAMES)
START_FRAMES = 3      # consecutive frames with hands to start a sign
END_SEC = 1.0         # hands gone this long before SIGN_FRAMES -> short sign, cut early
MIN_SIGN_SEC = 0.4    # shorter than this = noise
COOLDOWN_SEC = 1.0    # pause after each sign so the user can lower their hands

N_POSE, N_HAND = 33, 21
N_PTS = N_POSE + 2 * N_HAND
POSE_SL = slice(0, N_POSE)
L_SL = slice(N_POSE, N_POSE + N_HAND)
R_SL = slice(N_POSE + N_HAND, N_PTS)
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12
LEFT_WRIST, RIGHT_WRIST = 15, 16
HAND_MIDDLE_MCP = 9
N_BODY_PTS = 17
KEEP_IDX = list(range(N_BODY_PTS)) + list(range(N_POSE, N_PTS))
HL = slice(N_BODY_PTS, N_BODY_PTS + N_HAND)
HR = slice(N_BODY_PTS + N_HAND, N_BODY_PTS + 2 * N_HAND)

N_POINT_COLS = N_BODY_PTS * 2 + 2 * N_HAND * 3
VELOCITY_START = N_POINT_COLS + 2 * N_HAND * 3
F_FULL = N_POINT_COLS + 2 * N_HAND * 3 + N_POINT_COLS + 3
FACE_COLS = set(range(2, 22)) | set(range(VELOCITY_START + 2, VELOCITY_START + 22))
FEAT_COLS = np.array([c for c in range(F_FULL) if USE_FACE or c not in FACE_COLS])
F = len(FEAT_COLS)


# ------------------------------------------------------- feature functions
def real_frames(pos):
    return np.abs(pos).sum((1, 2)) > 1e-6


def flatten_points(points):
    n = points.shape[0]
    return np.concatenate([points[:, :N_BODY_PTS, :2].reshape(n, -1),
                           points[:, N_BODY_PTS:, :].reshape(n, -1)], 1)


def hand_local_features(pos, valid, hand_slice):
    hand, hand_valid = pos[:, hand_slice, :], valid[:, hand_slice]
    rel = hand - hand[:, :1, :]
    size = np.linalg.norm(rel[:, HAND_MIDDLE_MCP, :2], axis=1)
    size = np.where(size > 1e-3, size, 1.0)
    rel = rel / size[:, None, None]
    rel = rel * hand_valid[..., None] * hand_valid[:, :1, None]
    return rel.reshape(len(pos), -1)


def build_features(pos, mask):
    valid = np.abs(pos).sum(-1) > 1e-6
    velocity = np.zeros_like(pos)
    both_valid = valid[1:] & valid[:-1]
    velocity[1:] = (pos[1:] - pos[:-1]) * both_valid[..., None]
    return np.concatenate([flatten_points(pos),
                           hand_local_features(pos, valid, HL),
                           hand_local_features(pos, valid, HR),
                           flatten_points(velocity),
                           mask.astype(np.float32)], 1).astype(np.float32)


# --------------------------------------------------------- MediaPipe
def ensure_task_files():
    os.makedirs(MODEL_DIR, exist_ok=True)
    for path, url in TASK_URLS.items():
        if not os.path.exists(path):
            urllib.request.urlretrieve(url, path)


def make_detectors():
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision
    pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=POSE_TASK),
        running_mode=vision.RunningMode.VIDEO, min_pose_detection_confidence=POSE_CONF))
    hands = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=HAND_TASK),
        running_mode=vision.RunningMode.VIDEO, num_hands=2,
        min_hand_detection_confidence=HAND_CONF, min_hand_presence_confidence=HAND_CONF))
    return pose, hands


def to_mp_image(frame_bgr):
    import mediapipe as mp
    rgb = np.ascontiguousarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    return mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)


def fill_gaps(pos, found, sl, max_gap, hold_edges=False):
    idx = np.where(found)[0]
    if len(idx) == 0:
        return
    for a, b in zip(idx[:-1], idx[1:]):
        gap = b - a - 1
        if 0 < gap <= max_gap:
            w = ((np.arange(a + 1, b) - a) / (b - a))[:, None, None].astype(np.float32)
            pos[a + 1:b, sl] = pos[a, sl] * (1 - w) + pos[b, sl] * w
    if hold_edges:
        pos[:idx[0], sl] = pos[idx[0], sl]
        pos[idx[-1] + 1:, sl] = pos[idx[-1], sl]


def assign_hands(hands, left_wrist, right_wrist):
    def dist(hand, wrist):
        return float(np.linalg.norm(hand[0, :2] - wrist))
    if len(hands) == 1:
        return {int(np.argmin([dist(hands[0], left_wrist), dist(hands[0], right_wrist)])): hands[0]}
    first, second = hands[:2]
    straight = dist(first, left_wrist) + dist(second, right_wrist)
    crossed = dist(first, right_wrist) + dist(second, left_wrist)
    return {0: first, 1: second} if straight <= crossed else {0: second, 1: first}


def normalize(pos, pose_found):
    left, right = pos[:, LEFT_SHOULDER, :2], pos[:, RIGHT_SHOULDER, :2]
    width = np.linalg.norm(left - right, axis=1)
    good = pose_found & (width > 1e-3)
    if not good.any():
        return None
    center = np.zeros(3, np.float32)
    center[:2] = np.median(((left + right) / 2)[good], axis=0)
    scale = float(np.median(width[good]))
    valid = np.abs(pos).sum(-1) > 1e-6
    out = (pos - center) / scale
    out[~valid] = 0
    return out.astype(np.float32)


def pad_to_T(pos, mask):
    pad = T - len(pos)
    if pad > 0:
        pos = np.concatenate([pos, np.zeros((pad,) + pos.shape[1:], dtype=pos.dtype)])
        mask = np.concatenate([mask, np.zeros((pad, mask.shape[1]), dtype=bool)])
    return pos, mask


def records_to_model_input(records, mean, std):
    """records: list of {"pose": (33,3)|None, "hands": [(21,3), ...]} for one sign.
    Mirrors process_video() + prepare() from the notebook. Returns (1,T,F) or None."""
    n = len(records)
    keep = np.linspace(0, n - 1, min(SAMPLE_N, n)).astype(int)
    recs = [records[i] for i in keep]
    m = len(recs)

    pos = np.zeros((m, N_PTS, 3), np.float32)
    pose_found = np.zeros(m, bool)
    for t, r in enumerate(recs):
        if r["pose"] is not None:
            pos[t, :N_POSE] = r["pose"]
            pose_found[t] = True
    if not pose_found.any():
        return None
    fill_gaps(pos, pose_found, POSE_SL, max_gap=10**9, hold_edges=True)

    hand_found = np.zeros((m, 2), bool)
    for t, r in enumerate(recs):
        if not r["hands"]:
            continue
        for slot, hand in assign_hands(r["hands"], pos[t, LEFT_WRIST, :2], pos[t, RIGHT_WRIST, :2]).items():
            pos[t, L_SL if slot == 0 else R_SL] = hand
            hand_found[t, slot] = True
    if not hand_found.any():
        return None
    fill_gaps(pos, hand_found[:, 0], L_SL, MAX_GAP)
    fill_gaps(pos, hand_found[:, 1], R_SL, MAX_GAP)

    pos = normalize(pos, pose_found)
    if pos is None:
        return None
    mask = np.concatenate([pose_found[:, None], hand_found], 1)
    pos, mask = pad_to_T(pos, mask)
    pos = pos[:, KEEP_IDX].astype(np.float32)

    real = real_frames(pos)
    feats = ((build_features(pos, mask)[:, FEAT_COLS] - mean) / std)[real]
    feats[np.abs(feats).sum(1) == 0] = 1e-6
    out = np.zeros((T, F), np.float32)
    out[:len(feats)] = feats
    return out[None]


# ------------------------------------------------- cutting signs from a stream
class SignSegmenter:
    """idle -> recording -> cooldown -> idle.

    A sign is cut after SIGN_FRAMES frames (same length the model was trained on),
    or earlier if the hands leave the frame for END_SEC."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.state = "idle"
        self.preroll = collections.deque(maxlen=PRE_FRAMES)
        self.run = 0
        self.seq = []
        self.last_hand = 0.0
        self.cooldown_until = 0.0

    @property
    def progress(self):
        return len(self.seq)

    def _finish(self, now):
        seq = self.seq
        while len(seq) > 1 and not seq[-1][1]:
            seq = seq[:-1]
        hand_times = [i[2] for i in seq if i[1]]
        self.reset()
        self.state, self.cooldown_until = "cooldown", now + COOLDOWN_SEC
        if len(hand_times) < 2 or hand_times[-1] - hand_times[0] < MIN_SIGN_SEC:
            return None
        return [i[0] for i in seq]

    def push(self, rec, has_hands, now):
        item = (rec, has_hands, now)
        if self.state == "cooldown":
            if now >= self.cooldown_until:
                self.reset()
            return None

        if self.state == "idle":
            self.preroll.append(item)
            self.run = self.run + 1 if has_hands else 0
            if self.run >= START_FRAMES:
                self.seq = list(self.preroll)
                self.state, self.last_hand = "recording", now
            return None

        self.seq.append(item)
        if has_hands:
            self.last_hand = now
        if len(self.seq) >= SIGN_FRAMES or now - self.last_hand >= END_SEC:
            return self._finish(now)
        return None


# ------------------------------------------------------------------ model
@st.cache_resource(show_spinner="Loading model...")
def load_assets():
    import tensorflow as tf
    from tensorflow.keras import layers

    @tf.keras.utils.register_keras_serializable()
    class FrameMask(layers.Layer):
        def call(self, x):
            return tf.reduce_any(tf.not_equal(x, 0.0), axis=-1)

        def compute_output_shape(self, input_shape):
            return input_shape[:-1]

    ensure_task_files()
    model = tf.keras.models.load_model(MODEL_PATH, custom_objects={"FrameMask": FrameMask})
    stats = np.load(STATS_PATH)
    mean, std = stats["mean"], stats["std"]
    assert len(mean) == F, f"feat_stats has {len(mean)} features, app expects {F}"
    with open(CLASSES_PATH, encoding="utf-8") as f:
        raw = json.load(f)
    classes = [c if isinstance(c, dict) else {"id": c, "ar": c, "en": c} for c in raw]
    return model, mean, std, classes


def label(c):
    return c["ar"]


# --------------------------------------------------------- webcam processor
HAND_DRAW = (0, 220, 0)      # hands
FACE_DRAW = (255, 200, 0)    # face points (pose 0-10)
BODY_DRAW = (0, 140, 255)    # shoulders, elbows, wrists
POSE_LINE_COLOR = (200, 200, 200)
POSE_LINES = [(0, 1), (1, 2), (2, 3), (3, 7), (0, 4), (4, 5), (5, 6), (6, 8), (9, 10),
              (11, 12), (11, 13), (13, 15), (12, 14), (14, 16)]
HAND_LINES = [(0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10),
              (10, 11), (11, 12), (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (17, 18),
              (18, 19), (19, 20), (0, 17)]


class SignProcessor(VideoProcessorBase):
    def __init__(self, model, mean, std):
        self.model, self.mean, self.std = model, mean, std
        self.pose_det, self.hand_det = make_detectors()
        self.seg = SignSegmenter()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.lock = threading.Lock()
        self.results = collections.deque()
        self.busy = False
        self.last_ts = 0

    @property
    def status(self):
        return "thinking" if self.busy else self.seg.state

    @property
    def progress(self):
        return self.seg.progress

    def pop_results(self):
        with self.lock:
            out = list(self.results)
            self.results.clear()
        return out

    def _timestamp(self):
        ts = max(int(time.monotonic() * 1000), self.last_ts + 1)
        self.last_ts = ts
        return ts

    def _infer(self, records):
        try:
            x = records_to_model_input(records, self.mean, self.std)
            if x is None:
                return
            prob = np.asarray(self.model(x, training=False))[0]
            top = np.argsort(prob)[::-1][:5]
            with self.lock:
                self.results.append([(int(i), float(prob[i])) for i in top])
        finally:
            self.busy = False

    def recv(self, frame):
        img = frame.to_ndarray(format="bgr24")
        h, w = img.shape[:2]
        scale = MAX_SIDE / max(h, w)
        if scale < 1:
            img = cv2.resize(img, (int(w * scale), int(h * scale)), interpolation=cv2.INTER_AREA)
            h, w = img.shape[:2]
        aspect = w / h

        mp_img = to_mp_image(img)
        ts = self._timestamp()
        pose_res = self.pose_det.detect_for_video(mp_img, ts)
        hand_res = self.hand_det.detect_for_video(mp_img, ts)

        rec = {
            "pose": (np.array([[p.x * aspect, p.y, p.z] for p in pose_res.pose_landmarks[0]], np.float32)
                     if pose_res.pose_landmarks else None),
            "hands": [np.array([[p.x * aspect, p.y, p.z] for p in lm], np.float32)
                      for lm in hand_res.hand_landmarks],
        }
        has_hands = bool(rec["hands"])

        records = self.seg.push(rec, has_hands, time.monotonic())
        if records is not None and not self.busy:
            self.busy = True
            self.executor.submit(self._infer, records)

        if pose_res.pose_landmarks:
            pl = pose_res.pose_landmarks[0]
            xy = [(int(p.x * w), int(p.y * h)) for p in pl[:N_BODY_PTS]]
            for a, b in POSE_LINES:
                cv2.line(img, xy[a], xy[b], POSE_LINE_COLOR, 2)
            for i, pt in enumerate(xy):
                face = i <= 10
                cv2.circle(img, pt, 3 if face else 6, FACE_DRAW if face else BODY_DRAW, -1)
        for lm in hand_res.hand_landmarks:
            pts = [(int(p.x * w), int(p.y * h)) for p in lm]
            for a, b in HAND_LINES:
                cv2.line(img, pts[a], pts[b], POSE_LINE_COLOR, 1)
            for pt in pts:
                cv2.circle(img, pt, 3, HAND_DRAW, -1)
        img = cv2.flip(img, 1)  # mirror only what the user sees
        if self.seg.state == "recording":
            cv2.rectangle(img, (0, 0), (w - 1, h - 1), (0, 0, 255), 6)
        return av.VideoFrame.from_ndarray(img, format="bgr24")


# ----------------------------------------------------------------- the UI
STATUS_TEXT = {
    "idle": ("info", "Ready - raise your hands to start signing"),
    "recording": ("warning", "🔴 Recording sign... {n} / {total} frames"),
    "thinking": ("info", "⏳ Translating..."),
    "cooldown": ("info", "⏸ Lower your hands before the next sign"),
}

st.set_page_config(page_title="EchoSign", page_icon="🤟", layout="centered")
st.title("🤟 EchoSign")
st.caption("Start the camera and perform a sign - the translation appears when the recording ends")

missing = [p for p in (MODEL_PATH, STATS_PATH, CLASSES_PATH) if not os.path.exists(p)]
if missing:
    st.error("Missing files in the model/ folder: " + ", ".join(os.path.basename(p) for p in missing))
    st.stop()

model, mean, std, classes = load_assets()

threshold = st.slider("Minimum confidence to add the word to the sentence", 0.0, 1.0, 0.5, 0.05)
if "history" not in st.session_state:
    st.session_state.history = []
    st.session_state.last = None

ctx = webrtc_streamer(
    key="echosign",
    mode=WebRtcMode.SENDRECV,
    video_processor_factory=lambda: SignProcessor(model, mean, std),
    media_stream_constraints={"video": {"width": {"ideal": 640}, "height": {"ideal": 480}}, "audio": False},
    rtc_configuration={"iceServers": [{"urls": ["stun:stun.l.google.com:19302"]}]},
    async_processing=True,
)

status_ph = st.empty()
last_ph = st.empty()
st.subheader("Translated sentence")
history_ph = st.empty()
if st.button("Clear sentence"):
    st.session_state.history, st.session_state.last = [], None


def render():
    history_ph.markdown("### " + (" ".join(st.session_state.history) or "—"))
    last = st.session_state.last
    if last:
        with last_ph.container():
            top_i, top_p = last[0]
            (st.success if top_p >= threshold else st.warning)(
                f"Last sign: **{label(classes[top_i])}** ({top_p * 100:.0f}%)"
                + ("" if top_p >= threshold else " - low confidence, not added to the sentence"))
            for i, p in last:
                st.progress(p, text=f"{label(classes[i])} — {p * 100:.0f}%")
    else:
        last_ph.empty()


render()
while ctx.state.playing:
    proc = ctx.video_processor
    if proc:
        kind, text = STATUS_TEXT[proc.status]
        getattr(status_ph, kind)(text.format(n=proc.progress, total=SIGN_FRAMES))
        new = proc.pop_results()
        for top in new:
            st.session_state.last = top
            if top[0][1] >= threshold:
                st.session_state.history.append(label(classes[top[0][0]]))
        if new:
            render()
    time.sleep(0.15)
status_ph.empty()
