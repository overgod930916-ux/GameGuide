"""選用的真實 API 檢查：有金鑰才發出一次請求，不輸出金鑰或原始回應。"""

import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import get_youtube_videos


def main():
    if len(sys.argv) != 2 or not sys.argv[1].strip():
        print("用法：python tests/check_youtube_live.py 遊戲關鍵字")
        return 2
    if not os.environ.get("YOUTUBE_API_KEY", "").strip():
        print("LIVE SKIP：未設定 YOUTUBE_API_KEY，沒有發送真實 API 請求。")
        return 0
    try:
        videos, error = get_youtube_videos(sys.argv[1])
    except Exception:
        # 檢查腳本也不輸出可能帶有憑證的例外或 traceback。
        print("LIVE FAIL：發生未預期錯誤，請檢查程式；未輸出例外內容。")
        return 1
    if error:
        print("LIVE FAIL：請求未成功，請檢查網路、API 設定與額度；未輸出原始回應。")
        return 1
    if len(videos) > 5:
        print("LIVE FAIL：結果超過五筆。")
        return 1
    print(f"LIVE PASS：真實 API 回應正常，取得 {len(videos)} 部影片。")
    if not videos:
        print("查無影片是有效回應；本次沒有影片標題／連結可供驗證。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
