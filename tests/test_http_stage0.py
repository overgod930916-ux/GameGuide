"""實際啟動 app.py 並測試本機 HTTP（首頁、空白查詢、靜態 CSS）；只停止本測試建立的子程序。"""

from http.client import HTTPConnection
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.parse import urlencode


def run_checks():
    project_root = Path(__file__).resolve().parent.parent
    # 若使用者已啟動網站，先停止測試，避免誤測或停止別人的伺服器。
    with socket.socket() as port_check:
        port_check.bind(("127.0.0.1", 5001))

    # 回歸測試不繼承真實金鑰也不載入本機 .env，避免意外連外或消耗 API 額度。
    test_environment = os.environ.copy()
    test_environment.pop("YOUTUBE_API_KEY", None)
    test_environment["GAMEGUIDE_SKIP_DOTENV"] = "1"
    process = subprocess.Popen(
        [sys.executable, "-X", "utf8", "app.py"],
        cwd=project_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        env=test_environment,
    )
    try:
        ready = False
        for _ in range(30):
            if process.poll() is not None:
                break
            with socket.socket() as connection:
                connection.settimeout(0.2)
                if connection.connect_ex(("127.0.0.1", 5001)) == 0:
                    ready = True
                    break
            time.sleep(0.1)
        assert ready, "伺服器未就緒；請查看下方啟動輸出"

        # 測試不需要外部網路的路由（首頁、空白輸入、靜態樣式表）。
        checks = [
            ("/", "GameGuide 遊戲指南"),
            ("/?" + urlencode({"keyword": "   "}), "GameGuide 遊戲指南"),
            ("/static/style.css", ".site-header"),
        ]
        for path, expected_text in checks:
            connection = HTTPConnection("127.0.0.1", 5001, timeout=5)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                body = response.read().decode("utf-8")
                assert response.status == 200, f"{path} returned {response.status}"
                assert expected_text in body
                if path != "/static/style.css":
                    assert "同版本新台幣價格比較" not in body
                print(f"HTTP PASS path={path!r} status={response.status}")
            finally:
                connection.close()
        print("3/3 HTTP PASS")
    finally:
        if process.poll() is None:
            process.terminate()
        output, _ = process.communicate(timeout=5)
        print("--- 本測試子程序的實際輸出 ---")
        print(output)


if __name__ == "__main__":
    run_checks()
