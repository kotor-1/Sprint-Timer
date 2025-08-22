#!/usr/bin/env python3
"""
Sprint Timer アプリケーションのテスト実行スクリプト
"""

import sys
import os
import unittest
import argparse
from pathlib import Path

def run_tests(test_pattern=None, verbose=False, coverage=False):
    """
    テストを実行する
    
    Args:
        test_pattern (str): 特定のテストパターン（例: "test_upload"）
        verbose (bool): 詳細出力モード
        coverage (bool): カバレッジレポートを生成
    """
    
    # プロジェクトルートをパスに追加
    project_root = Path(__file__).parent
    sys.path.insert(0, str(project_root))
    
    # テストディレクトリの設定
    test_dir = project_root
    test_files = ['test_app.py']
    
    # カバレッジの設定
    if coverage:
        try:
            import coverage
            cov = coverage.Coverage()
            cov.start()
        except ImportError:
            print("警告: coverage モジュールがインストールされていません")
            print("インストールするには: pip install coverage")
            coverage = False
    
    # テストスイートの作成
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # 特定のテストパターンが指定されている場合
    if test_pattern:
        for test_file in test_files:
            if test_pattern.lower() in test_file.lower():
                suite.addTests(loader.discover(test_dir, pattern=test_file))
    else:
        # すべてのテストを実行
        for test_file in test_files:
            suite.addTests(loader.discover(test_dir, pattern=test_file))
    
    # テストランナーの設定
    if verbose:
        runner = unittest.TextTestRunner(verbosity=2)
    else:
        runner = unittest.TextTestRunner(verbosity=1)
    
    # テストの実行
    print(f"=== Sprint Timer テスト実行 ===")
    print(f"テストディレクトリ: {test_dir}")
    print(f"テストファイル: {', '.join(test_files)}")
    print(f"詳細モード: {'有効' if verbose else '無効'}")
    print(f"カバレッジ: {'有効' if coverage else '無効'}")
    print("=" * 40)
    
    result = runner.run(suite)
    
    # カバレッジレポートの生成
    if coverage and 'cov' in locals():
        cov.stop()
        cov.save()
        
        print("\n=== カバレッジレポート ===")
        cov.report()
        
        # HTMLレポートの生成
        html_dir = project_root / "htmlcov"
        cov.html_report(directory=str(html_dir))
        print(f"HTMLレポート: {html_dir}")
    
    return result.wasSuccessful()

def main():
    """メイン関数"""
    parser = argparse.ArgumentParser(description='Sprint Timer アプリケーションのテスト実行')
    parser.add_argument('--pattern', '-p', 
                       help='特定のテストパターン（例: test_upload）')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='詳細出力モード')
    parser.add_argument('--coverage', '-c', action='store_true',
                       help='カバレッジレポートを生成')
    
    args = parser.parse_args()
    
    try:
        success = run_tests(
            test_pattern=args.pattern,
            verbose=args.verbose,
            coverage=args.coverage
        )
        
        if success:
            print("\n✅ すべてのテストが成功しました！")
            sys.exit(0)
        else:
            print("\n❌ 一部のテストが失敗しました")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\nテストが中断されました")
        sys.exit(1)
    except Exception as e:
        print(f"\nエラーが発生しました: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()


