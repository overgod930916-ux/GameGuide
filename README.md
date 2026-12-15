# GameGuide 遊戲指南

網路爬蟲課程小專題，採 AI 分階段自主開發、人工驗收與程式碼教學。最新狀態見 PROGRESS.md；協作規範見 AGENTS.md；學習與接續資料見 LEARNING.md、CHATGPT_HANDOFF.md。

## 目前可使用的功能

- Flask 搜尋表單以 GET 傳送 keyword；Jinja2 顯示結果。
- 英文部分名稱搜尋、不分大小寫、忽略首尾空白。
- 查無資料提示、未搜尋或純空白不顯示結果區、最多五筆。
- 目前只有 Hades、Hades II 兩筆**模擬資料**；價格並非 Steam 或 Xbox 真實售價。

2026-12-15 離線準備：已將這兩筆資料抽成 app.py 的 get_games()，首頁呼叫函式後沿用原有搜尋。Steam 真實串接尚未完成；學校網路封鎖與資料存取規範仍待處理，調查及待補 Notion 紀錄見 PROGRESS.md。

後續目標為 Steam／Xbox 新台幣價格與相同版本比較、YouTube 影片、巴哈姆特攻略、資料整理分析、CSS 美化、LINE 官方帳號圖文選單及公開 HTTPS 部署。以上均未在本次新增。

## 開發環境與結構

實測環境（2026-12-15）：Windows、VS Code、Python 3.12.10、專案 .venv、Flask 3.1.3、Jinja2 3.1.6。本機 Git 2.56.0.windows.2。Requests 2.34.2、BeautifulSoup4 4.15.0 已安裝，但現有網站未使用，無須為階段 0 安裝或移除。

```text
GameGuide/
  .git/                       本機 Git（版本紀錄以 git log 查驗）
  .venv/                      現有專用環境（忽略）
  .gitignore                  環境、敏感檔案與暫存排除規則
  AGENTS.md                   AI 協作規範與歷史規範
  README.md                   操作說明
  PROGRESS.md                 最新狀態與歷史操作紀錄
  CHATGPT_HANDOFF.md           ChatGPT 接續摘要與舊快照
  LEARNING.md                 教學、測驗及理解狀態
  app.py                      Flask、模擬資料與搜尋路由
  requirements.txt            現有直接依賴
  templates/index.html        Jinja2 搜尋介面
  static/style.css            尚只有用途註解
  tests/test_stage0.py         搜尋及獨立七筆資料的基線測試
  tests/test_http_stage0.py    實際啟動網站的 HTTP 測試
```

## 安裝與啟動

在 VS Code 選「檔案 → 開啟資料夾」，開啟 C:\Users\yuten\Desktop\GameGuide，再選「終端機 → 新增終端機」，使用 PowerShell。

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip check
```

目前環境已存在且檢查通過，毋須重建。只有新電腦尚無 .venv 時，先在專案根目錄執行 `python -m venv .venv`。只有新環境或缺少依賴時才安裝：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

上述安裝指令為重建步驟，本次沒有執行安裝。正式啟動：

```powershell
.\.venv\Scripts\python.exe -X utf8 app.py
```

看到 `Running on http://127.0.0.1:5001` 後，在瀏覽器開啟 http://127.0.0.1:5001/ 。終端機保持開啟；結束時在該終端機按 Ctrl+C。修改程式後先停止再重新啟動，目前未開啟 debug 自動重載。這是本機開發網站，尚未部署。

## 人工驗收

| 操作 | 預期 |
|---|---|
| 首頁未搜尋 | 不顯示結果區或查無資料提示 |
| ha | Hades 與 Hades II，共兩筆，明示模擬資料 |
| HADES | 同樣兩筆 |
| ii | 只有 Hades II |
| minecraft | 查無符合的遊戲，請嘗試其他關鍵字。 |
| 三個空格 | 不顯示結果區 |
| 首尾有空格的 ha | 仍顯示兩筆 |

執行後回報實際成功項目或錯誤文字；AI 的測試不能代替此項。不要修改 app.py 加入測試遊戲。

## 可重現測試

同一個專案資料夾，在 VS Code 整合式 PowerShell 執行：

```powershell
.\.venv\Scripts\python.exe -X utf8 tests\test_stage0.py
```

應顯示 `10/10 PASS`。包含暫時以七筆獨立資料替換 get_games()、經真正路由與模板只顯示前五筆的測試；測試後恢復原函式，不寫回 app.py。既有 `print(keyword)` 會使測試輸出穿插關鍵字，屬目前程式行為。

先停止手動啟動的 Flask，再執行：

```powershell
.\.venv\Scripts\python.exe -X utf8 tests\test_http_stage0.py
```

應顯示 `6/6 HTTP PASS`；此腳本實際啟動 app.py、請求本機網站，最後只停止自己建立的子程序。5001 被占用時會停止測試，不會關閉既有服務。不得同時執行兩份 HTTP 測試。

本次測試透過 Codex 命令工具執行，未宣稱已在 VS Code 終端機執行。`-X utf8` 避免 Windows 輸出編碼造成中文亂碼。

## Git 與已知限制

- Git 分支 master；階段 0 人工驗收 6/6、教學與理解測驗 8/8 已通過。本次結案以 `chore: complete GameGuide phase 0 initialization` 保存首個本機正式版本，實際提交結果以 `git log -1`、PROGRESS.md 與結案回報為準；沒有遠端，不自行推送。
- .gitignore 保護 .venv、快取、.env、常見金鑰／憑證、私人設定與暫存；提交前仍需檢查清單。Git 初始化本身不產生可還原版本，須成功 commit 才保存選定變更。
- get_games() 已實作，目前只回傳原有模擬資料；尚未連外。測試用 Python 內建 unittest.mock.patch 暫時替換此函式，保留真正篩選與模板，沒有把 fixture 放入正式資料。
- 只有英文名稱子字串比對；中文別名、類型、相關性排序、去重與多來源錯誤隔離仍待開發。
- 未取得正式遊戲售價、圖片、商店或攻略資料。CSS 檔只有註解，模板尚未載入該樣式。
- 未在乾淨新建的虛擬環境重裝；本次驗證針對現有 .venv。
- 未測試真實外部來源、手機介面、LINE 或部署；不得將本階段結果延伸為以上功能完成。

Notion 延用：[GameGuide｜開發操作與學習紀錄](https://www.notion.so/43694d7b694281009a7af01c34dbdf4b)。同步範圍與人工／學習關卡以 PROGRESS.md 最新紀錄為準。
