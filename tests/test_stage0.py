"""階段 0 的搜尋基線驗證；不連外，也不修改 app.py 的模擬資料。"""

from pathlib import Path
import sys
from unittest.mock import patch

# 直接執行 tests 內的檔案，也能匯入專案根目錄的 app.py。
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app import app


def search(client, keyword):
    response = client.get("/", query_string={"keyword": keyword})
    assert response.status_code == 200, response.status_code
    return response.get_data(as_text=True)


def check_results(html, expected_names):
    # 價格列與名稱均來自既有兩筆模擬資料。
    assert html.count("：NT$ ") == len(expected_names), html
    for name in expected_names:
        assert f"<p>{name}：NT$ " in html, html


def run_checks():
    app.config["TESTING"] = True
    client = app.test_client()
    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "GameGuide 遊戲指南" in html
    assert "搜尋結果（模擬資料）" not in html
    assert "查無符合的遊戲" not in html
    print("PASS 01 首頁 HTTP 200，未搜尋時隱藏結果與無資料提示")

    check_results(search(client, "ha"), ["Hades", "Hades II"])
    print("PASS 02 部分關鍵字 ha 顯示兩筆")
    check_results(search(client, "HADES"), ["Hades", "Hades II"])
    print("PASS 03 HADES 搜尋不分大小寫")
    check_results(search(client, "ii"), ["Hades II"])
    print("PASS 04 ii 只顯示 Hades II，排除 Hades")

    html = search(client, "minecraft")
    check_results(html, [])
    assert "查無符合的遊戲，請嘗試其他關鍵字。" in html
    print("PASS 05 無符合資料時顯示提示")

    for keyword in ["", "   ", "\t\n"]:
        html = search(client, keyword)
        check_results(html, [])
        assert "搜尋結果（模擬資料）" not in html
        assert "查無符合的遊戲" not in html
    print("PASS 06 空字串、空格、換行皆不顯示結果區")

    check_results(search(client, "  ha  "), ["Hades", "Hades II"])
    print("PASS 07 去除搜尋字串首尾空白")

    html = search(client, '<script>alert("test")</script>')
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    print("PASS 08 模板將輸入當文字顯示")

    # 測試只暫時替換資料取得函式，保留真正的篩選、五筆上限及模板。
    # 若首頁沒有使用資料函式，此案例會失敗；不會寫入正式檔案。
    fixture_games = []
    for number in range(1, 8):
        fixture_games.append({"name": f"Stage0 Fixture {number}", "price": "測試價格"})
    with patch("app.get_games", return_value=fixture_games):
        fixture_html = search(client, "Stage0 Fixture")
    assert fixture_html.count("：測試價格") == 5
    for number in range(1, 6):
        assert f"Stage0 Fixture {number}：測試價格" in fixture_html
    assert "Stage0 Fixture 6：測試價格" not in fixture_html
    assert "Stage0 Fixture 7：測試價格" not in fixture_html
    print("PASS 09 從資料函式取得七筆符合資料，只渲染前五筆")

    check_results(search(client, "ha"), ["Hades", "Hades II"])
    assert "Stage0 Fixture" not in search(client, "ha")
    print("PASS 10 原始 app 仍維持兩筆，沒有混入測試資料")
    print("10/10 PASS（不代表人工驗收或理解測驗通過）")


if __name__ == "__main__":
    run_checks()
