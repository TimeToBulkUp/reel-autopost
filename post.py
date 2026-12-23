#!/usr/bin/env python3
"""Instagramリール投稿ツール（Python標準機能のみ）

このファイルは「しくみ」で、英単語・ハングルの両アカウントで共通です。
投稿データと .env はアカウントごとのフォルダにあります。
使うときは、まずそのフォルダに入ってから、このファイルを呼びます。

  cd 英単語
  py ../post.py list

  add          inboxフォルダのzipを取り込む（未承認で追加）
  list         一覧
  check        フォルダと投稿先・残り投稿枠の確認（投稿はしない）
  show 03      投稿内容の確認
  approve 03   投稿してよいと印をつける（複数・範囲指定可: 03 05-08）
  unapprove 03 印を外す
  post 03      承認済みの03を投稿
  next         承認済みのうち一番番号の小さい1本を投稿
  mark 01      手動で投稿済みのものを投稿済みにする
  token        ログイン後のURLからアクセストークンを作る（code.txt を読む）
  refresh      アクセストークンの残り日数を確認する

統合ログイン（Instagram API with Unified Login）方式に対応しています。
"""
import json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request, zipfile
from datetime import datetime
from pathlib import Path

TOOL = Path(__file__).resolve().parent   # このファイルの場所（しくみ。両アカウント共通）
ROOT = Path.cwd().resolve()              # 実行したフォルダ（そのアカウントの投稿データ）
ENV, POSTS, CODE = ROOT / ".env", ROOT / "posts.json", ROOT / "code.txt"
LABEL = {"draft": "未承認", "approved": "承認済み", "publishing": "要確認", "posted": "投稿済み"}
TOKEN_HELP = (
    "トークンを作り直すには、developers.facebook.com でアプリを開き、\n"
    "  Instagram → API setup with Unified login → 2. アクセストークンを生成する\n"
    "の「アカウントを追加」からトークンを作り直し、.env の IG_ACCESS_TOKEN に貼り替えてください。\n"
    "（この画面が使えない場合は、同じ画面の「ログインURL」を開いて許可し、\n"
    "  戻ってきたURLをそのアカウントのフォルダの code.txt に貼り、そこで py ../post.py token を実行します）"
)
for s in (sys.stdout, sys.stderr):
    if hasattr(s, "reconfigure"):
        s.reconfigure(encoding="utf-8")


def die(msg):
    sys.exit("エラー: " + msg)


def need_data_dir():
    """アカウントのフォルダで実行されているか確かめる。親での誤実行を防ぐ。"""
    if ROOT == TOOL or not POSTS.exists():
        folders = sorted(d.name for d in TOOL.iterdir() if d.is_dir() and (d / "posts.json").exists())
        die("どのアカウントの操作かが決まっていません。\n  "
            "アカウントのフォルダに入ってから実行してください。例:\n"
            '    cd "' + str(TOOL / (folders[0] if folders else "英単語")) + '"\n'
            "    py ../post.py " + (sys.argv[1] if len(sys.argv) > 1 else "list") + "\n  "
            "使えるフォルダ: " + (", ".join(folders) if folders else "（見つかりません）") + "\n  "
            f"今いる場所: {ROOT}")


def pad(s, n=14):
    """全角を2文字ぶんとして幅をそろえる（ハングル・日本語の一覧用）。"""
    w = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
    return s + " " * max(1, n - w)


def slug_of(p):
    """ファイル名に使う名前。古いデータには slug が無いので word で代用する。"""
    return p.get("slug") or p["word"]


def env(require=("IG_ACCESS_TOKEN", "MEDIA_BASE_URL")):
    if not ENV.exists():
        die(f"{ROOT.name} に .env がありません。.env.example をコピーして作ってください。")
    d = {}
    for line in ENV.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip().strip("\"'")
    for k in require:
        if not d.get(k):
            die(f"{ROOT.name} の .env の {k} が空です。")
    return d


def save_atomic(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def set_env(key, value):
    """.env の1行だけ差し替える（他の行とコメントはそのまま残す）。"""
    out, done = [], False
    for line in ENV.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#") and line.split("=", 1)[0].strip() == key:
            out.append(f"{key}={value}")
            done = True
        else:
            out.append(line)
    if not done:
        out.append(f"{key}={value}")
    save_atomic(ENV, "\n".join(out) + "\n")


def oauth(e, **params):
    """トークン発行のエンドポイント。app secret は画面に出さない。"""
    secret = e["IG_APP_SECRET"]
    host = e.get("API_HOST", "https://graph.facebook.com")
    url = (host + "/" + e.get("API_VERSION", "v27.0") + "/oauth/access_token?"
           + urllib.parse.urlencode(params))
    try:
        with urllib.request.urlopen(urllib.request.Request(url), timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as x:
        body = x.read().decode("utf-8", "replace").replace(secret, "***")
        try:
            body = json.loads(body)["error"]["message"]
        except Exception:
            pass
        raise RuntimeError(f"トークン発行の応答 {x.code}: {body}") from None
    except (urllib.error.URLError, OSError) as x:
        raise RuntimeError(f"通信に失敗しました: {getattr(x, 'reason', x)}") from None


def make_token():
    """ログイン後に戻ってきたURLの code を、アクセストークンに交換して .env に保存する。"""
    e = env(require=("IG_APP_ID", "IG_APP_SECRET", "MEDIA_BASE_URL"))
    if not CODE.exists():
        die("code.txt がありません。\n" + TOKEN_HELP)
    raw = CODE.read_text(encoding="utf-8-sig").strip()
    m = re.search(r"[?&#]code=([^&#\s]+)", raw) or re.fullmatch(r"[A-Za-z0-9_.\-]+", raw)
    if not m:
        die("code.txt から code を読み取れませんでした。\n  "
            "ログイン後に戻ってきたページのURLを、そのまま貼り付けてください。")
    code = urllib.parse.unquote(m.group(1) if m.groups() else m.group(0))
    redirect = (e.get("IG_REDIRECT_URI") or e["MEDIA_BASE_URL"]).rstrip("/")
    r = oauth(e, client_id=e["IG_APP_ID"], client_secret=e["IG_APP_SECRET"],
              redirect_uri=redirect, code=code)
    tok = r.get("access_token")
    if not tok:
        die("応答にアクセストークンがありませんでした。code.txt を作り直してください。")
    try:  # 期限の長いトークンに交換できるなら交換する
        r2 = oauth(e, grant_type="fb_exchange_token", client_id=e["IG_APP_ID"],
                   client_secret=e["IG_APP_SECRET"], fb_exchange_token=tok)
        if r2.get("access_token"):
            tok, r = r2["access_token"], r2
    except RuntimeError as x:
        print("長期トークンへの交換は省略しました:", x)
    set_env("IG_ACCESS_TOKEN", tok)
    CODE.unlink()
    exp = int(r.get("expires_in") or 0)
    print(".env の IG_ACCESS_TOKEN を更新しました（値は表示しません）")
    print(f"有効期限: 約{exp // 86400}日後" if exp else "有効期限: このトークンに期限はありません")
    print("code.txt は使い切ったので削除しました。")
    print("続けて py ../post.py check を実行してください。")


def load():
    return json.loads(POSTS.read_text(encoding="utf-8"))


def save(posts):
    save_atomic(POSTS, json.dumps(posts, ensure_ascii=False, indent=2) + "\n")


def api(e, method, path, versioned=True, **params):
    host = e.get("API_HOST", "https://graph.facebook.com")
    url = host + ("/" + e.get("API_VERSION", "v27.0") if versioned else "") + path
    data = urllib.parse.urlencode(params).encode()
    if method == "GET":
        url, data = url + "?" + data.decode(), None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": "Bearer " + e["IG_ACCESS_TOKEN"]})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as x:
        body = x.read().decode("utf-8", "replace").replace(e["IG_ACCESS_TOKEN"], "***")
        try:
            body = json.loads(body)["error"]["message"]
        except Exception:
            pass
        raise RuntimeError(f"Instagramからの応答 {x.code}: {body}") from None
    except (urllib.error.URLError, OSError) as x:
        raise RuntimeError(f"通信に失敗しました: {getattr(x, 'reason', x)}") from None


def ig_account(e, need_username=True):
    """投稿先のInstagramアカウント（id, username）を1つ選ぶ。"""
    accounts = api(e, "GET", "/me/assigned_instagram_accounts", fields="id,username").get("data", [])
    if not accounts:
        die("このトークンにInstagramアカウントが紐づいていません。\n  "
            "アプリの Generate access tokens でアカウントを追加し、"
            "Instagram側で招待を承認してから、トークンを作り直してください。")
    want = (e.get("IG_USERNAME") or "").lstrip("@")
    if want:
        for a in accounts:
            if a.get("username") == want:
                return a
        die(f"{ROOT.name} の .env の IG_USERNAME (@{want}) が、このトークンのアカウントにありません。\n  "
            "使えるのは: " + ", ".join("@" + a.get("username", "?") for a in accounts))
    if len(accounts) > 1 or need_username:
        die(f"{ROOT.name} の .env の IG_USERNAME を設定してください（誤投稿を防ぐためです）。\n  "
            "使えるのは: " + ", ".join("@" + a.get("username", "?") for a in accounts))
    return accounts[0]


def media_url(e, rel, kind):
    if not (ROOT / rel).exists():
        die(f"{rel} がありません。")
    url = urllib.parse.quote(e["MEDIA_BASE_URL"].rstrip("/"), safe=":/%") + "/" + urllib.parse.quote(rel)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            ctype, size = r.headers.get("Content-Type", ""), int(r.headers.get("Content-Length") or 0)
    except Exception as x:
        die(f"公開URLが開けません: {url}\n  ({x}) GitHubへpushし、Pagesの反映を数分待ってください。")
    if not ctype.startswith(kind):
        die(f"公開URLの種類が違います（{ctype}）: {url}")
    if size and size != (ROOT / rel).stat().st_size:
        die(f"公開中のファイルが手元と違います: {rel}（push後の反映待ちかもしれません）")
    return url


def create_container(e, uid, p, video, cover):
    """動画の受け取り口を作る。この時点ではまだ公開されない。"""
    base = dict(media_type="REELS", video_url=video, caption=p["caption"])
    try:
        return api(e, "POST", f"/{uid}/media", cover_url=cover, share_to_feed="true", **base)["id"]
    except RuntimeError as x:
        if not any(k in str(x) for k in ("cover_url", "share_to_feed", "param")):
            raise
        print("  （サムネイル指定が使えないため、指定なしで送り直します）")
        return api(e, "POST", f"/{uid}/media", **base)["id"]


def publish(posts, p):
    if p["status"] == "publishing":
        die(f"{p['id']} は前回の投稿が途中で終わっています。Instagramを開いて、"
            f"投稿されていれば mark {p['id']}、なければ approve {p['id']} を実行してください。")
    if p["status"] != "approved":
        die(f"{p['id']} は{LABEL[p['status']]}なので投稿しません。")
    if len(p["caption"]) > 2200:
        die("投稿文が2200文字を超えています。")
    e = env()
    video, cover = media_url(e, p["video"], "video/"), media_url(e, p["cover"], "image/jpeg")
    acc = ig_account(e)
    uid = acc["id"]
    print(f"[{ROOT.name}] @{acc['username']} に {p['id']} {p['word']} を送信中…")
    cid = create_container(e, uid, p, video, cover)
    wait = float(e.get("POLL_SECONDS", 15))
    for _ in range(40):
        time.sleep(wait)
        st = api(e, "GET", f"/{cid}", fields="status_code")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            try:
                detail = api(e, "GET", f"/{cid}", fields="status").get("status", "")
            except RuntimeError:
                detail = st.get("status_code")
            die(f"動画の処理に失敗しました: {detail}（まだ投稿されていません）")
    else:
        die("動画の処理が終わりませんでした（まだ投稿されていません）。時間をおいて再実行してください。")
    # 二重投稿を防ぐため、公開命令の前に印を残す
    p["status"] = "publishing"
    save(posts)
    mid = api(e, "POST", f"/{uid}/media_publish", creation_id=cid)["id"]
    p.update(status="posted", posted_at=datetime.now().astimezone().isoformat(timespec="seconds"), media_id=mid)
    save(posts)
    try:
        link = api(e, "GET", f"/{mid}", fields="permalink").get("permalink", "")
    except RuntimeError:
        link = ""
    print(f"投稿しました: {p['id']} {p['word']} {link}")


def pick(posts, args):
    ids = []
    for a in args:
        if "-" in a:
            x, y = a.split("-", 1)
            ids += [f"{i:02d}" for i in range(int(x), int(y) + 1)]
        else:
            ids.append(a.zfill(2))
    by = {p["id"]: p for p in posts}
    miss = [i for i in ids if i not in by]
    if miss or not ids:
        die("番号を確認してください: " + ", ".join(miss or ["指定なし"]))
    return [by[i] for i in ids]


def add(posts):
    box = ROOT / "inbox"
    box.mkdir(exist_ok=True)
    zips = sorted(box.glob("*.zip"))
    if not zips:
        return print(f"{ROOT.name}/inbox フォルダにzipがありません。")
    for z in zips:
        with zipfile.ZipFile(z) as f:
            names = set(f.namelist())
            if "manifest.json" not in names:
                die(f"{z.name} にmanifest.jsonがありません。リール用のzipか確認してください。")
            items = json.loads(f.read("manifest.json").decode("utf-8"))
            have, new = {slug_of(p) for p in posts}, []
            num = max((int(p["id"]) for p in posts), default=0)
            for it in items:
                w = (it.get("word") or "").strip()
                g = (it.get("slug") or w).strip()   # ファイル名用。英単語は word と同じでよい
                if not w:
                    die(f"{z.name}: word が空の項目があります。")
                if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", g):
                    die(f"{z.name}: ファイル名に使えない名前です: {g!r}\n  "
                        f"manifest.json の {w} に、半角英数字の slug を入れてください。")
                if g in have:
                    print(w, "は追加済みなので飛ばします")
                    continue
                if not it.get("caption") or not {g + ".mp4", g + ".jpg"} <= names:
                    die(f"{z.name}: {w} の動画・サムネイル・投稿文がそろっていません。")
                have.add(g)
                num += 1
                new.append((f"{num:02d}", w, g, it["caption"]))
            (ROOT / "media").mkdir(exist_ok=True)
            for i, w, g, cap in new:
                for ext in ("mp4", "jpg"):
                    (ROOT / "media" / f"{i}_{g}.{ext}").write_bytes(f.read(f"{g}.{ext}"))
                entry = dict(id=i, word=w, video=f"media/{i}_{g}.mp4", cover=f"media/{i}_{g}.jpg",
                             caption=cap, status="draft")
                if g != w:
                    entry["slug"] = g
                posts.append(entry)
                print("追加:", i, w)
        save(posts)
        (box / "done").mkdir(exist_ok=True)
        os.replace(z, box / "done" / z.name)
    print("内容を確認し、GitHubへpushしてから approve してください。")


def main():
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else "help"), sys.argv[2:]
    if cmd not in ("add", "list", "check", "show", "approve", "unapprove",
                   "post", "next", "mark", "token", "refresh"):
        return print(__doc__)
    need_data_dir()
    if cmd == "token":
        return make_token()
    if cmd == "refresh":
        e = env()
        try:
            d = api(e, "GET", "/debug_token", versioned=False, input_token=e["IG_ACCESS_TOKEN"])["data"]
        except RuntimeError as x:
            return print(f"有効期限を確認できませんでした（{x}）\n{TOKEN_HELP}")
        exp = int(d.get("expires_at") or 0)
        if not exp:
            return print("このトークンに有効期限はありません。\n" + TOKEN_HELP)
        left = (exp - time.time()) / 86400
        print(f"トークンの残りは約{int(left)}日です（{datetime.fromtimestamp(exp).strftime('%Y-%m-%d')}まで）")
        if left < 14:
            print(TOKEN_HELP)
        return
    if cmd == "check":
        e = env()
        acc = ig_account(e)
        print(f"接続OK  フォルダ: {ROOT.name}  →  投稿先: @{acc['username']}")
        try:
            q = api(e, "GET", f"/{acc['id']}/content_publishing_limit", fields="quota_usage")
            print("24時間以内のAPI投稿数:", q["data"][0].get("quota_usage", q["data"][0]))
        except (RuntimeError, KeyError, IndexError) as x:
            print("投稿枠の確認は省略しました:", x)
        p = next((p for p in load() if p["status"] != "posted"), None)
        if not p:
            return print("公開URLの確認: 未投稿の動画がないので省略しました")
        media_url(e, p["video"], "video/"), media_url(e, p["cover"], "image/jpeg")
        return print("動画・サムネイルの公開URL: OK")
    posts = load()
    if cmd == "add":
        add(posts)
    elif cmd == "list":
        print(f"[{ROOT.name}]")
        for p in posts:
            print(p["id"], pad(p["word"]), LABEL[p["status"]], p.get("posted_at", ""))
    elif cmd == "show":
        for p in pick(posts, args):
            print(f"[{ROOT.name} / {p['id']} {p['word']}] {LABEL[p['status']]}\n{p['video']}\n{p['cover']}\n\n{p['caption']}\n")
    elif cmd in ("approve", "unapprove", "mark"):
        for p in pick(posts, args):
            if p["status"] == "posted":
                print(p["id"], "は投稿済みなので変更しません")
                continue
            p["status"] = {"approve": "approved", "unapprove": "draft", "mark": "posted"}[cmd]
            print(p["id"], p["word"], "→", LABEL[p["status"]])
        save(posts)
    elif cmd == "post":
        sel = pick(posts, args)
        if len(sel) != 1:
            die("一度に投稿できるのは1本です。")
        publish(posts, sel[0])
    elif cmd == "next":
        if any(p["status"] == "publishing" for p in posts):
            publish(posts, next(p for p in posts if p["status"] == "publishing"))
        p = next((p for p in posts if p["status"] == "approved"), None)
        if not p:
            return print(f"[{ROOT.name}] 承認済みで未投稿のものはありません。")
        publish(posts, p)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as x:
        die(str(x))
