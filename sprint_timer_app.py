import io
import os
import math
import tempfile
import time
from dataclasses import dataclass
from typing import List, Tuple, Optional

import cv2
import numpy as np
import pandas as pd
from PIL import Image
import streamlit as st

# -----------------------------
# Utility Functions
# -----------------------------
def read_frame_at(path: str, idx: int) -> Optional[np.ndarray]:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return None
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    idx = max(0, min(idx, total - 1))
    cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return None
    return frame

def get_video_meta(path: str):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return None
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()
    return {"fps": fps, "total_frames": total, "width": w, "height": h}

def frame_to_image(frame: np.ndarray, overlays: List[Tuple[str, Tuple]] = None) -> Image.Image:
    img = frame.copy()
    if overlays:
        for kind, args in overlays:
            if kind == "vline":
                x, color, thick = args
                cv2.line(img, (x, 0), (x, img.shape[0]-1), color, thick)
            elif kind == "text":
                x, y, text, color, scale, thick = args
                cv2.putText(img, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, thick, cv2.LINE_AA)
    img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    return Image.fromarray(img)

def moving_average(arr: np.ndarray, k: int) -> np.ndarray:
    if k <= 1:
        return arr
    kernel = np.ones(k) / k
    return np.convolve(arr, kernel, mode='same')

@dataclass
class AutoDetResult:
    start_idx: int
    idx_5m: int
    idx_10m: int
    direction: int
    centroid_x: List[float]

# -----------------------------
# Motion Tracking
# -----------------------------
def auto_detect_indices(path: str, x5: int, x10: int, warmup=10, min_area=800, smooth=7) -> Optional[AutoDetResult]:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return None

    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

    fgbg = cv2.createBackgroundSubtractorMOG2(history=400, varThreshold=12, detectShadows=False)
    centroids = []
    
    for i in range(total):
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        mask = fgbg.apply(gray)
        if i < warmup:
            centroids.append(np.nan)
            continue

        mask = cv2.medianBlur(mask, 5)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3,3), np.uint8))
        mask = cv2.dilate(mask, np.ones((5,5), np.uint8), iterations=1)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            centroids.append(np.nan)
            continue
        c = max(contours, key=cv2.contourArea)
        if cv2.contourArea(c) < min_area:
            centroids.append(np.nan)
            continue
        M = cv2.moments(c)
        if M["m00"] == 0:
            centroids.append(np.nan)
            continue
        cx = int(M["m10"] / M["m00"])
        centroids.append(cx)

    cap.release()

    c_arr = np.array(centroids, dtype=float)
    for i in range(1, len(c_arr)):
        if np.isnan(c_arr[i]) and not np.isnan(c_arr[i-1]):
            c_arr[i] = c_arr[i-1]
    for i in range(len(c_arr)-2, -1, -1):
        if np.isnan(c_arr[i]) and not np.isnan(c_arr[i+1]):
            c_arr[i] = c_arr[i+1]

    n = len(c_arr)
    left_med = np.nanmedian(c_arr[max(0, int(0.05*n)):max(1, int(0.15*n))])
    right_med = np.nanmedian(c_arr[max(0, int(0.85*n)):n])
    direction = +1 if right_med > left_med else -1

    vel = np.diff(c_arr, prepend=c_arr[0])
    vel_s = moving_average(vel, smooth)
    thr = max(3.0, np.nanstd(vel_s) * 1.8)
    start_idx = int(np.argmax(vel_s > thr))
    if vel_s[start_idx] <= thr:
        start_idx = 0

    def first_cross(target_x: int) -> int:
        if direction == +1:
            idxs = np.where(c_arr >= target_x)[0]
        else:
            idxs = np.where(c_arr <= target_x)[0]
        return int(idxs[0]) if idxs.size else n-1

    idx5 = first_cross(x5)
    idx10 = first_cross(x10)

    idx5 = max(idx5, start_idx + 1)
    idx10 = max(idx10, idx5 + 1)

    return AutoDetResult(start_idx, idx5, idx10, direction, c_arr.tolist())

# -----------------------------
# Streamlit UI
# -----------------------------
st.set_page_config(page_title="5m/10m Sprint Timer (Lite)", layout="wide")
st.title("🏃‍♂️ 5m/10m スプリント計測（Lite）")
st.caption("動画アップ → 0m/5m/10mライン設定 → 自動検出＋微調整 → 指標計算。歩数/接地は手動マーキング対応。")

if "video_path" not in st.session_state:
    st.session_state.video_path = None
if "contacts" not in st.session_state:
    st.session_state.contacts = []
if "auto" not in st.session_state:
    st.session_state.auto = None
if "meta" not in st.session_state:
    st.session_state.meta = None

uploaded = st.file_uploader("動画をアップロード（横から/120fps以上推奨）", type=["mp4", "mov", "m4v", "avi"])

if uploaded is not None:
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(uploaded.name)[-1])
    tmp.write(uploaded.read()); tmp.flush()
    st.session_state.video_path = tmp.name
    st.session_state.meta = get_video_meta(tmp.name)
    st.session_state.contacts = []
    st.session_state.auto = None

if not st.session_state.video_path:
    st.info("上のボックスから動画をアップしてください。")
    st.stop()

meta = st.session_state.meta
fps = meta["fps"]; total = meta["total_frames"]; W = meta["width"]; H = meta["height"]

first = read_frame_at(st.session_state.video_path, 0)
if first is None:
    st.error("動画を読み込めませんでした。別のファイルでお試しください。")
    st.stop()

with st.sidebar:
    st.header("① ライン設定")
    st.caption("カメラが進行方向にほぼ平行である前提。画面上の縦ラインと地面の0m/5m/10mを合わせてください。")
    direction = st.radio("走行方向", ["左→右", "右→左"], index=0, help="自動検出はしますが、目視と合わない場合は切り替えてください。")

    x0 = st.slider("0 m ライン (px)", 0, W-1, int(W*0.20), step=1)
    x5 = st.slider("5 m ライン (px)", 0, W-1, int(W*0.50), step=1)
    x10 = st.slider("10 m ライン (px)", 0, W-1, int(W*0.80), step=1)

    st.divider()
    st.header("② 自動検出（任意）")
    st.caption("重心の横移動から「動き出し/5m/10m」を推定します。上手くいかない場合は下の「手動微調整」で直せます。")
    if st.button("自動検出を実行"):
        autodet = auto_detect_indices(st.session_state.video_path, x5, x10)
        if autodet is None:
            st.warning("自動検出に失敗しました。手動で微調整してください。")
        else:
            user_dir = +1 if direction == "左→右" else -1
            if autodet.direction != user_dir:
                autodet.direction = user_dir
            st.session_state.auto = autodet
            st.success(f"自動検出完了: start={autodet.start_idx}, 5m={autodet.idx_5m}, 10m={autodet.idx_10m}")

overlays = [
    ("vline", (x0, (0, 200, 255), 2)),
    ("vline", (x5, (0, 255, 0), 2)),
    ("vline", (x10, (0, 0, 255), 2)),
    ("text", (min(x0+5, W-150), 30, "0 m", (0,200,255), 0.7, 2)),
    ("text", (min(x5+5, W-150), 30, "5 m", (0,255,0), 0.7, 2)),
    ("text", (min(x10+5, W-150), 30, "10 m", (0,0,255), 0.7, 2)),
]
st.image(frame_to_image(first, overlays), caption="初期フレーム（ライン確認）", use_column_width=True)

st.subheader("③ 手動微調整（自動検出の結果を上書き可能）")
colA, colB, colC, colD = st.columns([1,1,1,2], vertical_alignment="center")

if st.session_state.auto:
    start_guess = st.session_state.auto.start_idx
    idx5_guess = st.session_state.auto.idx_5m
    idx10_guess = st.session_state.auto.idx_10m
else:
    start_guess = 0
    idx5_guess = int(total*0.3)
    idx10_guess = int(total*0.6)

with colA:
    start_idx = st.number_input("Start(動き出し)フレーム", min_value=0, max_value=total-1, value=int(start_guess), step=1)
with colB:
    idx5 = st.number_input("5 m フレーム", min_value=0, max_value=total-1, value=int(idx5_guess), step=1)
with colC:
    idx10 = st.number_input("10 m フレーム", min_value=0, max_value=total-1, value=int(idx10_guess), step=1)

def preview_triplet():
    f_start = read_frame_at(st.session_state.video_path, int(start_idx))
    f_5 = read_frame_at(st.session_state.video_path, int(idx5))
    f_10 = read_frame_at(st.session_state.video_path, int(idx10))
    c1, c2, c3 = st.columns(3)
    if f_start is not None:
        c1.image(frame_to_image(f_start, overlays+[("text",(10,30,"START",(50,220,255),1.0,2))]), caption=f"Start: #{start_idx}", use_column_width=True)
    if f_5 is not None:
        c2.image(frame_to_image(f_5, overlays+[("text",(10,30,"5 m",(50,255,50),1.0,2))]), caption=f"5 m: #{idx5}", use_column_width=True)
    if f_10 is not None:
        c3.image(frame_to_image(f_10, overlays+[("text",(10,30,"10 m",(50,50,255),1.0,2))]), caption=f"10 m: #{idx10}", use_column_width=True)

preview_triplet()

with st.expander("④ 歩数・接地マーキング（任意）", expanded=False):
    st.caption("下のフレームビューアで接地瞬間を見つけたら「接地を追加」ボタンで記録。削除も可能。区間ごとに集計します。")
    frame_idx = st.slider("プレビュー フレーム", 0, total-1, min(int(idx5), total-1), 1)
    frame = read_frame_at(st.session_state.video_path, frame_idx)
    st.image(frame_to_image(frame, overlays+[("text",(10,30,f"#{frame_idx}",(20,220,255),1.0,2))]), use_column_width=True)

    cA, cB, cC = st.columns([1,1,1])
    if cA.button("接地を追加（このフレーム番号を記録）", use_container_width=True):
        st.session_state.contacts.append(int(frame_idx))
        st.toast(f"接地を #{frame_idx} に追加", icon="✅")
    if cB.button("最後の接地を削除", use_container_width=True):
        if st.session_state.contacts:
            removed = st.session_state.contacts.pop()
            st.toast(f"接地 #{removed} を削除", icon="🗑️")
    if cC.button("全てクリア", use_container_width=True):
        st.session_state.contacts = []

    st.write("記録された接地フレーム:", st.session_state.contacts)

st.subheader("⑤ 結果")
if idx5 <= start_idx or idx10 <= idx5:
    st.error("フレームの順序が不正です。Start < 5m < 10m になるよう修正してください。")
    st.stop()

t_start = start_idx / fps
t5 = idx5 / fps
t10 = idx10 / fps

t_0_5 = t5 - t_start
t_5_10 = t10 - t5

v_0_5 = 5.0 / t_0_5 if t_0_5 > 0 else float("nan")
v_5_10 = 5.0 / t_5_10 if t_5_10 > 0 else float("nan")

a_0_5 = (2.0 * 5.0) / (t_0_5 ** 2) if t_0_5 > 0 else float("nan")
v5_est = (10.0 / t_0_5) if t_0_5 > 0 else float("nan")
v10_est = (2.0 * 5.0) / t_5_10 - v5_est if t_5_10 > 0 and not math.isnan(v5_est) else float("nan")
a_5_10 = (v10_est - v5_est) / t_5_10 if t_5_10 > 0 and not (math.isnan(v10_est) or math.isnan(v5_est)) else float("nan")

st.write("**歩数カウント（手動）**")
c1, c2 = st.columns(2)
N_0_5 = c1.number_input("0–5 m の歩数（左右合算の「歩」）", min_value=0, value=0, step=1)
N_5_10 = c2.number_input("5–10 m の歩数（左右合算の「歩」）", min_value=0, value=0, step=1)

L_0_5 = (5.0 / N_0_5) if N_0_5 > 0 else float("nan")
L_5_10 = (5.0 / N_5_10) if N_5_10 > 0 else float("nan")
cad_0_5 = (N_0_5 / t_0_5 * 60.0) if t_0_5 > 0 and N_0_5 > 0 else float("nan")
cad_5_10 = (N_5_10 / t_5_10 * 60.0) if t_5_10 > 0 and N_5_10 > 0 else float("nan")

contacts = sorted(set(st.session_state.contacts))
gcts_0_5 = []
gcts_5_10 = []
for i in range(1, len(contacts)):
    dt = (contacts[i] - contacts[i-1]) / fps
    mid = (contacts[i] + contacts[i-1]) / 2.0
    if mid < idx5:
        gcts_0_5.append(dt)
    elif mid < idx10:
        gcts_5_10.append(dt)

def safe_mean(arr):
    return float(np.mean(arr)) if len(arr) else float("nan")

results = {
    "t_start (s)": round(t_start, 4),
    "t_5 (s)": round(t5, 4),
    "t_10 (s)": round(t10, 4),
    "Δt(0–5) (s)": round(t_0_5, 4),
    "Δt(5–10) (s)": round(t_5_10, 4),
    "v̄(0–5) (m/s)": round(v_0_5, 3),
    "v̄(5–10) (m/s)": round(v_5_10, 3),
    "ā(0–5) (m/s²)": round(a_0_5, 3),
    "ā(5–10) (m/s²)": round(a_5_10, 3) if not math.isnan(a_5_10) else None,
    "歩数(0–5)": N_0_5,
    "歩数(5–10)": N_5_10,
    "ステップ長(0–5) (m/歩)": round(L_0_5, 3) if not math.isnan(L_0_5) else None,
    "ステップ長(5–10) (m/歩)": round(L_5_10, 3) if not math.isnan(L_5_10) else None,
    "ケイデンス(0–5) (SPM)": round(cad_0_5, 1) if not math.isnan(cad_0_5) else None,
    "ケイデンス(5–10) (SPM)": round(cad_5_10, 1) if not math.isnan(cad_5_10) else None,
    "接地間隔 平均(0–5) (s)": round(safe_mean(gcts_0_5), 3) if gcts_0_5 else None,
    "接地間隔 平均(5–10) (s)": round(safe_mean(gcts_5_10), 3) if gcts_5_10 else None,
}

df = pd.DataFrame([results]).T.reset_index()
df.columns = ["Metric", "Value"]
st.dataframe(df, use_container_width=True)

raw = {
    "file": os.path.basename(st.session_state.video_path),
    "fps": fps,
    "width": W, "height": H, "total_frames": total,
    "x0": x0, "x5": x5, "x10": x10,
    "direction": direction,
    "start_frame": int(start_idx),
    "frame_5m": int(idx5),
    "frame_10m": int(idx10),
    "t_start": float(t_start),
    "t_5": float(t5),
    "t_10": float(t10),
    "dt_0_5": float(t_0_5),
    "dt_5_10": float(t_5_10),
    "v_0_5": float(v_0_5),
    "v_5_10": float(v_5_10),
    "a_0_5": float(a_0_5),
    "a_5_10": float(a_5_10) if not math.isnan(a_5_10) else None,
    "steps_0_5": int(N_0_5),
    "steps_5_10": int(N_5_10),
    "step_len_0_5": float(L_0_5) if not math.isnan(L_0_5) else None,
    "step_len_5_10": float(L_5_10) if not math.isnan(L_5_10) else None,
    "cadence_0_5": float(cad_0_5) if not math.isnan(cad_0_5) else None,
    "cadence_5_10": float(cad_5_10) if not math.isnan(cad_5_10) else None,
    "contacts": st.session_state.contacts,
}

csv = pd.DataFrame([raw]).to_csv(index=False).encode("utf-8-sig")
st.download_button("結果をCSVで保存", data=csv, file_name="sprint_5m10m_result.csv", mime="text/csv")

st.info("📌 精度のコツ：\n"
        "・カメラは進行方向に平行（側方視点）で固定\n"
        "・0/5/10m位置に視認できるマーカーを置く\n"
        "・可能なら240fps/シャッター1/1000s程度\n"
        "・暗所は背景差分が弱いので、手動微調整を活用")
