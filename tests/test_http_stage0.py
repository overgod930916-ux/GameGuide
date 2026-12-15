"""實際啟動 app.py 並測試本機 HTTP；只停止本測試建立的子程序。"""

from http.client import HTTPConnection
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

    process = subprocess.Popen(
        [sys.executable, "-X", "utf8", "app.py"],
        cwd=project_root,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )
    try:
        ready = False
        for attempt in range(30):
            if process.poll() is not None:
                break
            with socket.socket() as connection:
                connection.settimeout(0.2)
                if connection.connect_ex(("127.0.0.1", 5001)) == 0:
                    ready = True
                    break
            time.sleep(0.1)
        assert ready, "伺服器未就緒；請查看下方啟動輸出"

        cases = [(None, 0), ("ha", 2), ("HADES", 2), ("ii", 1), ("minecraft", 0), ("   ", 0)]
        for keyword, expected in cases:
            path = "/" if keyword is None else "/?" + urlencode({"keyword": keyword})
            connection = HTTPConnection("127.0.0.1", 5001, timeout=3)
            try:
                connection.request("GET", path)
                response = connection.getresponse()
                html = response.read().decode("utf-8")
                assert response.status == 200
                assert html.count("：NT$ ") == expected
                if keyword == "minecraft":
                    assert "查無符合的遊戲，請嘗試其他關鍵字。" in html
                if keyword is None or not keyword.strip():
                    assert "搜尋結果（模擬資料）" not in html
                print(f"HTTP PASS keyword={keyword!r} status={response.status} rows={expected}")
            finally:
                connection.close()
        print("6/6 HTTP PASS")
    finally:
        if process.poll() is None:
            process.terminate()
        output, _ = process.communicate(timeout=5)
        print("--- 本測試子程序的實際輸出 ---")
        print(output)


if __name__ == "__main__":
    run_checks()
