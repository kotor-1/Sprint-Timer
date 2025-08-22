from flask import Blueprint, render_template

bp = Blueprint("jump", __name__, template_folder="../templates/jump")

@bp.route("/realtime")
def realtime():
    """リアルタイム立ち幅跳びページ"""
    return render_template("jump/realtime_jump.html")

@bp.route("/video")
def video():
    """動画計測立ち幅跳びページ"""
    return render_template("jump/video.html")
