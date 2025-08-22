# Windowsファイアウォール設定スクリプト
# 管理者権限で実行してください

Write-Host "Sprint Timer用のファイアウォールルールを設定中..." -ForegroundColor Green

try {
    # ポート5000へのTCP接続を許可するルールを作成
    New-NetFirewallRule -DisplayName "Sprint Timer Port 5000" -Direction Inbound -Protocol TCP -LocalPort 5000 -Action Allow -Profile Any
    
    Write-Host "ファイアウォールルールが正常に作成されました！" -ForegroundColor Green
    Write-Host "ポート5000への接続が許可されました。" -ForegroundColor Yellow
    
} catch {
    Write-Host "エラーが発生しました: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "管理者権限で実行してください。" -ForegroundColor Yellow
}

Write-Host "`n設定完了後、以下のURLでアクセスしてください:" -ForegroundColor Cyan
Write-Host "http://192.168.0.90:5000/" -ForegroundColor White
Write-Host "`nEnterキーを押して終了..." -ForegroundColor Gray
Read-Host




