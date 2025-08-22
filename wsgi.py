#!/usr/bin/env python3
"""
WSGI entry point for production deployment
"""
import os
import sys

# プロジェクトルートをパスに追加
sys.path.insert(0, os.path.dirname(__file__))

# 環境変数から設定を読み込み
env = os.environ.get('FLASK_ENV', 'production')

# アプリケーションをインポート
from app import app

# 設定を適用
if env == 'production':
    app.config.from_object('config.ProductionConfig')
else:
    app.config.from_object('config.DevelopmentConfig')

# 本番環境用の設定
if __name__ == "__main__":
    # 本番環境では外部アクセスを許可
    # ポート8080を使用（ファイアウォールでよく許可されている）
    app.run(
        host='0.0.0.0',
        port=int(os.environ.get('PORT', 8080)),
        debug=False
    )
