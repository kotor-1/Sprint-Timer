import os
from typing import Optional, Dict, List
from flask import Flask, render_template, request, redirect, url_for, jsonify, send_file
import csv
import datetime
import math

import cv2
import numpy as np

# ブループリントのインポート
from blueprints.sprint import bp as sprint_bp
from blueprints.stepper import bp as stepper_bp
from blueprints.jump import bp as jump_bp

app = Flask(__name__)
app.config['DEBUG'] = False  # デバッグモードを明示的に無効化
app.config['TESTING'] = False
UPLOAD_FOLDER = os.path.join("static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# 本番環境用設定
app.config['TEMPLATES_AUTO_RELOAD'] = False
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 3600  # 1時間キャッシュ

# 設定確認用（起動時に表示）
print(f"Flask DEBUG mode: {app.config.get('DEBUG')}")
print(f"Flask TESTING mode: {app.config.get('TESTING')}")
print(f"TEMPLATES_AUTO_RELOAD: {app.config.get('TEMPLATES_AUTO_RELOAD')}")

# ブループリントの登録
app.register_blueprint(sprint_bp, url_prefix="/sprint")
app.register_blueprint(stepper_bp, url_prefix="/stepper")
app.register_blueprint(jump_bp, url_prefix="/jump")

# ---------------- ホームページ ----------------
@app.route("/")
def home():
    """ホームページ"""
    return render_template("home.html")

# ---------------- 説明書ルート ----------------
@app.route("/docs")
def docs_main():   return render_template("docs/main.html")
@app.route("/docs/sprint")
def docs_sprint(): return render_template("docs/sprint.html")
@app.route("/docs/stepper")
def docs_stepper():return render_template("docs/stepper.html")
@app.route("/docs/jump")
def docs_jump():   return render_template("docs/jump.html")

# ---------------- 既存API（後でブループリントに移行予定） ----------------
@app.route("/api/upload", methods=['POST'])
def upload_video():
    """動画アップロードAPI（既存互換性のため残す）"""
    if 'video' not in request.files:
        return jsonify({'error': '動画ファイルがありません'}), 400
    
    file = request.files['video']
    if file.filename == '':
        return jsonify({'error': 'ファイルが選択されていません'}), 400
    
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        filepath = os.path.join(UPLOAD_FOLDER, filename)
        file.save(filepath)
        
        # メタデータ取得
        meta = get_video_meta(filepath)
        
        return jsonify({
            'ok': True,
            'filename': filename,
            'meta': meta
        })
    
    return jsonify({'error': '対応していないファイル形式です'}), 400

@app.route("/save_stepper", methods=['POST'])
def save_stepper():
    """ステッピング結果保存API（既存互換性のため残す）"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'データがありません'}), 400
    
    try:
        # CSVファイルに保存
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"stepper_{timestamp}.csv"
        filepath = os.path.join("static", "results", filename)
        
        # resultsディレクトリが存在しない場合は作成
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['timestamp', 'athlete', 'duration_sec', 'fps', 'metrics', 'track_series']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            writer.writerow({
                'timestamp': timestamp,
                'athlete': data.get('athlete', ''),
                'duration_sec': data.get('duration_sec', 10),
                'fps': data.get('fps', 60),
                'metrics': str(data.get('metrics', {})),
                'track_series': str(data.get('track_series', []))
            })
        
        return jsonify({
            'ok': True,
            'csv': f"/static/results/{filename}"
        })
        
    except Exception as e:
        return jsonify({'error': f'保存中にエラーが発生しました: {str(e)}'}), 500

# ---------------- 既存のユーティリティ関数 ----------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'mp4', 'avi', 'mov', 'mkv', 'webm'}

# ---------------- LAN URL をテンプレに流す ----------------
from flask import request
import socket

@app.context_processor
def inject_lan_url():
    # 本番環境（Fly.io等）では request.host をそのまま使用
    if os.environ.get('FLASK_ENV') == 'production':
        protocol = 'https' if request.is_secure else 'http'
        return {"LAN_URL": f"{protocol}://{request.host}"}
    
    # 開発環境では従来通りLAN IPを取得
    host = request.host.split(':')[0]
    port = request.host.split(':')[1] if ':' in request.host else '5000'
    def find_ip():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return host
    ip = host if host not in ('127.0.0.1','localhost') else find_ip()
    return {"LAN_URL": f"http://{ip}:{port}"}

def secure_filename(filename):
    # 簡単なセキュリティチェック
    return filename.replace('/', '').replace('\\', '').replace('..', '')

def get_video_meta(filepath):
    """動画のメタデータを取得"""
    cap = cv2.VideoCapture(filepath)
    if not cap.isOpened():
        return None
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    cap.release()
    
    return {
        'fps': fps,
        'total': total_frames,
        'w': width,
        'h': height
    }

# ---------------- 2D分析関数 ----------------
def auto_detect_indices_2d(video_path, p0, p10, p5=None, user_direction=1):
    """
    2Dゲート座標から自動検出
    p0, p10: {"x": int, "y": int} 形式の座標
    p5: オプション、5m地点の座標
    user_direction: +1 (左→右) または -1 (右→左)
    """
    try:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return None
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        
        # 背景差分器の初期化
        bg_subtractor = cv2.createBackgroundSubtractorMOG2(history=100, varThreshold=50)
        
        # 0m-10m軸のベクトル計算
        axis_vector = np.array([p10['x'] - p0['x'], p10['y'] - p0['y']])
        axis_length = np.linalg.norm(axis_vector)
        axis_unit = axis_vector / axis_length
        
        # 5m地点の計算（p5が指定されていない場合）
        if p5 is None:
            p5 = {
                'x': p0['x'] + axis_vector[0] * 0.5,
                'y': p0['y'] + axis_vector[1] * 0.5
            }
        
        # フレーム処理
        start_idx = -1
        idx5 = -1
        idx10 = -1
        
        for frame_idx in range(0, total_frames, max(1, int(fps/10))):  # 10fpsでサンプリング
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if not ret:
                continue
            
            # 背景差分
            fg_mask = bg_subtractor.apply(frame)
            
            # 輪郭検出
            contours, _ = cv2.findContours(fg_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            if contours:
                # 最大の輪郭を選択
                largest_contour = max(contours, key=cv2.contourArea)
                if cv2.contourArea(largest_contour) > 1000:  # 最小面積フィルタ
                    # 重心計算
                    M = cv2.moments(largest_contour)
                    if M["m00"] != 0:
                        cx = int(M["m10"] / M["m00"])
                        cy = int(M["m10"] / M["m00"])
                        
                        # 重心を0m-10m軸に投影
                        point_vector = np.array([cx - p0['x'], cy - p0['y']])
                        projection = np.dot(point_vector, axis_unit)
                        
                        # 投影位置を0-10mスケールに変換
                        distance_m = projection / axis_length * 10
                        
                        # 方向を考慮
                        if user_direction == -1:
                            distance_m = 10 - distance_m
                        
                        # 各地点の通過判定
                        if start_idx == -1 and distance_m > 0.5:
                            start_idx = frame_idx
                        elif idx5 == -1 and distance_m > 4.5 and distance_m < 5.5:
                            idx5 = frame_idx
                        elif idx10 == -1 and distance_m > 9.5:
                            idx10 = frame_idx
                            break
        
        cap.release()
        
        if start_idx != -1 and idx10 != -1:
            return {
                "start_idx": start_idx,
                "idx5": idx5 if idx5 != -1 else int((start_idx + idx10) / 2),
                "idx10": idx10,
                "direction": user_direction
            }
        
        return None
        
    except Exception as e:
        print(f"2D自動検出エラー: {e}")
        return None

def compute_metrics(fps, start_idx, idx5, idx10):
    """メトリクス計算"""
    if start_idx < 0 or idx5 < 0 or idx10 < 0:
        return None
    
    t_start = start_idx / fps
    t5 = idx5 / fps
    t10 = idx10 / fps
    
    dt_0_5 = t5 - t_start
    dt_5_10 = t10 - t5
    
    v_0_5 = 5.0 / dt_0_5 if dt_0_5 > 0 else 0
    v_5_10 = 5.0 / dt_5_10 if dt_5_10 > 0 else 0
    
    a_0_5 = (v_0_5 - 0) / dt_0_5 if dt_0_5 > 0 else 0
    a_5_10 = (v_5_10 - v_0_5) / dt_5_10 if dt_5_10 > 0 else 0
    
    return {
        "t_start": round(t_start, 4),
        "t_5": round(t5, 4),
        "dt_0_5": round(dt_0_5, 4),
        "dt_5_10": round(dt_5_10, 4),
        "v_0_5": round(v_0_5, 3),
        "v_5_10": round(v_5_10, 3),
        "a_0_5": round(a_0_5, 3),
        "a_5_10": round(a_5_10, 3) if not math.isnan(a_5_10) else None,
        "start_idx": int(start_idx), 
        "idx5": int(idx5), 
        "idx10": int(idx10),
    }

# ---------------- 互換性のためのリダイレクト ----------------
@app.route("/viewer/<filename>")
def viewer_redirect(filename):
    return redirect(url_for('sprint.viewer_with_file', filename=filename))

@app.route("/stepper")
def stepper_redirect():
    return redirect(url_for('stepper.page'))

@app.route("/realtime")
def realtime_redirect():
    return redirect(url_for('stepper.realtime'))

@app.route("/realtime_sprint")
def realtime_sprint_redirect():
    return redirect(url_for('sprint.realtime'))

@app.route("/realtime_jump")
def realtime_jump_redirect():
    return redirect(url_for('jump.realtime'))

@app.route("/analyze", methods=["POST"])
def analyze():
    """
    受信JSON:
    {
      filename: str,
      direction: +1 or -1,
      gates: {"p0": {"x": int, "y": int}, "p5": {"x": int, "y": int}, "p10": {"x": int, "y": int}},
      overrides: {start_idx: int| -1, idx5: int| -1, idx10: int| -1},
      contacts: [int, ...]  # (任意) ブラウザ側Pose推定の接地フレーム
    }
    """
    data = request.get_json(force=True)
    filename = data.get("filename")
    direction = int(data.get("direction", +1))
    overrides = data.get("overrides") or {}
    contacts = data.get("contacts") or []

    path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(path):
        return jsonify({"ok": False, "error": "file not found"}), 404

    meta = get_video_meta(path)

    # 手動フレームが揃っていればそれを優先
    o_start = int(overrides.get("start_idx", -1))
    o_5 = int(overrides.get("idx5", -1))
    o_10 = int(overrides.get("idx10", -1))

    gates = data.get("gates")  # {"p0":{"x":..,"y":..}, "p5":..., "p10":...}
    if o_start >= 0 and o_5 >= 0 and o_10 >= 0:
        autodet = {"start_idx": o_start, "idx5": o_5, "idx10": o_10, "direction": direction}
    elif gates and gates.get("p0") and gates.get("p10"):
        autodet = auto_detect_indices_2d(path, p0=gates["p0"], p10=gates["p10"], p5=gates.get("p5"), user_direction=direction)
        if autodet is None:
            return jsonify({"ok": False, "error": "auto detection failed (2d)"}), 400
    else:
        return jsonify({"ok": False, "error": "gates missing; please calibrate"}), 400

    metrics = compute_metrics(meta["fps"], autodet["start_idx"], autodet["idx5"], autodet["idx10"])
    return jsonify({"ok": True, "meta": meta, "autodet": autodet, "metrics": metrics, "contacts": contacts})

if __name__ == "__main__":
    # デバッグモードを完全に無効化
    app.config['DEBUG'] = False
    app.run(debug=False, host='0.0.0.0', port=5000)
