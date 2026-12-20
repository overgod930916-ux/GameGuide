"""離線測試：驗證 LINE 聊天機器人 Webhook 簽章、事件處理、文字回覆與健康檢查。"""

import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
from unittest.mock import Mock, patch

# 離線測試不載入使用者本機 .env。
os.environ["GAMEGUIDE_SKIP_DOTENV"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as application

TEST_SECRET = "offline-line-channel-secret"
TEST_TOKEN = "offline-line-access-token"


def make_signature(body_bytes, secret=TEST_SECRET):
    digest = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).digest()
    return base64.b64encode(digest).decode("utf-8")


def post_webhook(client, payload_dict, secret=TEST_SECRET, bad_signature=False, extra_headers=None):
    raw = json.dumps(payload_dict, ensure_ascii=False).encode("utf-8")
    sig = "wrong-signature" if bad_signature else make_signature(raw, secret)
    headers = {"X-Line-Signature": sig, "Content-Type": "application/json"}
    if extra_headers:
        headers.update(extra_headers)
    return client.post("/callback", data=raw, headers=headers)


def run_checks():
    application.app.config["TESTING"] = True
    client = application.app.test_client()

    # 1. 健康檢查路由（供 Render 使用）
    health = client.get("/health")
    assert health.status_code == 200 and health.get_data(as_text=True) == "OK"
    print("PASS L01 /health 健康檢查回傳 HTTP 200 OK")

    # 2. 簽章驗證函式
    sample_body = b'{"events":[]}'
    valid_sig = make_signature(sample_body)
    assert application.verify_line_signature(sample_body, valid_sig, TEST_SECRET) is True
    assert application.verify_line_signature(sample_body, "invalid", TEST_SECRET) is False
    assert application.verify_line_signature(sample_body, valid_sig, "wrong-secret") is False
    print("PASS L02 HMAC-SHA256 簽章驗證正確區分合法與偽造請求")

    # 3. 未設定 LINE_CHANNEL_SECRET 時回傳 503
    with patch.dict(os.environ, {"LINE_CHANNEL_SECRET": "", "LINE_CHANNEL_ACCESS_TOKEN": ""}):
        resp = post_webhook(client, {"events": []})
    assert resp.status_code == 503
    print("PASS L03 未設定 LINE_CHANNEL_SECRET 時拒絕請求（503）")

    # 4. 簽章錯誤回傳 400
    with patch.dict(os.environ, {"LINE_CHANNEL_SECRET": TEST_SECRET, "LINE_CHANNEL_ACCESS_TOKEN": TEST_TOKEN}):
        resp = post_webhook(client, {"events": []}, bad_signature=True)
    assert resp.status_code == 400
    print("PASS L04 簽章錯誤時回傳 400")

    # 5. LINE Developers Console 按「Verify」會送空的 events 清單，應回傳 200 且不發 Reply 請求
    with patch.dict(os.environ, {"LINE_CHANNEL_SECRET": TEST_SECRET, "LINE_CHANNEL_ACCESS_TOKEN": TEST_TOKEN}), \
         patch("requests.post") as mock_post:
        resp = post_webhook(client, {"events": []})
    assert resp.status_code == 200 and mock_post.call_count == 0
    print("PASS L05 LINE 後台 Verify 空事件回傳 200 OK")

    # 6. 加入好友（follow）與「說明」指令回傳歡迎說明，不呼叫遊戲查詢
    with patch.dict(os.environ, {"LINE_CHANNEL_SECRET": TEST_SECRET, "LINE_CHANNEL_ACCESS_TOKEN": TEST_TOKEN}), \
         patch("requests.post", return_value=Mock(status_code=200)) as mock_post, \
         patch("app.fetch_all_sources") as mock_fetch:
        resp_follow = post_webhook(client, {"events": [{"type": "follow", "replyToken": "tok-follow-1"}]})
        resp_help = post_webhook(client, {
            "events": [{"type": "message", "replyToken": "tok-help-1", "message": {"type": "text", "text": "說明"}}]
        })
    assert resp_follow.status_code == 200 and resp_help.status_code == 200
    assert mock_fetch.call_count == 0 and mock_post.call_count == 2
    sent_text = mock_post.call_args.kwargs["json"]["messages"][0]["text"]
    assert "歡迎使用 GameGuide" in sent_text
    print("PASS L06 加入好友與說明指令回傳使用教學，不誤發遊戲查詢")

    # 7. 傳送遊戲關鍵字 Hades -> 整理四來源＋價差＋網頁連結並呼叫 LINE Reply API
    fake_data = {
        "steam_games": [{
            "name": "Hades", "edition": "標準版", "price_twd": 102, "price_text": "NT$ 102",
            "url": "https://store.steampowered.com/app/1145360/",
        }],
        "steam_error": "",
        "xbox_games": [{
            "name": "Hades", "edition": "標準版", "price_twd": 859, "price_text": "NT$ 859",
            "url": "https://www.xbox.com/zh-TW/games/store/-/9P8DL6W0JBB8",
        }],
        "xbox_error": "",
        "comparisons": [{
            "name": "Hades", "edition": "標準版",
            "steam_price_text": "NT$ 102", "xbox_price_text": "NT$ 859",
            "summary": "Steam 較便宜，省下 NT$ 757",
        }],
        "youtube_videos": [{
            "title": "Hades 新手攻略", "url": "https://www.youtube.com/watch?v=mockvideo01",
        }],
        "youtube_error": "",
        "bahamut_articles": [{
            "title": "【攻略】Hades 全流派整理", "board": "黑帝斯 哈啦板",
            "url": "https://forum.gamer.com.tw/G2.php?bsn=35739&sn=57",
        }],
        "bahamut_error": "",
    }
    with patch.dict(os.environ, {
        "LINE_CHANNEL_SECRET": TEST_SECRET,
        "LINE_CHANNEL_ACCESS_TOKEN": TEST_TOKEN,
        "PUBLIC_BASE_URL": "https://gameguide-demo.onrender.com",
    }), patch("app.fetch_all_sources", return_value=fake_data), \
         patch("requests.post", return_value=Mock(status_code=200)) as mock_post:
        resp = post_webhook(client, {
            "events": [{"type": "message", "replyToken": "tok-hades-1", "message": {"type": "text", "text": "Hades"}}]
        })
    assert resp.status_code == 200 and mock_post.call_count == 1
    post_url = mock_post.call_args.args[0]
    post_headers = mock_post.call_args.kwargs["headers"]
    post_json = mock_post.call_args.kwargs["json"]
    assert post_url == "https://api.line.me/v2/bot/message/reply"
    assert post_headers["Authorization"] == f"Bearer {TEST_TOKEN}"
    assert post_json["replyToken"] == "tok-hades-1"
    reply_text = post_json["messages"][0]["text"]
    assert "Steam 較便宜，省下 NT$ 757" in reply_text
    assert "NT$ 102" in reply_text and "NT$ 859" in reply_text
    assert "Hades 新手攻略" in reply_text
    assert "【攻略】Hades 全流派整理" in reply_text
    assert "https://gameguide-demo.onrender.com/?keyword=Hades" in reply_text
    assert TEST_SECRET not in reply_text and TEST_TOKEN not in reply_text
    assert len(reply_text) <= 4800
    print("PASS L07 傳送遊戲關鍵字正確回覆四來源、價差與網頁版連結，且不洩漏金鑰")
    print("7/7 LINE BOT OFFLINE PASS（完整離線 Webhook 與回覆測試）")


if __name__ == "__main__":
    run_checks()
