import flask

app = flask.Flask(__name__)


def get_games():
    # 目前只回傳既有模擬資料；Steam 真實來源仍待確認。
    return [
        {"name": "Hades", "price": "NT$ 599"},
        {"name": "Hades II", "price": "NT$ 899"}
    ]


@app.route("/")
def home():
    keyword = flask.request.args.get("keyword", "").strip()
    print(keyword)

    all_games = get_games()

    game_results = []

    if keyword:
        for game in all_games:
            if keyword.lower() in game["name"].lower():
                game_results.append(game)
    game_results = game_results[:5]

    return flask.render_template("index.html", keyword=keyword, game_results=game_results)

# 直接執行本檔才啟動網站；測試匯入時不啟動伺服器。
if __name__ == "__main__":
    print("GameGuide 專案已準備好！")
    app.run(port=5001)
