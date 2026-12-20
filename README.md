# GameGuide 遊戲指南｜完整功能版操作與部署說明

更新：2026-12-20（Asia/Taipei）。依使用者最新指示，已連續完成 Steam 價格、Xbox 價格、同版本新台幣價差比較、YouTube 縮圖與嵌入播放、巴哈姆特網頁爬蟲、手機友善 CSS 美化與完整測試，留待使用者統一人工驗收與教學。下方歷次說明完整保留為歷史。

## 目前完整功能

- **Steam 台灣商店（最多 5 筆）**：即時查詢新台幣售價、特價原價、封面圖與商店連結；透過 `appdetails` 嚴格區分「免費遊玩」與「查無價格」。
- **Xbox 台灣商店（最多 5 筆）**：透過微軟公開目錄 API 查詢新台幣單買售價、封面圖與商店連結；自動排除訂閱制 0 元項目、去重與過濾無關推薦。
- **同版本新台幣價差比較**：清洗遊戲名稱與辨識版本（標準版、豪華版、原聲帶、升級包等），只在相同遊戲、相同版本且兩平台皆有數字價格時計算價差並標示較便宜平台；查無價格不強制比較。
- **YouTube 攻略影片（最多 5 部）**：使用官方 `search.list` 優先搜尋遊戲攻略，顯示縮圖、原標題連結與 `youtube-nocookie.com` 頁面內嵌入播放；需本機設定 `YOUTUBE_API_KEY`。
- **巴哈姆特攻略文章（最多 5 篇，真正的網頁爬蟲）**：使用 `requests` + `BeautifulSoup` 解析巴哈姆特精華區公開搜尋 HTML（符合 `acg.gamer.com.tw/robots.txt`），優先呈現攻略、心得與新手教學，附來源哈啦板標記與文章連結。
- **單一來源失敗隔離與手機友善介面**：任一平台查詢失敗或未設定金鑰，其餘平台仍可正常使用；[static/style.css](static/style.css) 採響應式（RWD）設計，手機與電腦皆易讀。

## 快速啟動（VS Code / PowerShell）

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 app.py
```

在瀏覽器開啟 `http://127.0.0.1:5001/`，結束時按 `Ctrl+C`。

若希望之後每次啟動都自動帶入 `YOUTUBE_API_KEY`（免重複貼上），可在本機執行一次以下不回顯指令，將金鑰存進已被 `.gitignore` 排除的 `.env`（範本見 `.env.example`）：

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
$k = Read-Host '貼上你的 YouTube API Key（畫面不顯示字元）' -AsSecureString
"YOUTUBE_API_KEY=" + [System.Net.NetworkCredential]::new('', $k).Password | Set-Content -Path '.env' -Encoding UTF8
Remove-Variable k
```

存好後，以後只要執行 `.\.venv\Scripts\python.exe -X utf8 app.py`，程式便會自動讀取本機 `.env`。請勿將 `.env` 加入 Git 或貼到聊天室。

新環境重建方式（本機既有 `.venv` 已含全部依賴，毋須重裝）：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 完整測試指令

### 1. 離線自動化測試（不連外、不消耗 API 額度）

請先停止手動啟動的 Flask 網站，避免 `5001` 埠被占用：

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
.\.venv\Scripts\python.exe -X utf8 tests\test_stage0.py
.\.venv\Scripts\python.exe -X utf8 tests\test_youtube.py
.\.venv\Scripts\python.exe -X utf8 tests\test_gameguide.py
.\.venv\Scripts\python.exe -X utf8 tests\test_http_stage0.py
```

### 2. 真實來源檢查（需連外網路）

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
.\.venv\Scripts\python.exe -X utf8 tests\check_live_sources.py Hades
.\.venv\Scripts\python.exe -X utf8 tests\check_live_sources.py 黑神話
```

若本終端機已設定 `YOUTUBE_API_KEY`，此腳本會同時檢查真實 YouTube 查詢；未設定時會顯示 `LIVE SKIP`，不影響 Steam、Xbox、價差比較與巴哈姆特檢查。

## 公開 HTTPS 部署到 Render（免費方案）與 LINE 官方聊天機器人整合步驟

依使用者最新指示，本專案已同時支援 **網頁版（`/`）** 與 **LINE 官方聊天機器人 Webhook（`POST /callback`）**，並備妥 [render.yaml](render.yaml) 與 `/health` 健康檢查路由。

### 步驟 A：將程式碼安全放上 GitHub（由使用者本人操作）

1. 先確認 `.env` 不在 Git 追蹤清單中（[.gitignore](.gitignore) 已自動排除 `.env`）。
2. 在 [GitHub](https://github.com/) 建立一個新的 Repository（例如 `GameGuide`）。
3. 確認本機已完成 Git 提交後，由本人推送到自己的 GitHub Repository（**絕不將 `.env` 或任何金鑰推送上去**）。

### 步驟 B：在 Render 免費部署（免綁信用卡）

1. 登入 [Render](https://render.com/)（可直接用 GitHub 登入）。
2. 點右上角 **New + → Web Service**（或 **Blueprint** 直接讀取 [render.yaml](render.yaml)），選擇你的 `GameGuide` 倉庫。
3. 確認設定：
   - **Runtime**：`Python 3`
   - **Instance Type**：`Free`（完全免費）
   - **Build Command**：`pip install -r requirements.txt gunicorn`
   - **Start Command**：`gunicorn app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60`
   - **Health Check Path**：`/health`
4. 在 **Environment Variables** 填入：
   - `YOUTUBE_API_KEY`：你的 YouTube API 金鑰
   - `LINE_CHANNEL_SECRET`：下方步驟 C 取得的 Channel secret
   - `LINE_CHANNEL_ACCESS_TOKEN`：下方步驟 C 取得的 Channel access token
   - `PUBLIC_BASE_URL`：部署完成後 Render 給你的網址（例如 `https://gameguide-xxxx.onrender.com`，不加結尾斜線）
5. 按 **Deploy Web Service**，等狀態變綠燈 `Live`，先用瀏覽器打開 `https://你的網址/health` 看到 `OK` 即部署成功。

### 步驟 C：設定 LINE 官方聊天機器人（免費 Reply API）

1. 前往 [LINE Official Account Manager](https://manager.line.biz/) 建立官方帳號，並在「設定 → Messaging API」點 **啟用 Messaging API**（建立 Provider 與 Channel）。
2. 在同一頁「設定 → 回應設定」中：
   - **Webhook**：設為 **開啟**
   - **自動回應訊息**：設為 **關閉**（避免官方預設文字干擾機器人）
3. 前往 [LINE Developers Console](https://developers.line.biz/console/)，點進剛剛建立的 Messaging API Channel：
   - 在 **Basic settings** 複製 **Channel secret** → 填進 Render 的 `LINE_CHANNEL_SECRET`
   - 在 **Messaging API** 最下方點 **Issue** 產生 **Channel access token (long-lived)** → 填進 Render 的 `LINE_CHANNEL_ACCESS_TOKEN`
   - 在 **Messaging API → Webhook settings** 填入 Webhook URL：
     `https://你的Render網址/callback`
   - 開啟 **Use webhook**，點 **Verify** 看到 **Success** 即連線成功！
4. 掃描同一頁的 QR Code 加自己的官方帳號好友，在聊天室傳送 `Hades` 或 `黑神話`，就能直接收到 Steam／Xbox 新台幣比價、YouTube 影片與巴哈姆特攻略回覆！

---

# GameGuide｜YouTube 影片查詢 MVP（最新操作說明）

更新：2026-12-15。Steam 暫緩，本次只加入 YouTube 官方 API 的影片搜尋。下方原操作說明完整保留為歷史快照，衝突處以本節、PROGRESS.md 最新紀錄為準。

## 目前功能與限制

- 原遊戲搜尋與兩筆模擬價格維持原樣，仍明示模擬資料。
- 同一關鍵字另查 YouTube，優先搜尋遊戲攻略，最多五部，顯示原標題與影片連結。中英及部分關鍵字由 YouTube 搜尋能力處理，不在本機硬編碼遊戲或以片名子字串排除結果。
- 空白不發 API 請求。缺金鑰、連線／逾時、API／額度異常各有提示，遊戲搜尋繼續顯示。無結果與服務錯誤分開呈現。
- 本輪已完成離線自動化驗證；**未設定金鑰，真實 YouTube API 測試未執行**。離線 fixture 只在 tests，不會作為網站的備用影片。
- 本次不加縮圖、嵌入、其他來源或全面美化；人工驗收與教學仍待完成，尚未建立功能 Commit。

## 環境與啟動

沿用 Windows、VS Code、Python 3.12.10、Flask 3.1.3；加入直接依賴 Requests 2.34.2，該套件已在 .venv 內，這次無安裝新套件。沒有加入 Google SDK、dotenv 或其他框架。

在 VS Code 開啟 C:\Users\yuten\Desktop\GameGuide，選「終端機 → 新增終端機」，使用 PowerShell：

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -X utf8 app.py
```

瀏覽 http://127.0.0.1:5001/ ，結束時在原終端機按 Ctrl+C。尚未設定金鑰也能啟動與測試遊戲；輸入非空關鍵字時，YouTube 區塊會提示尚未設定。

新環境才需先建立 .venv，再安裝：`.\.venv\Scripts\python.exe -m pip install -r requirements.txt`。本次未重新安裝或測試全新環境。

## 申請並設定 API Key（由使用者在本機操作）

公開影片搜尋可使用 API Key，不需要 OAuth 登入使用者帳號；依據 [YouTube 認證文件](https://developers.google.com/youtube/data/guides/authentication)。

1. 開啟 [Google Cloud Console](https://console.cloud.google.com/)，建立或選取自己的 GameGuide 專案。
2. 在「API 和服務 → 程式庫」啟用 **YouTube Data API v3**。
3. 到「憑證 → 建立憑證 → API 金鑰」。若流程要求付費或啟用帳單，先停止，不開通付費服務。
4. 編輯金鑰的 API 限制，只允許 **YouTube Data API v3**。這是 Python 後端請求，不能使用瀏覽器 HTTP referrer 限制；若使用 IP 限制，須填實際對外 IP。[官方金鑰限制說明](https://docs.cloud.google.com/api-keys/docs/add-restrictions-api-keys)
5. 在準備啟動 Flask 的 VS Code PowerShell，以以下方式輸入金鑰。輸入不回顯，真實值不出現在指令文字或歷史中；不要把金鑰貼進聊天、檔案或截圖。

```powershell
Set-Location 'C:\Users\yuten\Desktop\GameGuide'
$youtubeSecret = Read-Host '輸入 YouTube API Key（不回顯）' -AsSecureString
$env:YOUTUBE_API_KEY = [System.Net.NetworkCredential]::new('', $youtubeSecret).Password
Remove-Variable youtubeSecret
.\.venv\Scripts\python.exe -X utf8 app.py
```

環境變數只套用這個終端機及其子程序，未寫入 .env 或永久設定；關閉終端機後須重新輸入。停止 Flask 後，可用 `Remove-Item Env:\YOUTUBE_API_KEY -ErrorAction SilentlyContinue` 清除本終端機的值。不要用 echo、print 或環境清單顯示金鑰。

目前官方預設 search.list 有獨立每日 100 次呼叫額度，每次消耗此 bucket 的 1 單位，實際配額以自己的 Console 為準；請避免反覆重新整理。參考 [官方額度表](https://developers.google.com/youtube/data/determine_quota_cost)。程式每次非空搜尋最多發一次 API 請求，沒有自動重試或分頁。

## 可重現測試：離線與真實分開

先停止手動啟動的 Flask，避免 HTTP 測試的 5001 埠被占用。在專案根目錄執行：

```powershell
.\.venv\Scripts\python.exe -X utf8 tests\test_stage0.py
.\.venv\Scripts\python.exe -X utf8 tests\test_youtube.py
.\.venv\Scripts\python.exe -X utf8 tests\test_http_stage0.py
```

本輪結果：原搜尋 10/10、YouTube **15/15 OFFLINE PASS**、本機 HTTP 6/6，皆結束碼 0。離線測試只替換 HTTP 邊界，實際執行解析、篩選與模板。回歸測試會清空／移除測試環境中的 YouTube key，避免意外連外；不修改你原本終端機的金鑰。HTTP 測試只關閉自己啟動的子程序。

網路允許且同一終端機已設定 key 時，以下腳本才會發送一次真實請求：

```powershell
.\.venv\Scripts\python.exe -X utf8 tests\check_youtube_live.py hades
```

本輪實際顯示 **LIVE SKIP：未設定金鑰**，沒有發送真實 API 請求。SKIP 不代表通過；LIVE FAIL 也不可記為成功。腳本只輸出固定狀態與筆數，不輸出金鑰、原始回應或例外。即使 LIVE PASS，仍須人工檢查影片標題、連結與相關性；若回應零筆，該次不能驗證有影片的顯示。

## 人工驗收清單

| 情況 | 預期 |
|---|---|
| 首頁／空白 | 不顯示結果區、不發 API 請求 |
| 無 key 搜尋 ha | 原遊戲兩筆；YouTube 顯示尚未設定 |
| 無 key 搜尋 ii／minecraft | 原遊戲一筆／查無遊戲；YouTube 提示不阻斷頁面 |
| 有效 key 與允許的網路 | 搜尋英文、中英文部分名稱，YouTube 顯示最多五部真實影片與可點擊連結；原遊戲結果獨立顯示 |
| API 連線／額度錯誤 | 只在 YouTube 區塊提示，原遊戲搜尋仍可用 |
| YouTube 確實回傳空清單 | 顯示查無相關影片，不能把錯誤當成空結果 |

後兩類若暫時無法安全重現，參照離線測試證據，不應為驗收刻意用完額度或繞過學網。人工驗收未完成的項目須維持待辦。

## 資料使用、程式與接續

get_youtube_videos(keyword) 位於 app.py，回傳影片清單與固定錯誤提示；使用環境變數金鑰、X-Goog-Api-Key Header、10 秒 timeout、不跟隨轉址。請求為 part=snippet、type=video、maxResults=5、order=relevance，q 為輸入去首尾空白後加「遊戲攻略」。保留來源順序，去重後最多五筆。只解碼 HTML 字元表示法，不改寫標題；Jinja2 仍跳脫顯示文字。

查詢字詞會傳送給 YouTube；程式不另存影片結果，不使用登入／追蹤 cookie。本機開發伺服器及既有 print(keyword) 會顯示搜尋存取紀錄。網頁已放入 YouTube 條款與 Google 隱私連結及上述使用說明。參考 [search.list](https://developers.google.com/youtube/data/reference/rest/v3/search/list?hl=zh-TW)、[系統參數](https://docs.cloud.google.com/apis/docs/system-parameters)、[開發人員政策](https://developers.google.com/youtube/terms/developer-policies)。

目前沒有真實 API 驗證證據，Header 的實際服務相容性與校網可用性仍待真實測試。不得改用爬取 YouTube 頁面或關閉連線保護來替代。本次等待人工驗收與 ChatGPT 教學，進度及 Notion 範圍見 PROGRESS.md。

---

# 先前操作說明（歷史完整保留；最新功能以上節為準）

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
