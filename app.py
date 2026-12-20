import base64
from concurrent.futures import ThreadPoolExecutor
import hashlib
import hmac
from html import unescape
import os
from pathlib import Path
import re
from urllib.parse import urlencode

from bs4 import BeautifulSoup
import flask
import requests


def load_local_env(env_path=None):
    """載入本機 .env 檔案（僅供本機開發使用，不覆蓋已存在的環境變數，也不輸出任何內容）。"""
    if os.environ.get("GAMEGUIDE_SKIP_DOTENV") == "1":
        return
    target = Path(env_path) if env_path else Path(__file__).resolve().parent / ".env"
    if not target.is_file():
        return
    try:
        lines = target.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return
    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


load_local_env()

app = flask.Flask(__name__)

# 一般公開請求使用的標頭，讓目標網站辨識瀏覽器語言為繁體中文。
WEB_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
}

# 辨識遊戲版本的關鍵字對照表（用於避免把不同版本強制比較）。
EDITION_RULES = [
    ("原聲帶", ["original soundtrack", "soundtrack", "ost", "原聲帶", "原聲音樂"]),
    ("升級包", ["upgrade", "升級包", "升級組"]),
    ("擴充內容", ["dlc", "expansion", "season pass", "季票", "擴充", "追加內容", "資料片"]),
    ("終極版", ["ultimate edition", "ultimate", "終極版"]),
    ("豪華版", ["digital deluxe", "deluxe edition", "deluxe", "豪華版"]),
    ("黃金版", ["gold edition", "gold", "黃金版"]),
    ("典藏版", ["collector's edition", "collectors edition", "collector", "典藏版", "珍藏版"]),
    ("年度版", ["game of the year", "goty", "年度版"]),
    ("完全版", ["complete edition", "definitive edition", "complete", "完全版", "決定版"]),
    ("同捆包", ["bundle", "collection", "合輯", "合集", "同捆", "組合包"]),
]

# 巴哈姆特攻略／心得／新手教學優先關鍵字。
GUIDE_KEYWORDS = ("攻略", "心得", "新手", "教學", "指南", "懶人包", "流派", "全成就", "入坑", "開荒")


def format_twd_price(price_twd):
    """將新台幣整數價格轉為顯示文字；查無價格絕不顯示成免費。"""
    if price_twd is None:
        return "查無價格"
    if price_twd == 0:
        return "免費遊玩"
    return f"NT$ {price_twd:,}"


def is_safe_https_url(url):
    """確認圖片或連結為合法的 https 網址。"""
    return isinstance(url, str) and url.startswith("https://")


def normalize_image_url(url):
    """將 // 開頭的網址補上 https:，並檢查是否為安全的 https 網址。"""
    if not isinstance(url, str):
        return ""
    cleaned = url.strip()
    if cleaned.startswith("//"):
        cleaned = "https:" + cleaned
    return cleaned if is_safe_https_url(cleaned) else ""


def extract_edition(name):
    """從遊戲名稱中辨識版本（例如豪華版、原聲帶）；未標示則為標準版。"""
    lowered = name.lower()
    for edition_label, keywords in EDITION_RULES:
        for word in keywords:
            if word in lowered:
                return edition_label
    return "標準版"


def normalize_game_name(name):
    """清洗遊戲名稱，去除書名號、商標符號、版本詞與多餘標點，方便比對同款遊戲。"""
    text = unescape(name).lower()
    # 移除常見商標符號。
    for symbol in ("™", "®", "©"):
        text = text.replace(symbol, "")
    # 移除版本相關字詞，讓基礎遊戲名稱能乾淨比對。
    for _, keywords in EDITION_RULES:
        for word in keywords:
            text = re.sub(re.escape(word), " ", text, flags=re.IGNORECASE)
    # 去除標點符號，只保留中文字、英文字母、數字與空白。
    text = re.sub(r"[^\w\u4e00-\u9fff]+", " ", text)
    return " ".join(text.split())


def split_query_tokens(keyword):
    """將使用者搜尋詞拆成可用來檢查相關性的小寫詞彙清單。"""
    cleaned = re.sub(r"[^\w\u4e00-\u9fff]+", " ", keyword.lower()).strip()
    if not cleaned:
        return []
    return [token for token in cleaned.split() if token]


def is_text_relevant(keyword, text):
    """判斷一段文字是否與搜尋關鍵字有基本關聯，用來排除明顯不相關的補位結果。"""
    lowered_text = text.lower()
    lowered_keyword = keyword.strip().lower()
    if not lowered_keyword:
        return False
    if lowered_keyword in lowered_text:
        return True
    tokens = split_query_tokens(lowered_keyword)
    if not tokens:
        return False
    return all(token in lowered_text for token in tokens)


def get_steam_app_price(app_id):
    """向 Steam appdetails 查詢單一遊戲是否免費或有台灣區新台幣價格。"""
    try:
        response = requests.get(
            "https://store.steampowered.com/api/appdetails",
            params={"appids": str(app_id), "cc": "tw", "l": "tchinese"},
            headers=WEB_HEADERS,
            timeout=6,
        )
        if response.status_code != 200:
            return None, None
        data = response.json()
    except (requests.RequestException, ValueError):
        return None, None

    if not isinstance(data, dict):
        return None, None
    entry = data.get(str(app_id))
    if not isinstance(entry, dict) or not entry.get("success"):
        return None, None
    info = entry.get("data")
    if not isinstance(info, dict):
        return None, None

    if info.get("is_free") is True:
        return 0, None

    overview = info.get("price_overview")
    if isinstance(overview, dict) and overview.get("currency") == "TWD":
        final_cents = overview.get("final")
        initial_cents = overview.get("initial")
        if isinstance(final_cents, (int, float)) and final_cents >= 0:
            final_twd = round(final_cents / 100)
            original_twd = None
            if isinstance(initial_cents, (int, float)) and initial_cents > final_cents:
                original_twd = round(initial_cents / 100)
            return final_twd, original_twd
    return None, None


def get_steam_games(keyword):
    """查詢 Steam 台灣商店（新台幣），回傳 (最多五筆遊戲清單, 錯誤提示)。"""
    keyword = keyword.strip()
    if not keyword:
        return [], ""

    try:
        response = requests.get(
            "https://store.steampowered.com/api/storesearch/",
            params={"term": keyword, "cc": "tw", "l": "tchinese"},
            headers=WEB_HEADERS,
            timeout=10,
        )
    except requests.Timeout:
        return [], "Steam 查詢逾時，請稍後再試。"
    except requests.RequestException:
        return [], "Steam 連線失敗，請確認網路後再試。"

    if response.status_code != 200:
        return [], "Steam 商店目前無法回應，請稍後再試。"

    try:
        data = response.json()
    except ValueError:
        return [], "Steam 回應格式異常，請稍後再試。"

    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return [], "Steam 回應格式異常，請稍後再試。"

    games = []
    seen_ids = set()
    seen_names = set()
    for item in data["items"]:
        if not isinstance(item, dict):
            continue
        app_id = item.get("id")
        name = item.get("name")
        if not isinstance(app_id, int) or app_id <= 0 or not isinstance(name, str) or not name.strip():
            continue

        clean_name = unescape(name).strip()
        dedup_key = clean_name.lower()
        if app_id in seen_ids or dedup_key in seen_names:
            continue
        seen_ids.add(app_id)
        seen_names.add(dedup_key)

        price_twd = None
        original_price_twd = None
        price_info = item.get("price")
        if isinstance(price_info, dict) and price_info.get("currency") == "TWD":
            final_cents = price_info.get("final")
            initial_cents = price_info.get("initial")
            if isinstance(final_cents, (int, float)) and final_cents >= 0:
                price_twd = round(final_cents / 100)
                if isinstance(initial_cents, (int, float)) and initial_cents > final_cents:
                    original_price_twd = round(initial_cents / 100)
        else:
            # storesearch 沒有價格欄位時，透過 appdetails 區分「免費遊玩」與「查無價格」。
            price_twd, original_price_twd = get_steam_app_price(app_id)

        games.append({
            "platform": "Steam",
            "id": str(app_id),
            "name": clean_name,
            "edition": extract_edition(clean_name),
            "image": normalize_image_url(item.get("tiny_image", "")),
            "price_twd": price_twd,
            "price_text": format_twd_price(price_twd),
            "original_price_twd": original_price_twd,
            "url": f"https://store.steampowered.com/app/{app_id}/",
        })
        if len(games) == 5:
            break

    return games, ""


def extract_xbox_image(images):
    """從 Xbox 圖片清單中挑選最適合顯示的封面圖網址。"""
    if not isinstance(images, list):
        return ""
    preferred_purposes = ("Poster", "BoxArt", "BrandedKeyArt", "SuperHeroArt", "Tile", "Logo")
    by_purpose = {}
    fallback = ""
    for img in images:
        if not isinstance(img, dict):
            continue
        uri = normalize_image_url(img.get("Uri", ""))
        if not uri:
            continue
        if not fallback:
            fallback = uri
        purpose = img.get("ImagePurpose")
        if isinstance(purpose, str) and purpose not in by_purpose:
            by_purpose[purpose] = uri

    for purpose in preferred_purposes:
        if purpose in by_purpose:
            return by_purpose[purpose]
    return fallback


def extract_xbox_price(sku_availabilities):
    """從 Xbox 商品項目取出單買的新台幣售價；排除訂閱制的 0 元項目，查無價格回傳 None。"""
    if not isinstance(sku_availabilities, list):
        return None, None

    paid_candidates = []
    free_confirmed = False

    for sku_entry in sku_availabilities:
        if not isinstance(sku_entry, dict):
            continue
        sku = sku_entry.get("Sku", {})
        if isinstance(sku, dict) and sku.get("SkuType") not in (None, "full"):
            continue
        availabilities = sku_entry.get("Availabilities", [])
        if not isinstance(availabilities, list):
            continue

        for availability in availabilities:
            if not isinstance(availability, dict):
                continue
            actions = availability.get("Actions", [])
            if not isinstance(actions, list) or "Purchase" not in actions:
                continue
            # RemediationRequired=True 代表需訂閱（如 Game Pass）才能 0 元取得，不可當免費售價。
            if availability.get("RemediationRequired") is True:
                continue

            order_data = availability.get("OrderManagementData", {})
            if not isinstance(order_data, dict):
                continue
            price_data = order_data.get("Price", {})
            if not isinstance(price_data, dict) or price_data.get("CurrencyCode") != "TWD":
                continue

            list_price = price_data.get("ListPrice")
            msrp = price_data.get("MSRP")
            if not isinstance(list_price, (int, float)) or list_price < 0:
                continue

            price_twd = round(list_price)
            if price_twd > 0:
                original_twd = None
                if isinstance(msrp, (int, float)) and msrp > list_price:
                    original_twd = round(msrp)
                paid_candidates.append((price_twd, original_twd))
            else:
                free_confirmed = True

    if paid_candidates:
        # 若有多組有效單買方案，取價格最低的正式單買價。
        paid_candidates.sort(key=lambda item: item[0])
        return paid_candidates[0]
    if free_confirmed:
        return 0, None
    return None, None


def get_xbox_games(keyword):
    """查詢 Xbox／Microsoft 台灣商店（新台幣），回傳 (最多五筆遊戲清單, 錯誤提示)。"""
    keyword = keyword.strip()
    if not keyword:
        return [], ""

    try:
        response = requests.get(
            "https://displaycatalog.mp.microsoft.com/v7.0/productFamilies/Games/products",
            params={
                "market": "TW",
                "languages": "zh-TW,en-US",
                "query": keyword,
                "top": 10,
            },
            headers=WEB_HEADERS,
            timeout=10,
        )
    except requests.Timeout:
        return [], "Xbox 查詢逾時，請稍後再試。"
    except requests.RequestException:
        return [], "Xbox 連線失敗，請確認網路後再試。"

    if response.status_code != 200:
        return [], "Xbox 商店目前無法回應，請稍後再試。"

    try:
        data = response.json()
    except ValueError:
        return [], "Xbox 回應格式異常，請稍後再試。"

    if not isinstance(data, dict) or not isinstance(data.get("Products"), list):
        return [], "Xbox 回應格式異常，請稍後再試。"

    games = []
    seen_ids = set()
    seen_names = set()
    for product in data["Products"]:
        if not isinstance(product, dict):
            continue
        product_id = product.get("ProductId")
        localized_list = product.get("LocalizedProperties", [])
        if (not isinstance(product_id, str)
                or not re.fullmatch(r"[A-Za-z0-9]{8,20}", product_id)
                or not isinstance(localized_list, list)
                or not localized_list):
            continue

        localized = localized_list[0] if isinstance(localized_list[0], dict) else {}
        title = localized.get("ProductTitle")
        if not isinstance(title, str) or not title.strip():
            continue

        clean_name = unescape(title).strip()
        # 組合標題、簡介與分類文字，排除商店為了補滿筆數塞入的無關遊戲。
        properties = product.get("Properties", {})
        categories = []
        if isinstance(properties, dict):
            if isinstance(properties.get("Category"), str):
                categories.append(properties["Category"])
            if isinstance(properties.get("Categories"), list):
                categories.extend(str(c) for c in properties["Categories"] if isinstance(c, str))
        searchable_text = " ".join([
            clean_name,
            str(localized.get("ShortTitle", "") or ""),
            str(localized.get("ShortDescription", "") or ""),
            str(localized.get("ProductDescription", "") or ""),
            " ".join(categories),
        ])
        if not is_text_relevant(keyword, searchable_text):
            continue

        dedup_key = clean_name.lower()
        if product_id in seen_ids or dedup_key in seen_names:
            continue
        seen_ids.add(product_id)
        seen_names.add(dedup_key)

        price_twd, original_price_twd = extract_xbox_price(product.get("DisplaySkuAvailabilities", []))
        games.append({
            "platform": "Xbox",
            "id": product_id,
            "name": clean_name,
            "edition": extract_edition(clean_name),
            "image": extract_xbox_image(localized.get("Images", [])),
            "price_twd": price_twd,
            "price_text": format_twd_price(price_twd),
            "original_price_twd": original_price_twd,
            "url": f"https://www.xbox.com/zh-TW/games/store/-/{product_id}",
        })
        if len(games) == 5:
            break

    return games, ""


def compare_prices(steam_games, xbox_games):
    """只比較相同遊戲且相同版本的新台幣售價；查無價格不比較，回傳價差分析清單。"""
    comparisons = []
    matched_xbox_indices = set()

    for steam_game in steam_games:
        steam_price = steam_game.get("price_twd")
        if steam_price is None:
            continue
        steam_base = normalize_game_name(steam_game["name"])
        steam_edition = steam_game.get("edition") or extract_edition(steam_game["name"])
        if not steam_base:
            continue

        for index, xbox_game in enumerate(xbox_games):
            if index in matched_xbox_indices:
                continue
            xbox_price = xbox_game.get("price_twd")
            if xbox_price is None:
                continue
            xbox_base = normalize_game_name(xbox_game["name"])
            xbox_edition = xbox_game.get("edition") or extract_edition(xbox_game["name"])

            # 嚴格檢查：必須是相同基礎名稱且相同版本才比較。
            if steam_base == xbox_base and steam_edition == xbox_edition:
                matched_xbox_indices.add(index)
                diff = abs(steam_price - xbox_price)
                if steam_price < xbox_price:
                    cheaper = "Steam"
                    summary = f"Steam 較便宜，省下 NT$ {diff:,}"
                elif xbox_price < steam_price:
                    cheaper = "Xbox"
                    summary = f"Xbox 較便宜，省下 NT$ {diff:,}"
                else:
                    cheaper = "價格相同"
                    summary = "兩平台價格相同（無價差）"

                comparisons.append({
                    "name": steam_game["name"],
                    "edition": steam_edition,
                    "steam_price_twd": steam_price,
                    "steam_price_text": steam_game["price_text"],
                    "steam_url": steam_game["url"],
                    "xbox_price_twd": xbox_price,
                    "xbox_price_text": xbox_game["price_text"],
                    "xbox_url": xbox_game["url"],
                    "price_diff": diff,
                    "cheaper_platform": cheaper,
                    "summary": summary,
                })
                break

    return comparisons


def extract_youtube_thumbnail(snippet):
    """從 YouTube snippet.thumbnails 取出合法 https 縮圖網址。"""
    thumbnails = snippet.get("thumbnails", {})
    if not isinstance(thumbnails, dict):
        return ""
    for size_key in ("medium", "high", "default"):
        entry = thumbnails.get(size_key)
        if isinstance(entry, dict):
            url = normalize_image_url(entry.get("url", ""))
            if url:
                return url
    return ""


def get_youtube_videos(keyword):
    """回傳 (影片清單, 錯誤提示)；錯誤提示不包含金鑰或原始回應。"""
    keyword = keyword.strip()
    if not keyword:
        return [], ""

    api_key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not api_key:
        return [], "YouTube 查詢尚未設定，其他來源仍可使用。"

    request_error = "YouTube 請求失敗，請稍後再試或確認服務設定。"
    format_error = "YouTube 回應格式異常，請稍後再試。"
    limit_error = "YouTube 已達額度或使用限制，請稍後再試。"
    try:
        response = requests.get(
            "https://youtube.googleapis.com/youtube/v3/search",
            params={
                "part": "snippet", "q": keyword + " 遊戲攻略",
                "type": "video", "maxResults": 5, "order": "relevance",
            },
            # 金鑰放在 Header，不放入網址；不跟隨轉址，避免轉送金鑰。
            headers={"X-Goog-Api-Key": api_key},
            timeout=10,
            allow_redirects=False,
        )
    except requests.Timeout:
        return [], "YouTube 查詢逾時，請稍後再試。"
    except requests.RequestException:
        return [], "YouTube 連線失敗，請確認網路後再試。"

    if response.status_code == 429:
        return [], limit_error
    try:
        data = response.json()
    except ValueError:
        return [], format_error if response.status_code == 200 else request_error

    if not isinstance(data, dict):
        return [], format_error if response.status_code == 200 else request_error
    if response.status_code != 200 or "error" in data:
        # 只讀取錯誤代碼，不將 API 的 message 或例外文字顯示出來。
        api_error = data.get("error", {})
        reasons = []
        if isinstance(api_error, dict):
            details = api_error.get("errors", [])
            if isinstance(details, list):
                reasons = [detail.get("reason") for detail in details if isinstance(detail, dict)]
        for reason in reasons:
            if reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded", "userRateLimitExceeded"):
                return [], limit_error
        return [], request_error

    items = data.get("items")
    if not isinstance(items, list):
        return [], format_error

    videos = []
    seen_ids = set()
    for item in items:
        if not isinstance(item, dict):
            return [], format_error
        video_id = item.get("id", {})
        snippet = item.get("snippet", {})
        if not isinstance(video_id, dict) or not isinstance(snippet, dict):
            return [], format_error
        if video_id.get("kind") in ("youtube#channel", "youtube#playlist"):
            continue
        identifier = video_id.get("videoId")
        title = snippet.get("title")
        if (video_id.get("kind") != "youtube#video"
                or not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", identifier)
                or not isinstance(title, str) or not title.strip()):
            return [], format_error
        if identifier in seen_ids:
            continue
        seen_ids.add(identifier)
        thumbnail = extract_youtube_thumbnail(snippet) or f"https://i.ytimg.com/vi/{identifier}/mqdefault.jpg"
        videos.append({
            "video_id": identifier,
            "title": unescape(title).strip(),
            "thumbnail": thumbnail,
            "url": "https://www.youtube.com/watch?v=" + identifier,
            "embed_url": "https://www.youtube-nocookie.com/embed/" + identifier,
        })
        if len(videos) == 5:
            break
    return videos, ""


def parse_bahamut_search_html(html, keyword):
    """使用 BeautifulSoup 解析巴哈姆特精華區搜尋頁 HTML，回傳帶有相關性分數的文章清單。"""
    soup = BeautifulSoup(html, "html.parser")
    parsed = []

    for index, row in enumerate(soup.select("table.search_table tr")):
        title_link = row.select_one("p.search_title a[href]")
        if not title_link:
            continue
        title = title_link.get_text(strip=True)
        href = title_link.get("href", "").strip()
        if not title or "forum.gamer.com.tw/G2.php" not in href:
            continue
        if href.startswith("//"):
            url = "https:" + href
        elif href.startswith("https://"):
            url = href
        else:
            continue

        row_text = row.get_text(" ", strip=True)
        # 擷取文章所屬哈啦板名稱（例如「黑帝斯 哈啦板」）。
        board_match = re.search(r"【([^】]+哈啦板)】", row_text)
        board_name = board_match.group(1).strip() if board_match else ""

        # 排除純板規或系統公告類文章。
        if any(skip_word in title for skip_word in ("板規", "水桶名單", "刪文公告")):
            continue

        # 依「標題／哈啦板與關鍵字相關性」與「攻略／心得／新手教學」計算優先分數。
        score = 0
        if is_text_relevant(keyword, title) or (board_name and is_text_relevant(keyword, board_name)):
            score += 5
        elif is_text_relevant(keyword, row_text):
            score += 1

        if any(guide_word in title for guide_word in GUIDE_KEYWORDS):
            score += 3
        elif any(guide_word in row_text for guide_word in GUIDE_KEYWORDS):
            score += 1

        parsed.append({
            "title": title,
            "url": url,
            "board": board_name,
            "score": score,
            "order": index,
        })

    return parsed


def get_bahamut_articles(keyword):
    """真正的網頁爬蟲：抓取巴哈姆特精華區搜尋 HTML，回傳 (最多五篇攻略文章, 錯誤提示)。"""
    keyword = keyword.strip()
    if not keyword:
        return [], ""

    # 先以「關鍵字,攻略」優先找攻略文章；若不足五篇再補查原關鍵字以涵蓋心得與新手教學。
    query_list = [f"{keyword},攻略", keyword]
    candidates = []
    seen_urls = set()
    first_error = ""

    for query_index, query_value in enumerate(query_list):
        try:
            response = requests.get(
                "https://acg.gamer.com.tw/search.php",
                params={"encode": "utf8", "s": "3", "kw": query_value},
                headers=WEB_HEADERS,
                timeout=10,
            )
        except requests.Timeout:
            if query_index == 0:
                first_error = "巴哈姆特查詢逾時，請稍後再試。"
            break
        except requests.RequestException:
            if query_index == 0:
                first_error = "巴哈姆特連線失敗，請確認網路後再試。"
            break

        if response.status_code != 200:
            if query_index == 0:
                first_error = "巴哈姆特目前無法回應，請稍後再試。"
            break

        response.encoding = "utf-8"
        for article in parse_bahamut_search_html(response.text, keyword):
            if article["url"] in seen_urls:
                continue
            seen_urls.add(article["url"])
            candidates.append(article)

        # 若第一次「攻略」搜尋已有至少 5 篇高相關文章，不再發第二次請求。
        strong_matches = [item for item in candidates if item["score"] >= 4]
        if len(strong_matches) >= 5:
            break

    if not candidates and first_error:
        return [], first_error

    # 若有明顯相關（score >= 1）的文章，排除完全不相關的結果；分數高者優先，同分維持來源順序。
    relevant = [item for item in candidates if item["score"] >= 1]
    selected = relevant if relevant else candidates
    selected.sort(key=lambda item: (-item["score"], item["order"]))

    articles = []
    for item in selected[:5]:
        articles.append({
            "title": item["title"],
            "url": item["url"],
            "board": item["board"],
        })
    return articles, ""


def fetch_all_sources(keyword):
    """同時查詢四個資料來源並計算價差，單一來源失敗不影響其餘來源。"""
    with ThreadPoolExecutor(max_workers=4) as executor:
        steam_future = executor.submit(get_steam_games, keyword)
        xbox_future = executor.submit(get_xbox_games, keyword)
        youtube_future = executor.submit(get_youtube_videos, keyword)
        bahamut_future = executor.submit(get_bahamut_articles, keyword)

        steam_games, steam_error = steam_future.result()
        xbox_games, xbox_error = xbox_future.result()
        youtube_videos, youtube_error = youtube_future.result()
        bahamut_articles, bahamut_error = bahamut_future.result()

    comparisons = compare_prices(steam_games, xbox_games)
    return {
        "steam_games": steam_games,
        "steam_error": steam_error,
        "xbox_games": xbox_games,
        "xbox_error": xbox_error,
        "comparisons": comparisons,
        "youtube_videos": youtube_videos,
        "youtube_error": youtube_error,
        "bahamut_articles": bahamut_articles,
        "bahamut_error": bahamut_error,
    }


def verify_line_signature(body_bytes, signature, channel_secret):
    """使用 HMAC-SHA256 驗證請求確實來自 LINE 平台。"""
    if not signature or not channel_secret:
        return False
    digest = hmac.new(
        channel_secret.encode("utf-8"),
        body_bytes,
        hashlib.sha256,
    ).digest()
    expected = base64.b64encode(digest).decode("utf-8")
    return hmac.compare_digest(expected, signature)


def build_line_help_text():
    """回傳 LINE 機器人的歡迎與使用說明文字。"""
    return (
        "🎮 歡迎使用 GameGuide 遊戲指南機器人！\n\n"
        "直接輸入遊戲的中英文名稱或部分關鍵字，就能幫你查：\n"
        "1. Steam 與 Xbox 台灣商店新台幣價格\n"
        "2. 相同遊戲與版本的價差比較\n"
        "3. YouTube 遊戲攻略影片\n"
        "4. 巴哈姆特精華區攻略文章\n\n"
        "💡 試試傳送：Hades、黑神話、Minecraft"
    )


def build_line_reply_text(keyword, public_base_url=""):
    """將四個來源與價差分析整理成適合 LINE 聊天室閱讀的純文字回覆。"""
    data = fetch_all_sources(keyword)
    lines = [f"🎮 GameGuide 搜尋：{keyword}"]

    # 1. 同版本價格比較
    lines.append("\n【💰 同版本價差比較】")
    if data["comparisons"]:
        for item in data["comparisons"]:
            lines.append(
                f"• {item['name']}（{item['edition']}）\n"
                f"  Steam {item['steam_price_text']} vs Xbox {item['xbox_price_text']}\n"
                f"  👉 {item['summary']}"
            )
    else:
        lines.append("目前無同款同版本可比較項目（不強制比較）。")

    # 2. Steam 價格
    lines.append("\n【🟦 Steam 台灣商店】")
    if data["steam_error"]:
        lines.append(data["steam_error"])
    elif data["steam_games"]:
        for game in data["steam_games"][:5]:
            lines.append(f"• {game['name']}｜{game['price_text']}\n  {game['url']}")
    else:
        lines.append("查無符合的 Steam 遊戲。")

    # 3. Xbox 價格
    lines.append("\n【🟩 Xbox 台灣商店】")
    if data["xbox_error"]:
        lines.append(data["xbox_error"])
    elif data["xbox_games"]:
        for game in data["xbox_games"][:5]:
            lines.append(f"• {game['name']}｜{game['price_text']}\n  {game['url']}")
    else:
        lines.append("查無符合的 Xbox 遊戲。")

    # 4. YouTube 影片
    lines.append("\n【▶️ YouTube 攻略影片】")
    if data["youtube_error"]:
        lines.append(data["youtube_error"])
    elif data["youtube_videos"]:
        for video in data["youtube_videos"][:5]:
            lines.append(f"• {video['title']}\n  {video['url']}")
    else:
        lines.append("查無相關 YouTube 影片。")

    # 5. 巴哈姆特攻略
    lines.append("\n【📘 巴哈姆特攻略與心得】")
    if data["bahamut_error"]:
        lines.append(data["bahamut_error"])
    elif data["bahamut_articles"]:
        for article in data["bahamut_articles"][:5]:
            board = f"[{article['board']}] " if article["board"] else ""
            lines.append(f"• {board}{article['title']}\n  {article['url']}")
    else:
        lines.append("查無相關巴哈姆特文章。")

    # 若有設定公開網站網址，附上完整網頁版連結（可看封面圖與嵌入播放器）。
    cleaned_base = public_base_url.strip().rstrip("/")
    if cleaned_base.startswith("https://"):
        web_url = f"{cleaned_base}/?{urlencode({'keyword': keyword})}"
        lines.append(f"\n🌐 完整網頁版（含圖片與嵌入播放）：\n{web_url}")

    reply_text = "\n".join(lines)
    # LINE 單則純文字訊息上限為 5000 字元，保留安全緩衝避免發送失敗。
    if len(reply_text) > 4800:
        reply_text = reply_text[:4780] + "\n…（內容過長已截斷）"
    return reply_text


def send_line_reply(reply_token, reply_text):
    """呼叫 LINE Messaging API Reply 端點回覆訊息（免費、不計推播額度）。"""
    access_token = os.environ.get("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    if not access_token or not reply_token:
        return False
    # 略過 LINE 官方測試驗證用的假 replyToken。
    if reply_token in ("00000000000000000000000000000000", "ffffffffffffffffffffffffffffffff"):
        return True
    try:
        response = requests.post(
            "https://api.line.me/v2/bot/message/reply",
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
            json={
                "replyToken": reply_token,
                "messages": [{"type": "text", "text": reply_text}],
            },
            timeout=10,
            allow_redirects=False,
        )
        return response.status_code == 200
    except requests.RequestException:
        return False


@app.route("/health")
def health():
    """供雲端部署平台（如 Render）檢查網站是否正常啟動。"""
    return "OK", 200


@app.route("/callback", methods=["POST"])
def line_callback():
    """接收 LINE Messaging API 的 Webhook 事件並回覆遊戲查詢結果。"""
    channel_secret = os.environ.get("LINE_CHANNEL_SECRET", "").strip()
    if not channel_secret:
        return "LINE Webhook 尚未設定", 503

    body = flask.request.get_data()
    signature = flask.request.headers.get("X-Line-Signature", "")
    if not verify_line_signature(body, signature, channel_secret):
        return "Invalid signature", 400

    payload = flask.request.get_json(silent=True)
    if not isinstance(payload, dict):
        return "Invalid JSON", 400

    events = payload.get("events", [])
    if not isinstance(events, list):
        return "Invalid events", 400

    public_base_url = os.environ.get("PUBLIC_BASE_URL", "").strip()
    if not public_base_url:
        forwarded_proto = flask.request.headers.get("X-Forwarded-Proto", "")
        if forwarded_proto == "https" or flask.request.scheme == "https":
            public_base_url = f"https://{flask.request.host}"

    help_triggers = ("help", "說明", "使用說明", "幫助", "你好", "嗨", "hi", "hello")
    for event in events:
        if not isinstance(event, dict):
            continue
        reply_token = event.get("replyToken", "")
        event_type = event.get("type")

        if event_type == "follow":
            send_line_reply(reply_token, build_line_help_text())
        elif event_type == "message":
            message = event.get("message", {})
            if isinstance(message, dict) and message.get("type") == "text":
                user_text = str(message.get("text", "")).strip()
                if not user_text or user_text.lower() in help_triggers:
                    send_line_reply(reply_token, build_line_help_text())
                else:
                    reply_text = build_line_reply_text(user_text, public_base_url=public_base_url)
                    send_line_reply(reply_token, reply_text)

    return "OK", 200


@app.route("/")
def home():
    keyword = flask.request.args.get("keyword", "").strip()
    print(keyword)

    data = {
        "steam_games": [],
        "steam_error": "",
        "xbox_games": [],
        "xbox_error": "",
        "comparisons": [],
        "youtube_videos": [],
        "youtube_error": "",
        "bahamut_articles": [],
        "bahamut_error": "",
    }
    if keyword:
        data = fetch_all_sources(keyword)

    return flask.render_template("index.html", keyword=keyword, **data)


# 直接執行本檔才啟動網站；測試匯入時不啟動伺服器。
if __name__ == "__main__":
    print("GameGuide 專案已準備好！")
    port = int(os.environ.get("PORT", "5001"))
    app.run(host="127.0.0.1", port=port)
