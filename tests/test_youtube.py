"""離線測試：所有影片與 API 回應皆為測試資料，不連線至外部網站。"""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sys
from unittest.mock import Mock, patch

import requests

# 離線測試不載入使用者本機 .env，避免意外連外或接觸真實金鑰。
os.environ["GAMEGUIDE_SKIP_DOTENV"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as application

TEST_KEY = "offline-only-placeholder"


def video_item(number, title=None, include_thumb=True):
    snippet = {"title": title or f"離線測試影片 {number}"}
    if include_thumb:
        snippet["thumbnails"] = {
            "medium": {"url": f"https://i.ytimg.com/vi/mockvideo{number:02d}/mqdefault.jpg"}
        }
    return {
        "kind": "youtube#searchResult",
        "id": {"kind": "youtube#video", "videoId": f"mockvideo{number:02d}"},
        "snippet": snippet,
    }


def api_case(keyword, payload, status=200, exception=None, json_error=False):
    response = Mock(status_code=status)
    response.json.return_value = payload
    if json_error:
        response.json.side_effect = ValueError("offline invalid JSON")
    with patch.dict(os.environ, {"YOUTUBE_API_KEY": TEST_KEY}):
        with patch("requests.get", return_value=response, side_effect=exception) as request:
            result = application.get_youtube_videos(keyword)
    return result, request


def offline_page_get(client, query_string):
    """測試首頁路由時隔離其他三個外部來源，不發出真實網路請求。"""
    with patch("app.get_steam_games", return_value=([
        {
            "platform": "Steam",
            "id": "1145360",
            "name": "Hades",
            "edition": "標準版",
            "image": "https://example.com/hades.jpg",
            "price_twd": 102,
            "price_text": "NT$ 102",
            "original_price_twd": 408,
            "url": "https://store.steampowered.com/app/1145360/",
        }
    ], "")):
        with patch("app.get_xbox_games", return_value=([], "")):
            with patch("app.get_bahamut_articles", return_value=([], "")):
                return client.get("/", query_string=query_string)


def run_checks():
    application.app.config["TESTING"] = True
    client = application.app.test_client()

    response = Mock(status_code=200)
    response.json.return_value = {"items": [video_item(1, "離線測試 &amp; 教學")]}
    with patch.dict(os.environ, {"YOUTUBE_API_KEY": TEST_KEY}):
        with patch("requests.get", return_value=response):
            page = offline_page_get(client, {"keyword": "ha"})
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "離線測試 &amp; 教學" in html
    assert 'href="https://www.youtube.com/watch?v=mockvideo01"' in html
    assert 'src="https://i.ytimg.com/vi/mockvideo01/mqdefault.jpg"' in html
    assert 'src="https://www.youtube-nocookie.com/embed/mockvideo01"' in html
    assert "Hades" in html and "NT$ 102" in html
    print("PASS Y01 首頁解析並顯示影片標題、縮圖、連結與嵌入播放器，同時保留其他來源")

    for keyword in ["ha", "黑神話", "  新手遊戲  "]:
        (videos, error), request = api_case(keyword, {"items": [video_item(1)]})
        assert videos == [{
            "video_id": "mockvideo01",
            "title": "離線測試影片 1",
            "thumbnail": "https://i.ytimg.com/vi/mockvideo01/mqdefault.jpg",
            "url": "https://www.youtube.com/watch?v=mockvideo01",
            "embed_url": "https://www.youtube-nocookie.com/embed/mockvideo01",
        }]
        assert not error
        args, kwargs = request.call_args
        assert args == ("https://youtube.googleapis.com/youtube/v3/search",)
        assert kwargs["params"] == {
            "part": "snippet", "q": keyword.strip() + " 遊戲攻略",
            "type": "video", "maxResults": 5, "order": "relevance",
        }
        assert kwargs["headers"] == {"X-Goog-Api-Key": TEST_KEY}
        assert "key" not in kwargs["params"]
        assert kwargs["timeout"] == 10 and kwargs["allow_redirects"] is False
    print("PASS Y02 中英部分關鍵字、攻略導向、影片類型、五筆參數與安全請求邊界")

    (videos, error), _ = api_case("ha", {"items": [video_item(n) for n in range(1, 8)]})
    assert not error and len(videos) == 5
    assert [video["title"] for video in videos] == [f"離線測試影片 {n}" for n in range(1, 6)]
    print("PASS Y03 七筆回應只保留原順序前五筆")

    channel = {"id": {"kind": "youtube#channel", "channelId": "offline-channel"}, "snippet": {"title": "離線頻道"}}
    (videos, error), _ = api_case("ha", {"items": [video_item(1), video_item(1), channel, video_item(2)]})
    assert not error and len(videos) == 2
    assert videos[1]["url"] == "https://www.youtube.com/watch?v=mockvideo02"
    print("PASS Y04 排除重複與非影片項目")

    (videos, error), _ = api_case("ha", {"items": [video_item(1, "測試 &#39;新手&#39; &amp; 攻略", include_thumb=False)]})
    assert not error and videos[0]["title"] == "測試 '新手' & 攻略"
    assert videos[0]["thumbnail"] == "https://i.ytimg.com/vi/mockvideo01/mqdefault.jpg"
    print("PASS Y05 HTML 字元還原為原標題文字，缺縮圖時補預設合法縮圖網址")

    for keyword in ["", "   ", "\t\n"]:
        result, request = api_case(keyword, {"items": [video_item(1)]})
        assert result == ([], "") and request.call_count == 0
    print("PASS Y06 空白輸入不發 API 請求")

    for key in ["", "   "]:
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": key}), patch("requests.get") as request:
            videos, error = application.get_youtube_videos("ha")
            assert not videos and "尚未設定" in error and request.call_count == 0
            html = offline_page_get(client, {"keyword": "ha"}).get_data(as_text=True)
            assert "尚未設定" in html and "Hades" in html
            assert request.call_count == 0
    print("PASS Y07 缺少設定不連外，其他來源仍可使用")

    (videos, error), _ = api_case("ha", {"items": []})
    assert videos == [] and error == ""
    response.json.return_value = {"items": []}
    with patch.dict(os.environ, {"YOUTUBE_API_KEY": TEST_KEY}), patch("requests.get", return_value=response):
        html = offline_page_get(client, {"keyword": "ha"}).get_data(as_text=True)
    assert "查無相關 YouTube 影片" in html
    print("PASS Y08 空結果顯示無影片提示，與 API 錯誤區分")

    for exception, word in [(requests.Timeout(TEST_KEY), "逾時"), (requests.ConnectionError(TEST_KEY), "連線")]:
        (videos, error), _ = api_case("ha", {}, exception=exception)
        assert not videos and word in error and TEST_KEY not in error
    print("PASS Y09 連線與逾時錯誤轉為固定訊息")

    for reason in ["quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded"]:
        payload = {"error": {"message": TEST_KEY, "errors": [{"reason": reason}]}}
        (videos, error), _ = api_case("ha", payload, status=403)
        assert not videos and "額度或使用限制" in error and TEST_KEY not in error
    (videos, error), _ = api_case("ha", {}, status=429, json_error=True)
    assert not videos and "額度或使用限制" in error
    print("PASS Y10 額度／速率限制及非 JSON 的 429 都有提示")

    for status in [400, 403, 500, 503, 302]:
        (videos, error), _ = api_case("ha", {"error": {"message": TEST_KEY}}, status=status)
        assert not videos and "請求失敗" in error and TEST_KEY not in error
    print("PASS Y11 API 拒絕、伺服器錯誤及轉址不回傳原始錯誤")

    for payload in [None, [], {}, {"items": None}, {"items": {}}, {"items": [None]}, {"items": [{"id": "bad"}]}]:
        (videos, error), _ = api_case("ha", payload)
        assert not videos and "格式" in error
    (videos, error), _ = api_case("ha", {}, json_error=True)
    assert not videos and "格式" in error
    print("PASS Y12 無效 JSON／結構不冒充查無影片")

    for item in [video_item(1, "   "), {"id": {"kind": "youtube#video", "videoId": 'bad"><id'}, "snippet": {"title": "測試"}}]:
        (videos, error), _ = api_case("ha", {"items": [item]})
        assert not videos and "格式" in error
    print("PASS Y13 無效影片 ID 或空標題安全處理")

    output = StringIO()
    for failure in [requests.ConnectionError(TEST_KEY), requests.Timeout(TEST_KEY)]:
        with patch.dict(os.environ, {"YOUTUBE_API_KEY": TEST_KEY}), patch("requests.get", side_effect=failure):
            with redirect_stdout(output), redirect_stderr(output):
                page = offline_page_get(client, {"keyword": "ha"})
        html = page.get_data(as_text=True)
        assert page.status_code == 200 and "Hades" in html
        assert TEST_KEY not in html and TEST_KEY not in output.getvalue()
    print("PASS Y14 YouTube 異常不阻斷其他來源，假金鑰不進入頁面或輸出")

    response.json.return_value = {"items": [video_item(1, '<script>alert("offline")</script>')]}
    with patch.dict(os.environ, {"YOUTUBE_API_KEY": TEST_KEY}), patch("requests.get", return_value=response):
        html = offline_page_get(client, {"keyword": "ha"}).get_data(as_text=True)
    assert "<script>" not in html and "&lt;script&gt;" in html
    assert "YouTube" in html and "https://www.youtube.com/t/terms" in html
    assert "https://policies.google.com/privacy" in html
    print("PASS Y15 API 標題仍由 Jinja2 跳脫，來源與政策連結可見")
    print("15/15 OFFLINE PASS（明確模擬 API 回應，非真實 YouTube 測試）")


if __name__ == "__main__":
    run_checks()
