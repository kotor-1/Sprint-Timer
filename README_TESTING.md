# Sprint Timer アプリケーション - テストガイド

このドキュメントでは、Sprint Timerアプリケーションのテスト実行方法について説明します。

## テスト環境のセットアップ

### 1. テスト用依存関係のインストール

```bash
# 仮想環境のアクティベート（推奨）
# Windows
venv\Scripts\activate

# テスト用ライブラリのインストール
pip install -r requirements-test.txt
```

### 2. テストファイルの確認

以下のテストファイルが作成されています：

- `test_app.py` - メインのテストスイート
- `test_config.py` - テスト用設定
- `run_tests.py` - テスト実行スクリプト

## テストの実行

### 基本的なテスト実行

```bash
# すべてのテストを実行
python run_tests.py

# 詳細出力モードで実行
python run_tests.py --verbose

# 特定のテストパターンのみ実行
python run_tests.py --pattern test_upload
```

### カバレッジレポート付きで実行

```bash
# カバレッジレポートを生成
python run_tests.py --coverage

# 詳細出力 + カバレッジ
python run_tests.py --verbose --coverage
```

### 個別のテストファイル実行

```bash
# unittest を使用
python -m unittest test_app.py

# pytest を使用（インストール済みの場合）
pytest test_app.py -v
```

## テスト内容

### 1. ルート・ページテスト
- ホームページの表示
- ステッパーページの表示

### 2. API テスト
- ファイルアップロードAPI
- 動画分析API
- ステッパーデータ保存API

### 3. ユーティリティ関数テスト
- 動画メタデータ取得
- 移動平均計算
- メトリクス計算

### 4. エラーハンドリングテスト
- ファイルが見つからない場合
- 自動検出失敗時
- 無効なデータ

## テストの構造

```
Sprint-Timer/
├── test_app.py          # メインテストスイート
├── test_config.py       # テスト設定
├── run_tests.py         # テスト実行スクリプト
├── requirements-test.txt # テスト用依存関係
└── README_TESTING.md    # このファイル
```

## テストの追加

新しいテストを追加する場合：

1. `test_app.py` に新しいテストメソッドを追加
2. テストケースクラス `SprintTimerTestCase` 内に配置
3. 適切なアサーションを使用して期待値を検証

例：
```python
def test_new_feature(self):
    """新機能のテスト"""
    result = some_function()
    self.assertEqual(result, expected_value)
```

## トラブルシューティング

### よくある問題

1. **ImportError**: パスが正しく設定されているか確認
2. **ModuleNotFoundError**: 必要なライブラリがインストールされているか確認
3. **PermissionError**: テスト用ディレクトリの書き込み権限を確認

### デバッグ方法

```bash
# 詳細出力でテスト実行
python run_tests.py --verbose

# 特定のテストのみ実行
python -m unittest test_app.SprintTimerTestCase.test_specific_function
```

## 継続的インテグレーション

CI/CDパイプラインでテストを実行する場合：

```yaml
# GitHub Actions の例
- name: Run Tests
  run: |
    python -m pip install --upgrade pip
    pip install -r requirements-test.txt
    python run_tests.py --coverage
```

## パフォーマンステスト

大量のデータでのテスト：

```bash
# パフォーマンステスト用の設定
export TEST_PERFORMANCE=1
python run_tests.py --pattern test_performance
```

## セキュリティテスト

セキュリティ関連のテスト：

```bash
# セキュリティテストの実行
python run_tests.py --pattern test_security
```

---

テストに関する質問や問題がある場合は、開発チームまでお問い合わせください。


