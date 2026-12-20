# GameGuide 最新學習狀態：完整功能版（待統一教學與測驗）

更新：2026-12-20（Asia/Taipei）。使用者已通過 YouTube 無金鑰人工驗收 T01～T04，並明確要求「先不要教我，全部做完再教我」。目前所有網站核心程式已完成，**以下新觀念皆為「待教學、待理解確認」，均不可標記為已理解**。原階段 0（8/8）與離線 `get_games()`（1/1）已通過紀錄完整保留於後方。

## 待統一教學與測驗清單（依序一題一題進行）

1. **來源失敗隔離與多回傳值**：`videos, error = get_youtube_videos(keyword)` 與四個來源各自獨立顯示（含先前保留的 YouTube 理解題）。
2. **環境變數與金鑰保護**：`os.environ.get("YOUTUBE_API_KEY", "")`、為何用 Header 不放網址、為何不寫進程式碼或 Git。
3. **HTTP 請求與官方／商店 JSON API**：`requests.get()`、`params`、`headers`、`timeout`、HTTP 狀態碼與 `.json()` 字典／串列解析（涵蓋 Steam、Xbox 與 YouTube）。
4. **資料清洗與防呆邏輯**：分轉元（`final / 100`）、排除重複（`set`）、排除訂閱制 0 元（`RemediationRequired`）、嚴格區分「免費遊玩」與「查無價格」。
5. **資料分析（同版本價差比較）**：`normalize_game_name()`、`extract_edition()`、`compare_prices()` 如何確保只比較相同遊戲與版本並計算價差。
6. **真正的網頁爬蟲與 HTML 解析**：`robots.txt` 檢查、`BeautifulSoup(html, "html.parser")`、`select()`／`select_one()` 如何從巴哈姆特 HTML 擷取標題、哈啦板與連結，以及「API 串接 vs 網頁爬蟲」的差別。
7. **前端模板安全與手機友善 CSS**：Jinja2 自動跳脫（防 XSS）、`<details>` 搭配 `youtube-nocookie.com` 嵌入播放、CSS Grid 與 `@media` 響應式版面。
8. **自動化測試觀念**：離線模擬測試（`unittest.mock.patch`）vs 本機 HTTP 測試 vs 真實來源檢查腳本的差別。
9. **LINE 聊天機器人與公開部署**：Webhook（`POST /callback`）、HMAC-SHA256 簽章驗證（`X-Line-Signature`）、Reply API vs Push API 免費差異、四來源平行查詢（`ThreadPoolExecutor`）與 Render 雲端環境變數部署。

---

# GameGuide 最新學習：YouTube 官方 API 搜尋 MVP

日期：2026-12-15。使用者暫緩 Steam，授權先開發 YouTube。以下是本輪提供的程式碼教學與待學內容，**不是使用者已理解的紀錄**；原階段 0 的 8/8、補教歷程及 get_games() 1/1 仍維持已通過並保留於後方。

## 檔案與資料流程

- app.py：新增 get_youtube_videos(keyword)，用 Requests 呼叫官方 API，回傳影片清單與錯誤提示；home() 保留原遊戲搜尋，再獨立取得影片結果。
- templates/index.html：原模擬遊戲區塊保留，新增 YouTube 的標題、連結、錯誤與無結果提示；來源與隱私說明清楚分開。
- requirements.txt：增列既有 Requests 直接依賴，沒有安裝新框架。
- tests/test_youtube.py：模擬 HTTP 回應，實際執行解析與模板；兩套原測試清空測試 key，避免意外連外。check_youtube_live.py 另用於有 key 時的一次真實請求，沒有 key 會 SKIP。

資料流程：表單 keyword → 原遊戲搜尋 → get_youtube_videos(keyword) → 檢查空白／環境變數 → 官方 search.list → JSON → 影片清單與錯誤提示 → Jinja2 的獨立來源區塊。API 失敗只產生 YouTube 提示，保留已算好的遊戲結果。

## 重要語法與概念（已說明、待確認）

```python
api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
if not api_key:
    return [], "YouTube 查詢尚未設定，遊戲搜尋仍可使用。"
```

os.environ 是程式啟動環境中的設定；金鑰像服務通行證，由後端使用，不交給 HTML。這裡 get() 找不到設定就給空字串，先回傳提示，不發請求。README 提供不回顯的本機輸入，不需要把真實值寫成程式碼。

```python
youtube_videos, youtube_error = get_youtube_videos(keyword)
```

一個函式回傳兩項結果，左側分別接收影片清單與錯誤文字。像分別向遊戲櫃台與影片櫃台問資料，影片櫃台暫停服務，不會收走遊戲櫃台已給你的清單。

Requests 的 params 負責編碼搜尋參數；type=video 限定影片、maxResults=5 請求最多五筆，程式也在解析後限制五筆。使用「關鍵字 遊戲攻略」由 YouTube 排相關性，不在本機硬寫遊戲名。Header 傳送 key，timeout 限制等待時間，不跟隨轉址避免憑證轉送。

try／except 將連線與逾時轉為固定提示；HTTP 狀態與 API reason 另判斷額度或請求錯誤。回應格式錯誤不能當成正常零結果。set 用影片 ID 去重；for 解析結果，len() 與 break 限制數量；html.unescape 還原標題字元，Jinja2 仍負責安全跳脫，不使用 safe。

## 測試與學習界線

新功能先在舊首頁缺少影片標題時失敗，再完成實作。現有證據為 YouTube 離線 15/15、原搜尋 10/10、本機 HTTP 6/6；真實 API 因未設定 key 為 LIVE SKIP，不能記通過，也不能用假影片當真實內容。API 串接是透過官方資料介面取得 JSON，這次沒有網頁爬蟲或 HTML 解析；原爬蟲課程需求仍保留。

尚待學習確認：環境變數、HTTP 參數與 Header、JSON 字典／串列解析、例外處理、來源失敗隔離、離線 mock 與真實測試的差別。不得只憑本輪說明或自動測試推定全部已理解。

## 本輪唯一理解題

如果 YouTube API 查詢失敗，原本的遊戲搜尋結果應該一起消失，還是繼續顯示？

狀態：待回答。人工驗收與 ChatGPT 完整教學尚待完成，不建立正式功能 Commit，不自動進入下一功能。回覆此題後只更新其涵蓋的理解範圍；其餘概念仍須教學確認。

---

# 已完成的離線重構學習歷史（完整保留）

# GameGuide 最新學習：離線 get_games() 重構驗收完成

日期：2026-12-15（Asia/Taipei）。本節為最新學習結果；後方的待答題、離線調查、階段 0 補教與測驗歷程完整保留為歷史。

## 本次已完成的關卡

| 項目 | 結果與證據 |
|---|---|
| Codex 基線測試 | 本次結案重跑 10/10 PASS，結束碼 0 |
| Codex 本機 HTTP 測試 | 本次結案重跑 6/6 HTTP PASS，結束碼 0 |
| 使用者人工操作 | ha、ii、minecraft，3/3 通過；依使用者回報與 Notion ChatGPT 紀錄 |
| 自訂函式教學 | ChatGPT 已完成 def、return、函式呼叫與首頁分工說明 |
| get_games() 理解測驗 | 回答 A，正確：呼叫函式取得遊戲資料，不是啟動 Flask；本次 1/1 通過 |

Notion 紀錄將人工操作的 A 與之後理解題 Q2 的 A 分開確認，本機同樣保留兩項證據，不把同一個回答同時計成兩項驗收。這次函式理解通過不擴張為 Steam 爬蟲、API 或其他尚未測驗觀念已理解。

## 已確認理解與範圍

def 定義自訂函式；return 將遊戲清單交回呼叫處；`all_games = get_games()` 呼叫函式並接收資料。首頁仍負責原有關鍵字篩選與模板顯示，網站啟動由原有 __main__ 條件中的 app.run() 負責。get_games() 目前只有原兩筆模擬資料，不連外、不代表已取得真實 Steam 資料。

階段 0 原有人工 6/6、教學及理解 8/8，與其兩次 Git Commit 補教等紀錄均保持原狀；本次離線重構以另一次人工 3/3、函式教學及理解 1/1 結案，兩次關卡不混算。

使用者已授權本次檢查通過後建立獨立重構 Commit；不再重問已通過題目或 Q1～Q11。版本與同步回執見 PROGRESS.md、結案回覆及 Notion 最新紀錄。完成版本保存後停止，等待使用者指示。

---

# 離線準備學習歷史（完整保留，非目前待答狀態）

# GameGuide 最新學習：Steam 串接前的離線函式準備

日期：2026-12-15。使用者確認學校網路封鎖後，指示先進行其他可做項目；本輪僅抽取 get_games()，不將模擬資料稱為 Steam 真實結果。

## 本輪已提供的教學（理解待確認）

- app.py：get_games() 集中回傳原兩筆模擬資料；home() 呼叫函式後，繼續原有篩選、五筆上限及模板傳值。
- tests/test_stage0.py：用 Python 內建 unittest.mock.patch 在測試期間暫時替換資料函式，保留實際路由與模板；測試後恢復。較先前修改程式語法樹的方式更容易理解。
- README、PROGRESS、HANDOFF 與本檔：同步離線成果、來源待查事項與待答題；Notion 目前待補。

重要程式：

```python
def get_games():
    # 目前只回傳既有模擬資料；Steam 真實來源仍待確認。
    return [
        {"name": "Hades", "price": "NT$ 599"},
        {"name": "Hades II", "price": "NT$ 899"}
    ]

# 下列呼叫位於 home() 內：
all_games = get_games()
```

def 是替一組工作取名字；return 將做好的結果交回呼叫的位置。像首頁向資料櫃台要清單，get_games() 將清單交回，首頁再負責篩選與顯示。函式內目前沒有網路請求，也不負責 app.run()。

資料流程：瀏覽器 keyword → home() → get_games() 回傳模擬串列 → 原有篩選與 [:5] → render_template → HTML。測試先驗證資料函式尚未接入時第九組失敗，再完成重構，最後基線 10/10、HTTP 6/6 通過；通過不代表使用者已理解。

來源觀念：robots 規則、服務使用條款與技術上能否連線是不同檢查；目前仍需確認 Steam 允許的資料取得方法。未執行實際價格 API 或網頁爬蟲，也未完成相關教學。

## 本輪唯一理解題

在 `all_games = get_games()` 中，get_games() 是回傳遊戲資料，還是啟動 Flask 網站？

狀態：待回答；本輪人工驗收也待回報。原階段 0 的 8/8 及所有補教歷程維持已通過，沒有因本輪新增待答題而倒退，也沒有將八項以外觀念自動記為通過。Notion 本輪因網路問題未同步，待補範圍見 PROGRESS.md。

---

# 階段 0 學習歷史（完整保留）

# GameGuide 階段 0 結案學習紀錄

更新：2026-12-15（Asia/Taipei）。本節為最新結果；後方初始化時的待答與未驗收狀態完整保留為歷史，不再視為階段 0 未完成。證據為使用者本次結案指示，以及 Notion 同頁「階段 0｜ChatGPT 人工驗收與學習」至「學習 08 通過與結案交接」的實際紀錄；Codex 未冒稱參與先前 ChatGPT 教學。

## 本階段最終成果

- 使用者人工驗收 T01～T06：6/6 通過（使用者回報，Notion 有相同紀錄）。
- ChatGPT 教學：8/8 完成；理解測驗：8/8 最終通過，進度 100%。
- Codex 本次重新執行既有測試：基線 10/10、實際 HTTP 6/6 通過。
- 三項關卡已達成；本次僅辦理文件與首個本機 Git 版本結案，等待使用者另行同意下一階段。

## 八項理解測驗與補充教學歷程

| 項目 | 回答與補充教學紀錄 | 最終結果 |
|---|---|---|
| 01 Python 啟動保護 | 回答 B：import app 不會執行受 __main__ 條件保護的 app.run() | 首次通過 |
| 02 Git 版本控制 | 回答 B：只有 git init，尚無正式提交版本 | 首次通過 |
| 03 Git Commit | 首答 A（兩檔都提交）未通過；第一次補教後答 C（只有 app.py）仍未通過；第二次補教改為逐指令追蹤與填空，回答 index.html 通過 | 經兩次補充教學後通過 |
| 04 .gitignore | 初次表示不知道；補教「忽略清單不是秘密內容」後，補答「不會」：尚未追蹤且已忽略的 .venv 不被普通 git add . 納入 | 補充教學與重新測驗後通過 |
| 05 自動化測試 | 回答「失敗」：實際搜尋結果與預期不符時測試應失敗 | 首次通過 |
| 06 HTTP 狀態碼 | 回答 B：HTTP 200 並顯示查無遊戲，不表示網站發生錯誤 | 首次通過 |
| 07 專案文件管理 | 首答 A（README.md）未通過；補教使用說明與學習筆記的差異，補答 LEARNING（完整檔名 LEARNING.md）通過 | 補充教學與重新測驗後通過 |
| 08 AI 交接機制 | 回答 B：只有自動測試通過，人工驗收與教學未完成時不可進入下一主要功能 | 首次通過 |

Git Commit 的兩次補充教學分別對應：原先只 git add app.py，普通 commit 只保存 app.py 的暫存內容；第一次補測改成 git add README.md，應只保存 README.md，使用者仍誤答 app.py；第二次補測改成 git add index.html，使用者填答 index.html 才通過。未暫存的修改仍保留在工作目錄。以上並非全部一次答對。

## 結案範圍與後續界線

本階段已理解啟動保護、Git／Commit、忽略規則、自動化測試、HTTP 狀態碼、文件分工與 AI 交接。舊紀錄中其他基礎題（例如切片、for-else、get_games()）若沒有新回答證據，仍不額外推定通過；它們不屬於這次八項結案測驗。get_games() 依舊未實作，不因結案新增。

Git 首次缺少提交身分，已由使用者提供姓名並確認 email；僅用於本次提交，不更動全域設定。HTTP 重測最初兩次遇 WinError 10048，因 5001 已有 python app.py 監聽；使用者停止後，同一測試原檔重新執行即 6/6 通過，未改程式或強制終止既有服務。失敗與排除過程見 PROGRESS.md。

本次不重新提問已通過的八題，也不重新訪談 Q1～Q11。正式版本識別與最終工作目錄狀態由結案回報、Notion 後續回執及 `git log -1` 查驗；本檔隨結案版本保存。

---

# 初始化學習快照（完整保留，非最新結案狀態）

# GameGuide 學習紀錄

更新：2026-12-15（Asia/Taipei）。學習狀態與程式測試分開記錄。AI 寫出程式、測試通過或提供說明，都不代表使用者理解通過。

## 目前關卡

階段 0：AI 協作環境建置。AI 已完成現況檢查與測試；人工驗收、階段 0 教學理解題尚待使用者回覆，尚未建立正式 Git 版本。不得進入下一主要功能。

上一個教學位置為 get_games()，Notion 操作 150 只提供了定義與呼叫教學，未取得實作或回答證據；本機目前仍無此函式。本次不提前新增。

## 有回答證據的既有觀念

| 觀念 | 證據與確認範圍 |
|---|---|
| print()、.venv、--version | 本機舊 PROGRESS：能判斷文字輸出；各專題自己的工具盒；.venv 是資料夾名；版本檢查用途 |
| Dictionary 的鍵 | Notion 124：回答 A，"price" 是欄位名稱，右側 price 是變數 |
| 依鍵讀取值 | Notion 127：回答 B，game_data["price"] 取得價格 |
| List 搭配 Dictionary | Notion 129：回答 B，五個各代表遊戲的字典是五筆遊戲 |
| for 迴圈 | Notion 132：回答 B，五筆資料會迴圈五次 |
| render_template 傳值 | Notion 134：回答 A，將後端遊戲資料傳給模板 |
| Jinja2 迴圈 | Notion 136：回答 B，五筆資料產生五個結果 p 標籤 |
| Jinja2 if | Notion 140：回答「不會？」，空字串會略過結果區 |
| in 與 lower() | Notion 142：回答 A，"had" 包含於 "Hades II".lower() |
| 部分名稱篩選 | Notion 144：回答 B，ii 僅匹配 Hades II |

以上依既有紀錄回溯，非本次重新測驗。Notion 操作 149 有五筆顯示截圖驗證、150 有清理後兩筆的文字回報，屬實作證據，不等同切片概念測驗通過。

## 仍待確認

- VS Code 解譯器選擇用途：舊本機文件留有待答題；此次已檢查實際環境，但不藉此推定使用者理解。
- # 註解作用：本機舊紀錄未單獨確認。
- [:5]：Notion 145 提出五／八筆題，146 明記尚未回答，後續沒有概念答題證據。
- Jinja2 for-else：無資料時提示已操作成功，未取得理解題回答證據。
- get_games() 的 def、return 與呼叫：Notion 150 已介紹，尚未實作或測驗通過。
- 階段 0 的 Git、.gitignore、requirements.txt、啟動保護與測試隔離：本次提供說明，仍待確認。

## 階段 0 教學內容（已提供，未驗收）

檔案用途：AGENTS.md 是協作規則；README.md 是操作手冊；PROGRESS.md 是進度與證據；CHATGPT_HANDOFF.md 是接續摘要；本檔是學習紀錄。requirements.txt 是重建環境所需的套件清單，不是目前電腦所有套件的名冊。Git 是版本存檔工具，初始化像建立相簿，commit 才是保存一張版本照片；這次還沒保存第一個正式版本。

app.py 只新增啟動保護：

```python
if __name__ == "__main__":
    print("GameGuide 專案已準備好！")
    app.run(port=5001)
```

直接執行 app.py 時，Python 將 __name__ 設為 "__main__"，因此啟動網站；測試以 import app 借用程式時，__name__ 是 "app"，略過這段。像店家手冊：閱讀手冊不會自動打開店門，直接執行開店流程才開門。此修改使測試可匯入 app，沒有新增搜尋功能。

現有資料流程：瀏覽器表單 → GET 的 keyword → request.args.get() → strip() → home() 的兩筆模擬資料 → lower() 與 in 篩選 → append() → [:5] → render_template() → Jinja2 的 if／for／else → HTML 回到瀏覽器。這是本機模擬搜尋，沒有連到 Steam。

test_stage0.py 使用 Flask test_client，不需要先開網站；十組檢查包含七筆資料的獨立記憶體副本。因資料仍在 home() 內，使用 Python 內建 AST 替換測試副本的資料，避免為測試先重構功能；這是測試輔助技術，本階段不用逐行學會。test_http_stage0.py 另實際啟動網站並發出六次本機 HTTP 請求，結束後停止自建子程序。

排錯紀錄：Git 首次初始化遇沙箱寫入限制，改走工具權限審核後成功；中文測試輸出最初亂碼，改用 -X utf8 後正常；分開啟動與請求時首次 HTTP 逾時，原因未確認，改以同一腳本控制生命週期及直接 HTTPConnection 後通過，網站未因此重寫。VS Code 導覽快捷鍵未生效造成未儲存誤輸入，已用編輯選單復原，沒有儲存該誤輸入。

## 爬蟲與 API 的後續區分

- HTTP 請求：向網站或服務發送請求、接收回應；本次僅請求本機 Flask。
- API：依服務提供的資料介面取得結構化資料；本次未串接。
- 網頁爬蟲與 HTML 解析：下載網頁，再從 HTML 找出欄位；本次未實作外站爬蟲。
- 資料清洗：統一格式、去重與排除雜訊；目前只做搜尋輸入 strip() 及名稱比對，沒有完整清洗流程。
- 資料分析：對整理好的資料計算價差等結果；本次尚未進行。

## 本次唯一理解題

如果測試用 `import app` 載入程式，`if __name__ == "__main__":` 裡面的 `app.run()` 會執行嗎？

狀態：待回答，未標記通過。使用者回答後只更新此題涵蓋的知識；答錯先重講。不在此時另提出第二題。

## 人工驗收與接續

依 README.md 在 VS Code 整合式終端機啟動並操作頁面，回報實際結果；目前待完成。收到正確理解題回答只代表該題通過，還須確認人工驗收與剩餘教學缺口，不能直接宣稱整階段學習完成。三項關卡完成後建立本機 Git 正式版本，再等待使用者同意接續。
