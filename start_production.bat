@echo off
echo Starting Sprint Timer App in Production Mode...
echo.

REM 環境変数を設定
set FLASK_ENV=production
set FLASK_APP=wsgi.py
set PORT=8080

REM 本番用WSGIサーバーで起動
python wsgi.py

pause
