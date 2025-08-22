#!/usr/bin/env python3
"""
シンプルなテスト実行スクリプト
"""

import unittest
import sys
import os

# アプリのインポート
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from app import moving_average, compute_metrics

def test_moving_average():
    """移動平均関数の簡単なテスト"""
    print("=== 移動平均関数のテスト ===")
    
    # テストデータ
    test_array = [1, 2, 3, 4, 5]
    print(f"入力配列: {test_array}")
    
    # k=1の場合
    result1 = moving_average(test_array, 1)
    print(f"k=1 の結果: {result1}")
    
    # k=3の場合
    result3 = moving_average(test_array, 3)
    print(f"k=3 の結果: {result3}")
    
    print("✅ 移動平均関数のテスト完了\n")

def test_compute_metrics():
    """メトリクス計算関数の簡単なテスト"""
    print("=== メトリクス計算関数のテスト ===")
    
    fps = 30.0
    start_idx = 0
    idx5 = 150  # 5秒後
    idx10 = 300  # 10秒後
    
    metrics = compute_metrics(fps, start_idx, idx5, idx10)
    
    print(f"FPS: {fps}")
    print(f"開始フレーム: {start_idx}")
    print(f"5m地点フレーム: {idx5}")
    print(f"10m地点フレーム: {idx10}")
    print(f"計算結果: {metrics}")
    
    # 基本的な検証
    assert metrics['t_start'] == 0.0, f"開始時間が正しくありません: {metrics['t_start']}"
    assert metrics['t_5'] == 5.0, f"5m地点時間が正しくありません: {metrics['t_5']}"
    assert metrics['v_0_5'] == 1.0, f"0-5m間の速度が正しくありません: {metrics['v_0_5']}"
    
    print("✅ メトリクス計算関数のテスト完了\n")

def test_basic_functionality():
    """基本的な機能のテスト"""
    print("=== 基本機能テスト ===")
    
    # 配列操作のテスト
    import numpy as np
    test_array = np.array([1, 2, 3, 4, 5])
    print(f"NumPy配列: {test_array}")
    print(f"配列の長さ: {len(test_array)}")
    print(f"配列の型: {type(test_array)}")
    
    # 基本的な計算
    result = test_array * 2
    print(f"配列を2倍: {result}")
    
    print("✅ 基本機能テスト完了\n")

def main():
    """メイン関数"""
    print("🚀 Sprint Timer アプリケーション - シンプルテスト開始")
    print("=" * 50)
    
    try:
        # 各テストを実行
        test_basic_functionality()
        test_moving_average()
        test_compute_metrics()
        
        print("🎉 すべてのテストが成功しました！")
        return True
        
    except Exception as e:
        print(f"❌ テストが失敗しました: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)


