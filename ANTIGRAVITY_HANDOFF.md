# GameGuide 遊戲指南｜Antigravity 接手

移交快照 2026-12-20（台北時間） · **目前只等本人回報 T01～T04。** 若已收到後續回報，依 [進度紀錄](PROGRESS.md) 最新一筆接續，不重做已過關的項目。

## 給接手助理的第一則指令

> 請用繁體中文接手 GameGuide。讀取 GEMINI.md 指定的文件及實際程式。先簡述目前能做什麼、哪項還沒驗證，給我無金鑰啟動方式及 T01～T04 回報格式，然後等我操作。若我已回報，從該結果往下接。首次接手只讀，不改檔、不呼叫外部 API、不提交、不開發新功能。

## 現在要做的人工驗收

使用原專案資料夾。開啟新的 PowerShell 終端機，以下指令只讓這次啟動的 Python 忽略金鑰，原終端機設定不變。VS Code 與 Antigravity 的 PowerShell 均可使用。

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
.\.venv\Scripts\python.exe -X utf8 -c "import os, runpy; os.environ.pop('YOUTUBE_API_KEY', None); runpy.run_path('app.py', run_name='__main__')"
```

開啟 [本機首頁](http://127.0.0.1:5001/)。逐次輸入並按搜尋。結束時在原終端機按 Ctrl+C。若 5001 已被占用，先確認是否有自己啟動的舊網站，不停止不明程序。

| 案例 | 輸入 | 遊戲區 | YouTube 區 |
|---|---|---|---|
| T01 | 空白 | 不顯示結果區 | 不顯示影片區 |
| T02 | `ha` | Hades、Hades II，標示模擬資料 | YouTube 查詢尚未設定，遊戲搜尋仍可使用。 |
| T03 | `ii` | 只有 Hades II | 同 T02 |
| T04 | `minecraft` | 查無符合的遊戲，請嘗試其他關鍵字。 | 同 T02，沒有假影片 |

**只請使用者回報一次**　A 全部符合／B 部分失敗（編號、實際畫面）／C 無法啟動（遮蔽敏感資訊的錯誤訊息）。

- B 或 C 先重現、說明原因，僅修正相關問題，重測並請本人再驗。尚無回報就保留待辦。
- A 只通過無金鑰畫面。先教兩個區塊怎麼分開運作，再問 [LEARNING.md](LEARNING.md) 的原題「如果 YouTube API 查詢失敗，原本的遊戲搜尋結果應該一起消失，還是繼續顯示？」問完停下。答錯換例子重講。後續分次確認環境變數、請求參數與 Header、JSON、例外處理、模擬與真實測試。
- 之後依 [README.md](README.md) 由本人在本機不回顯地設定環境變數。確認可連網與額度後才在同一終端機執行 `.\.venv\Scripts\python.exe -X utf8 tests\check_youtube_live.py hades`。有設定會發一次真實請求。SKIP 不算通過。用一般的 `.\.venv\Scripts\python.exe -X utf8 app.py` 啟動有金鑰版，親自核對標題、相關性、最多五部及連結。零筆不能證明連結可用。遇收費先停。

## 目前成果與程式位置

目標是輸入部分遊戲名稱，在同一頁查看遊戲價格、教學影片和攻略。每個來源各自最多五筆，缺少資料就照實顯示。使用簡單函式、條件和迴圈，沿用 Flask、Jinja2 與 Requests。

| 位置 | 接手時要知道的事 |
|---|---|
| [app.py](app.py) | `home()` 讀取 GET 的 keyword，去首尾空白、不分大小寫比對部分名稱並取前五筆。`get_games()` 只有 Hades、Hades II 兩筆模擬價格，尚無即時比價或錯字容忍。 |
| 同檔的 `get_youtube_videos()` | 空白或缺金鑰時不發請求。否則以「關鍵字＋遊戲攻略」呼叫官方 search.list，Header 傳金鑰、逾時 10 秒、不跟隨轉址。檢查回應、依影片 ID 去重，回傳影片清單與錯誤文字。 |
| [首頁模板](templates/index.html) | 分別顯示遊戲、影片標題及連結。無結果和服務錯誤分開，影片失敗仍可顯示遊戲。保留 Jinja2 跳脫及來源提示。[CSS](static/style.css) 目前只有預留註解。 |
| [依賴](requirements.txt) | 本機 .venv 實測 Python 3.12.10、Flask 3.1.3、Requests 2.34.2。沿用現成環境，無須重裝。新機才參照 README 建環境。 |

## Git 與測試基準

原工作區 `master`，HEAD `79fed8e`，無遠端，暫存區空白。階段 0（`cdc2abc`）人工 6/6、理解 8/8。離線 get_games（`79fed8e`）人工 3/3、理解 1/1。兩者已結案，成績不沿用至 YouTube。

移交前已有 9 個修改檔，包括四份說明文件 README、PROGRESS、CHATGPT_HANDOFF、LEARNING，以及 app.py、requirements.txt、templates/index.html、tests/test_stage0.py、tests/test_http_stage0.py。**另有兩個未追蹤測試** [test_youtube.py](tests/test_youtube.py) 和 [check_youtube_live.py](tests/check_youtube_live.py)。只還原 HEAD 會漏掉 YouTube 功能與測試。直接使用原資料夾，勿重設、清除或覆蓋工作區。

2026-12-20 Codex 在原目錄重跑下列指令。請在網站停止時執行最後一項，測試會自行啟動及關閉本機伺服器。

```powershell
git status --short --branch
git log -3 --oneline
git diff --cached --name-only
git remote
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 tests/test_stage0.py
.\.venv\Scripts\python.exe -X utf8 tests/test_youtube.py
.\.venv\Scripts\python.exe -X utf8 tests/test_http_stage0.py
```

依賴正常，原搜尋 10/10、YouTube 模擬回應 15/15、本機 HTTP 6/6。12/15 真實 API 檢查因無金鑰跳過，12/20 移交未執行真實查詢。尚缺本人驗收、理解測驗與真實影片驗證。未建立 YouTube 正式版本。

## 之後的界線

- 沿用 [AGENTS.md](AGENTS.md) V1.0。Antigravity 接續原工程、測試和教學工作，使用者保留決策與驗收。不要假設能存取原對話、外掛或其他帳號。重大架構、更換來源、付費或破壞性操作先取得同意。
- Steam 暫緩。Xbox、同款同版本的新台幣價差、YouTube 縮圖與嵌入、巴哈姆特爬蟲、CSS 都待後續同意。缺價格不能當免費。官方 JSON API 不算 HTML 爬蟲，仍須保留真正且允許的網頁擷取。網站完成後才處理 LINE 圖文選單、手機版及 HTTPS 部署。首版不做聊天查詢。
- 每輪保留執行位置、指令、成果、失敗與修正，更新進度、教學、交接及必要的操作說明。原 [Notion 頁](https://www.notion.so/43694d7b694281009a7af01c34dbdf4b) 在移交時顯示已刪除。上次本機記載同步到 195，本次自 196 起先存本機。原頁恢復後先核對末筆再補記。不要擅自還原、換頁或寫入憑證。
