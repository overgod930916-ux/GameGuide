"""選用的真實來源檢查腳本：依序驗證 Steam、Xbox、價差比較、巴哈姆特，以及（有金鑰時）YouTube。"""

import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as application


def main():
    keyword = sys.argv[1].strip() if len(sys.argv) >= 2 and sys.argv[1].strip() else "Hades"
    print(f"=== 真實來源檢查：關鍵字「{keyword}」 ===")

    steam_games, steam_error = application.get_steam_games(keyword)
    print(f"\n[Steam] 筆數={len(steam_games)} 錯誤={steam_error!r}")
    for g in steam_games:
        print(f"  - {g['name']} ({g['edition']}) | {g['price_text']} | {g['url']}")

    xbox_games, xbox_error = application.get_xbox_games(keyword)
    print(f"\n[Xbox] 筆數={len(xbox_games)} 錯誤={xbox_error!r}")
    for g in xbox_games:
        print(f"  - {g['name']} ({g['edition']}) | {g['price_text']} | {g['url']}")

    comparisons = application.compare_prices(steam_games, xbox_games)
    print(f"\n[價差比較] 筆數={len(comparisons)}")
    for c in comparisons:
        print(f"  - {c['name']} ({c['edition']}): Steam={c['steam_price_text']} vs Xbox={c['xbox_price_text']} -> {c['summary']}")

    baha_articles, baha_error = application.get_bahamut_articles(keyword)
    print(f"\n[巴哈姆特爬蟲] 筆數={len(baha_articles)} 錯誤={baha_error!r}")
    for a in baha_articles:
        board = f"[{a['board']}] " if a["board"] else ""
        print(f"  - {board}{a['title']} | {a['url']}")

    if not os.environ.get("YOUTUBE_API_KEY", "").strip():
        print("\n[YouTube] LIVE SKIP：未設定 YOUTUBE_API_KEY，未發送真實 API 請求。")
    else:
        yt_videos, yt_error = application.get_youtube_videos(keyword)
        print(f"\n[YouTube] 筆數={len(yt_videos)} 錯誤={yt_error!r}")
        for v in yt_videos:
            print(f"  - {v['title']} | {v['url']}")

    if steam_error or xbox_error or baha_error:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
