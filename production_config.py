# 本番環境設定
FLASK_ENV = 'production'
FLASK_APP = 'wsgi.py'
SECRET_KEY = 'your-super-secret-production-key-here'
PORT = 5000
DEBUG = False

# セキュリティ設定
WTF_CSRF_ENABLED = True
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = 'Lax'

# ログ設定
LOG_LEVEL = 'INFO'
LOG_FILE = 'logs/app.log'




