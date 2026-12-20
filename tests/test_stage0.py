"""基礎首頁與輸入處理回歸驗證（全離線，不連外）。"""

import os
from pathlib import Path
import sys
from unittest.mock import patch

# 離線測試不載入使用者本機 .env，避免意外連外。
os.environ["GAMEGUIDE_SKIP_DOTENV"] = "1"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app import app


def search_offline(client, keyword, steam_games=None, xbox_games=None):
    steam_list = steam_games if steam_games is not None else []
    xbox_list = xbox_games if xbox_games is not None else []
    with patch("app.get_steam_games", return_value=(steam_list, "")), \
         patch("app.get_xbox_games", return_value=(xbox_list, "")), \
         patch("app.get_youtube_videos", return_value=([], "YouTube 查詢尚未設定，其他來源仍可使用。")), \
         patch("app.get_bahamut_articles", return_value=([], "")):
        response = client.get("/", query_string={"keyword": keyword})
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


@patch.dict("os.environ", {"YOUTUBE_API_KEY": ""})
def run_checks():
    app.config["TESTING"] = True
    client = app.test_client()

    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "GameGuide 遊戲指南" in html
    assert "同版本新台幣價格比較" not in html
    print("PASS 01 首頁 HTTP 200，未搜尋時隱藏結果區")

    for keyword in ["", "   ", "\t\n"]:
        html = search_offline(client, keyword)
        assert "同版本新台幣價格比較" not in html
    print("PASS 02 空字串、空格、換行皆不顯示結果區")

    html = search_offline(client, "  Hades  ")
    assert "目前搜尋關鍵字：<strong>Hades</strong>" in html
    print("PASS 03 去除搜尋字串首尾空白")

    html = search_offline(client, '<script>alert("test")</script>')
    assert "<script>" not in html and "&lt;script&gt;" in html
    print("PASS 04 模板將輸入當文字安全跳脫顯示")

    css_resp = client.get("/static/style.css")
    assert css_resp.status_code == 200 and ".site-header" in css_resp.get_data(as_text=True)
    print("PASS 05 靜態 CSS 檔案可正常載入")
    print("5/5 BASELINE PASS（離線基礎回歸通過）")


if __name__ == "__main__":
    run_checks()
