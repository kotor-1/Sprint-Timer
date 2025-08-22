# Fly.io デプロイ手順

## 前提条件

1. [Fly.io CLI](https://fly.io/docs/hands-on/install-flyctl/)をインストール
2. Fly.ioアカウントを作成してログイン

## デプロイ手順

### 1. Fly.ioにログイン

```bash
fly auth login
```

### 2. アプリが存在するか確認

```bash
fly apps list
```

### 3. 初回デプロイ（アプリが存在しない場合）

```bash
# アプリを作成（fly.tomlがあれば自動で設定を読み込む）
fly launch --no-deploy

# デプロイ実行
fly deploy
```

### 4. 既存アプリの更新デプロイ

```bash
# 変更をデプロイ
fly deploy

# デプロイ状況確認
fly status
```

### 5. ログ確認

```bash
# リアルタイムログ
fly logs

# 過去のログ
fly logs --app sprint-timer
```

### 6. アプリの操作

```bash
# アプリの状態確認
fly status

# マシンの再起動
fly machine restart

# アプリの停止
fly scale count 0

# アプリの開始
fly scale count 1
```

## 環境設定

### セキュリティ設定

```bash
# 秘密鍵を設定（本番環境用）
fly secrets set SECRET_KEY="your-super-secret-production-key-here"

# 他の環境変数があれば追加
fly secrets set ENV_VAR_NAME="value"
```

### ドメイン設定（オプション）

```bash
# カスタムドメインを追加
fly certs add yourdomain.com
```

## トラブルシューティング

### デプロイ失敗時

```bash
# ビルドログを確認
fly logs

# マシンの状態確認
fly machine list

# 強制再起動
fly machine restart --force
```

### メモリ不足の場合

fly.tomlの`memory_mb`を増加：

```toml
[[vm]]
  memory_mb = 2048  # 1024から2048に増加
```

### タイムアウトエラーの場合

fly.tomlのタイムアウト値を調整：

```toml
[[http_service.checks]]
  timeout = "30s"  # 10sから30sに増加
```

## 本番環境での注意事項

1. **セキュリティ**: SECRET_KEYは必ず変更してください
2. **ログ**: 本番環境では適切なログレベルを設定
3. **バックアップ**: 必要に応じてデータのバックアップを設定
4. **監視**: アプリケーションの監視を設定

## 費用について

- 基本的な使用では月額数ドル程度
- マシンが停止している間は課金されません
- 詳細は[Fly.io料金](https://fly.io/docs/about/pricing/)を参照

## URLs

- アプリURL: https://sprint-timer.fly.dev
- Fly.ioダッシュボード: https://fly.io/dashboard


