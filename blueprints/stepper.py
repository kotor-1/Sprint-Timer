from flask import Blueprint, render_template, request, jsonify
import os
import csv
from datetime import datetime

bp = Blueprint("stepper", __name__, template_folder="../templates/stepper")

@bp.route("/")
def page():
    """10秒ステッピングテストページ"""
    return render_template("stepper/stepper.html")

@bp.route("/realtime")
def realtime():
    """リアルタイムステッピングページ"""
    return render_template("stepper/realtime.html")

@bp.route("/video")
def video():
    """ステッピング動画解析ページ"""
    return render_template("stepper/video.html")

@bp.route("/save", methods=['POST'])
def save_stepper():
    """ステッピング結果保存API"""
    data = request.get_json()
    
    if not data:
        return jsonify({'error': 'データがありません'}), 400
    
    try:
        # CSVファイルに保存
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"stepper_{timestamp}.csv"
        filepath = os.path.join("static", "results", filename)
        
        # resultsディレクトリが存在しない場合は作成
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        
        with open(filepath, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['timestamp', 'athlete', 'duration_sec', 'fps', 'switches_10s', 
                         'cadence_switches_per_min', 'total_steps_10s', 'cadence_steps_per_min']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            writer.writerow({
                'timestamp': timestamp,
                'athlete': data.get('athlete', ''),
                'duration_sec': data.get('duration_sec', 10),
                'fps': data.get('fps', 60),
                'switches_10s': data.get('metrics', {}).get('switches_10s', 0),
                'cadence_switches_per_min': data.get('metrics', {}).get('cadence_switches_per_min', 0),
                'total_steps_10s': data.get('metrics', {}).get('total_steps_10s', 0),
                'cadence_steps_per_min': data.get('metrics', {}).get('cadence_steps_per_min', 0)
            })
        
        return jsonify({
            'ok': True,
            'csv': f"/static/results/{filename}"
        })
        
    except Exception as e:
        return jsonify({'error': f'保存中にエラーが発生しました: {str(e)}'}), 500


