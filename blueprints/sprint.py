from flask import Blueprint, render_template, request, jsonify
import os
import cv2
import numpy as np
from werkzeug.utils import secure_filename

bp = Blueprint("sprint", __name__, template_folder="../templates/sprint")

# アップロード設定
UPLOAD_FOLDER = os.path.join("static", "uploads")
ALLOWED_EXTENSIONS = {'mp4', 'avi', 'mov', 'mkv', 'webm'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_video_metadata(filepath):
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

@bp.route("/viewer")
def viewer_demo():
    """動画アップロード・分析ページ"""
    # デフォルトのメタデータを渡す（ファイルが選択される前）
    default_meta = {
        'fps': 0,
        'total': 0,
        'w': 0,
        'h': 0
    }
    return render_template("sprint/viewer.html", meta=default_meta, filename="", video_file="")

@bp.route("/viewer/<filename>")
def viewer_with_file(filename):
    """動画ファイル指定での分析ページ"""
    path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(path):
        return "ファイルが見つかりません", 404
    
    meta = get_video_metadata(path)
    return render_template("sprint/viewer.html",
                         video_file=f"uploads/{filename}",
                         filename=filename,
                         meta=meta)

@bp.route("/realtime")
def realtime():
    """リアルタイムスプリントページ"""
    return render_template("sprint/realtime_sprint.html")

@bp.route("/video")
def video():
    """動画計測スプリントページ"""
    return render_template("sprint/video.html")

@bp.route("/upload", methods=['POST'])
def upload_video():
    """動画アップロードAPI"""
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
        meta = get_video_metadata(filepath)
        if meta is None:
            return jsonify({'error': '動画ファイルの読み込みに失敗しました'}), 400
        
        return jsonify({
            'ok': True,
            'filename': filename,
            'meta': meta
        })
    
    return jsonify({'error': '対応していないファイル形式です'}), 400

@bp.route("/analyze", methods=['POST'])
def analyze_video():
    """動画分析API"""
    data = request.get_json()
    filename = data.get('filename')
    direction = data.get('direction', 1)
    gates = data.get('gates')
    
    if not filename or not gates:
        return jsonify({'error': '必要なパラメータが不足しています'}), 400
    
    filepath = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(filepath):
        return jsonify({'error': '動画ファイルが見つかりません'}), 400
    
    try:
        # 2Dゲート座標から分析実行
        # ここで既存の分析ロジックを呼び出し
        result = analyze_sprint_2d(filepath, gates, direction)
        return jsonify(result)
    except Exception as e:
        return jsonify({'error': f'分析中にエラーが発生しました: {str(e)}'}), 500

def analyze_sprint_2d(filepath, gates, direction):
    """2Dゲート座標を使用したスプリント分析"""
    try:
        # 既存のauto_detect_indices_2d関数を呼び出し
        # この関数はapp.pyに定義されている必要があります
        from app import auto_detect_indices_2d, compute_metrics, get_video_meta
        
        meta = get_video_meta(filepath)
        if meta is None:
            return {'error': '動画ファイルの読み込みに失敗しました'}
        
        # 2Dゲート座標から自動検出
        autodet = auto_detect_indices_2d(
            filepath, 
            p0=gates["p0"], 
            p10=gates["p10"], 
            p5=gates.get("p5"), 
            user_direction=direction
        )
        
        if autodet is None:
            return {'error': '自動検出に失敗しました'}
        
        # メトリクス計算
        metrics = compute_metrics(
            meta["fps"], 
            autodet["start_idx"], 
            autodet["idx5"], 
            autodet["idx10"]
        )
        
        return {
            'ok': True,
            'meta': meta,
            'autodet': autodet,
            'metrics': metrics
        }
        
    except Exception as e:
        return {'error': f'分析中にエラーが発生しました: {str(e)}'}
