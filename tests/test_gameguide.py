"""完整離線測試：驗證 Steam、Xbox、同版本價差比較、巴哈姆特網頁爬蟲與首頁整合。"""

import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import Mock, patch

import requests

# 離線測試不載入使用者本機 .env。
os.environ["GAMEGUIDE_SKIP_DOTENV"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import app as application


def make_response(status=200, json_data=None, text="", json_error=False):
    resp = Mock(status_code=status, text=text)
    if json_error:
        resp.json.side_effect = ValueError("invalid json")
    else:
        resp.json.return_value = json_data
    return resp


def test_steam_games():
    search_payload = {
        "items": [
            {
                "id": 1145350,
                "name": "Hades II",
                "price": {"currency": "TWD", "initial": 48800, "final": 29200},
                "tiny_image": "https://example.com/hades2.jpg",
            },
            # 重複 AppID 應被排除。
            {
                "id": 1145350,
                "name": "Hades II",
                "price": {"currency": "TWD", "initial": 48800, "final": 29200},
                "tiny_image": "https://example.com/hades2.jpg",
            },
            # 缺 price 欄位，appdetails 回報免費遊玩。
            {
                "id": 1172470,
                "name": "《Apex 英雄》",
                "tiny_image": "https://example.com/apex.jpg",
            },
            # 缺 price 欄位，appdetails 回報非免費且無價格 -> 必為「查無價格」。
            {
                "id": 3256280,
                "name": "黑神話：天命人",
                "tiny_image": "https://example.com/wukong.jpg",
            },
        ]
    }

    def fake_get(url, params=None, **kwargs):
        if "storesearch" in url:
            return make_response(200, json_data=search_payload)
        if "appdetails" in url:
            appid = params["appids"]
            if appid == "1172470":
                return make_response(200, json_data={"1172470": {"success": True, "data": {"is_free": True}}})
            return make_response(200, json_data={"3256280": {"success": True, "data": {"is_free": False}}})
        raise AssertionError(f"Unexpected URL: {url}")

    with patch("requests.get", side_effect=fake_get):
        games, error = application.get_steam_games("hades")

    assert not error
    assert len(games) == 3
    assert games[0]["name"] == "Hades II"
    assert games[0]["price_twd"] == 292 and games[0]["price_text"] == "NT$ 292"
    assert games[0]["original_price_twd"] == 488
    assert games[0]["url"] == "https://store.steampowered.com/app/1145350/"
    assert games[1]["price_twd"] == 0 and games[1]["price_text"] == "免費遊玩"
    assert games[2]["price_twd"] is None and games[2]["price_text"] == "查無價格"

    # 測試超過 5 筆時只保留前 5 筆。
    seven_items = {
        "items": [
            {
                "id": 100 + i,
                "name": f"Test Game {i}",
                "price": {"currency": "TWD", "initial": 30000, "final": 30000},
                "tiny_image": f"https://example.com/{i}.jpg",
            }
            for i in range(1, 8)
        ]
    }
    with patch("requests.get", return_value=make_response(200, json_data=seven_items)):
        games5, err5 = application.get_steam_games("Test Game")
    assert not err5 and len(games5) == 5

    # 測試逾時錯誤隔離。
    with patch("requests.get", side_effect=requests.Timeout("slow")):
        games_err, err_msg = application.get_steam_games("hades")
    assert games_err == [] and "逾時" in err_msg
    print("PASS G01 Steam 新台幣價格、免費與查無價格區分、去重、五筆上限與錯誤處理")


def test_xbox_games():
    payload = {
        "Products": [
            {
                "ProductId": "9P8DL6W0JBB8",
                "LocalizedProperties": [{
                    "ProductTitle": "Hades",
                    "Images": [{"ImagePurpose": "Poster", "Uri": "//store-images.s-microsoft.com/hades.jpg"}],
                }],
                "DisplaySkuAvailabilities": [{
                    "Sku": {"SkuType": "full"},
                    "Availabilities": [
                        # Game Pass 訂閱制 0 元應被忽略，不可當免費！
                        {
                            "Actions": ["Details", "Purchase"],
                            "RemediationRequired": True,
                            "OrderManagementData": {"Price": {"CurrencyCode": "TWD", "ListPrice": 0.0, "MSRP": 0.0}},
                        },
                        {
                            "Actions": ["Details", "Purchase"],
                            "RemediationRequired": None,
                            "OrderManagementData": {"Price": {"CurrencyCode": "TWD", "ListPrice": 859.0, "MSRP": 859.0}},
                        },
                    ],
                }],
            },
            # 重複名稱（不同 ID）應被去重。
            {
                "ProductId": "9P8DL6W0JBB9",
                "LocalizedProperties": [{"ProductTitle": "Hades", "Images": []}],
                "DisplaySkuAvailabilities": [],
            },
            # 商店補位的無關遊戲應被過濾掉。
            {
                "ProductId": "9NBLGGH57GGB",
                "LocalizedProperties": [{"ProductTitle": "Emoji Pets", "ShortDescription": "可愛寵物", "Images": []}],
                "DisplaySkuAvailabilities": [{
                    "Sku": {"SkuType": "full"},
                    "Availabilities": [{
                        "Actions": ["Purchase"],
                        "RemediationRequired": None,
                        "OrderManagementData": {"Price": {"CurrencyCode": "TWD", "ListPrice": 0.0, "MSRP": 0.0}},
                    }],
                }],
            },
            # 只有訂閱制 0 元、沒有單買價 -> 必為「查無價格」，不可當免費！
            {
                "ProductId": "9PCR3Z2MSM4X",
                "LocalizedProperties": [{"ProductTitle": "Hades 豪華版", "Images": []}],
                "DisplaySkuAvailabilities": [{
                    "Sku": {"SkuType": "full"},
                    "Availabilities": [{
                        "Actions": ["Purchase"],
                        "RemediationRequired": True,
                        "OrderManagementData": {"Price": {"CurrencyCode": "TWD", "ListPrice": 0.0, "MSRP": 0.0}},
                    }],
                }],
            },
        ]
    }
    with patch("requests.get", return_value=make_response(200, json_data=payload)):
        games, error = application.get_xbox_games("hades")

    assert not error
    assert len(games) == 2
    assert games[0]["name"] == "Hades"
    assert games[0]["price_twd"] == 859 and games[0]["price_text"] == "NT$ 859"
    assert games[0]["image"] == "https://store-images.s-microsoft.com/hades.jpg"
    assert games[0]["url"] == "https://www.xbox.com/zh-TW/games/store/-/9P8DL6W0JBB8"
    assert games[1]["name"] == "Hades 豪華版"
    assert games[1]["edition"] == "豪華版"
    assert games[1]["price_twd"] is None and games[1]["price_text"] == "查無價格"

    # 測試真正免費遊戲（無需訂閱即可 0 元購買）。
    free_payload = {
        "Products": [{
            "ProductId": "9FREEGAME123",
            "LocalizedProperties": [{"ProductTitle": "Emoji Pets", "Images": []}],
            "DisplaySkuAvailabilities": [{
                "Sku": {"SkuType": "full"},
                "Availabilities": [{
                    "Actions": ["Purchase"],
                    "RemediationRequired": None,
                    "OrderManagementData": {"Price": {"CurrencyCode": "TWD", "ListPrice": 0.0, "MSRP": 0.0}},
                }],
            }],
        }]
    }
    with patch("requests.get", return_value=make_response(200, json_data=free_payload)):
        free_games, err_free = application.get_xbox_games("emoji")
    assert not err_free and len(free_games) == 1
    assert free_games[0]["price_twd"] == 0 and free_games[0]["price_text"] == "免費遊玩"
    print("PASS G02 Xbox 新台幣價格、排除訂閱 0 元、去重、過濾不相關項目與免費識別")


def test_price_comparison():
    steam_games = [
        {"name": "Hades", "edition": "標準版", "price_twd": 102, "price_text": "NT$ 102", "url": "https://s/1"},
        {"name": "Hades II", "edition": "標準版", "price_twd": 499, "price_text": "NT$ 499", "url": "https://s/2"},
        {"name": "Hades II Original Soundtrack", "edition": "原聲帶", "price_twd": 112, "price_text": "NT$ 112", "url": "https://s/3"},
        {"name": "Minecraft Legends", "edition": "標準版", "price_twd": 1099, "price_text": "NT$ 1,099", "url": "https://s/4"},
        {"name": "Unpriced Game", "edition": "標準版", "price_twd": None, "price_text": "查無價格", "url": "https://s/5"},
    ]
    xbox_games = [
        {"name": "Hades", "edition": "標準版", "price_twd": 859, "price_text": "NT$ 859", "url": "https://x/1"},
        {"name": "Hades II", "edition": "標準版", "price_twd": 499, "price_text": "NT$ 499", "url": "https://x/2"},
        {"name": "Minecraft Legends 豪華版", "edition": "豪華版", "price_twd": 559, "price_text": "NT$ 559", "url": "https://x/3"},
        {"name": "Unpriced Game", "edition": "標準版", "price_twd": 500, "price_text": "NT$ 500", "url": "https://x/4"},
    ]
    comparisons = application.compare_prices(steam_games, xbox_games)
    assert len(comparisons) == 2
    assert comparisons[0]["name"] == "Hades"
    assert comparisons[0]["cheaper_platform"] == "Steam"
    assert comparisons[0]["price_diff"] == 757
    assert comparisons[1]["name"] == "Hades II"
    assert comparisons[1]["cheaper_platform"] == "價格相同"
    assert comparisons[1]["price_diff"] == 0
    print("PASS G03 同款同版本價差比較（不跨版本、不比原聲帶、查無價格不比較）")


def test_bahamut_scraper():
    sample_html = """
    <html><body>
    <table class="search_table">
      <tr><td>
        <p class="search_title"><a href="//forum.gamer.com.tw/G2.php?bsn=35739&amp;sn=1">[公告] 黑帝斯板規</a></p>
        <p>【黑帝斯 哈啦板】板規說明</p>
      </td></tr>
      <tr><td>
        <p class="search_title"><a href="//forum.gamer.com.tw/G2.php?bsn=35739&amp;sn=57">【攻略】Hades 新手流派與武器教學</a></p>
        <p>【黑帝斯 哈啦板】新手入坑攻略</p>
      </td></tr>
      <tr><td>
        <p class="search_title"><a href="//forum.gamer.com.tw/G2.php?bsn=35739&amp;sn=57">【攻略】Hades 新手流派與武器教學</a></p>
        <p>【黑帝斯 哈啦板】重複項目</p>
      </td></tr>
      <tr><td>
        <p class="search_title"><a href="//forum.gamer.com.tw/G2.php?bsn=35739&amp;sn=54">【心得】Hades 破關心得整理</a></p>
        <p>【黑帝斯 哈啦板】心得分享</p>
      </td></tr>
      <tr><td>
        <p class="search_title"><a href="//forum.gamer.com.tw/G2.php?bsn=99999&amp;sn=99">【閒聊】無關遊戲雜談</a></p>
        <p>【其他 哈啦板】今天天氣不錯</p>
      </td></tr>
    </table>
    </body></html>
    """
    with patch("requests.get", return_value=make_response(200, text=sample_html)):
        articles, error = application.get_bahamut_articles("Hades")

    assert not error
    assert len(articles) == 2
    assert articles[0]["title"] == "【攻略】Hades 新手流派與武器教學"
    assert articles[0]["url"] == "https://forum.gamer.com.tw/G2.php?bsn=35739&sn=57"
    assert articles[0]["board"] == "黑帝斯 哈啦板"
    assert articles[1]["title"] == "【心得】Hades 破關心得整理"

    # 測試巴哈姆特連線失敗隔離。
    with patch("requests.get", side_effect=requests.ConnectionError("net down")):
        err_articles, err_msg = application.get_bahamut_articles("Hades")
    assert err_articles == [] and "連線失敗" in err_msg
    print("PASS G04 巴哈姆特 BeautifulSoup HTML 解析、優先攻略心得、排除板規與重複、錯誤隔離")


def test_homepage_integration_and_isolation():
    application.app.config["TESTING"] = True
    client = application.app.test_client()

    # 空白首頁不呼叫任何外部來源。
    with patch("requests.get") as req:
        resp = client.get("/")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)
        assert "style.css" in html
        assert "同版本新台幣價格比較" not in html
        assert req.call_count == 0

    # 單一來源（Steam）失敗時，Xbox、YouTube、巴哈姆特仍正常顯示。
    xbox_sample = [{
        "platform": "Xbox", "id": "9P8DL6W0JBB8", "name": "Hades", "edition": "標準版",
        "image": "https://example.com/xbox.jpg", "price_twd": 859, "price_text": "NT$ 859",
        "original_price_twd": None, "url": "https://www.xbox.com/zh-TW/games/store/-/9P8DL6W0JBB8",
    }]
    baha_sample = [{
        "title": "【攻略】Hades 新手教學",
        "url": "https://forum.gamer.com.tw/G2.php?bsn=35739&sn=57",
        "board": "黑帝斯 哈啦板",
    }]
    with patch("app.get_steam_games", return_value=([], "Steam 連線失敗，請確認網路後再試。")), \
         patch("app.get_xbox_games", return_value=(xbox_sample, "")), \
         patch("app.get_youtube_videos", return_value=([], "YouTube 查詢尚未設定，其他來源仍可使用。")), \
         patch("app.get_bahamut_articles", return_value=(baha_sample, "")):
        resp = client.get("/", query_string={"keyword": "Hades"})
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert "Steam 連線失敗" in html
    assert "NT$ 859" in html
    assert "【攻略】Hades 新手教學" in html

    # XSS 跳脫檢查。
    with patch("app.get_steam_games", return_value=([], "")), \
         patch("app.get_xbox_games", return_value=([], "")), \
         patch("app.get_youtube_videos", return_value=([], "")), \
         patch("app.get_bahamut_articles", return_value=([], "")):
        xss_html = client.get("/", query_string={"keyword": '<script>alert(1)</script>'}).get_data(as_text=True)
    assert "<script>" not in xss_html and "&lt;script&gt;" in xss_html
    print("PASS G05 首頁四來源整合、單一來源錯誤隔離、CSS 載入與 XSS 安全跳脫")


def test_load_local_env():
    with tempfile.TemporaryDirectory() as tmpdir:
        env_file = Path(tmpdir) / ".env"
        # 模擬 PowerShell 5.1 的 UTF-8 BOM 格式，確認仍可正確解析且不覆蓋既有變數。
        env_file.write_text(
            "# 測試註解\nTEST_DOTENV_KEY=fake-local-value\nEXISTING_DOTENV_KEY='ignored'\n",
            encoding="utf-8-sig",
        )
        with patch.dict(os.environ, {"EXISTING_DOTENV_KEY": "keep-me"}, clear=False):
            os.environ.pop("GAMEGUIDE_SKIP_DOTENV", None)
            os.environ.pop("TEST_DOTENV_KEY", None)
            application.load_local_env(env_file)
            assert os.environ.get("TEST_DOTENV_KEY") == "fake-local-value"
            assert os.environ.get("EXISTING_DOTENV_KEY") == "keep-me"
            os.environ.pop("TEST_DOTENV_KEY", None)
        # 恢復離線測試隔離旗標。
        os.environ["GAMEGUIDE_SKIP_DOTENV"] = "1"
    print("PASS G06 本機 .env 載入（支援 UTF-8 BOM、不覆蓋既有環境變數）")


def run_checks():
    test_steam_games()
    test_xbox_games()
    test_price_comparison()
    test_bahamut_scraper()
    test_homepage_integration_and_isolation()
    test_load_local_env()
    print("6/6 GAMEGUIDE OFFLINE PASS（完整離線單元與整合測試）")


if __name__ == "__main__":
    run_checks()
