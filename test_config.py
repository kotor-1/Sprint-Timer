"""
テスト用設定ファイル
"""
import os
import tempfile

class TestConfig:
    """テスト用の設定クラス"""
    
    # テストモード
    TESTING = True
    
    # 一時ファイル用ディレクトリ
    TEMP_DIR = tempfile.mkdtemp()
    
    # アップロードフォルダ（テスト用）
    UPLOAD_FOLDER = os.path.join(TEMP_DIR, "uploads")
    
    # セッション設定
    SECRET_KEY = 'test-secret-key'
    
    # データベース設定（必要に応じて）
    # SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    # SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # ファイルアップロード設定
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB
    
    # テスト用の動画ファイルパス
    TEST_VIDEO_PATH = os.path.join(TEMP_DIR, "test_video.mp4")
    
    @classmethod
    def cleanup(cls):
        """テスト用ファイルのクリーンアップ"""
        import shutil
        if os.path.exists(cls.TEMP_DIR):
            shutil.rmtree(cls.TEMP_DIR)


