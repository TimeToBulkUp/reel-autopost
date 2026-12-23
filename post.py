#!/usr/bin/env python3
"""Instagramリール投稿ツール（Python標準機能のみ）

  python post.py add          inboxフォルダのzipを取り込む（未承認で追加）
  python post.py list         一覧
  python post.py check        設定・残り投稿枠の確認（投稿はしない）
  python post.py show 03      投稿内容の確認
  python post.py approve 03   投稿してよいと印をつける（複数・範囲指定可: 03 05-08）
  python post.py unapprove 03 印を外す
  python post.py post 03      承認済みの03を投稿
  python post.py next         承認済みのうち一番番号の小さい1本を投稿
  python post.py mark 01      手動で投稿済みのものを投稿済みにする
  python post.py refresh      アクセストークンを60日延長
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV, POSTS = ROOT / ".env", ROOT / "posts.json"
LABEL = {"draft": "未承認", "approved": "承認済み", "publishing": "要確認", "posted": "投稿済み"}
for s in (sys.stdout, sys.stderr):
    if hasattr(s, "reconfigure"):
        s.reconfigure(encoding="utf-8")


def die(msg):
    sys.exit("エラー: " + msg)


def env():
    if not ENV.exists():
        die(".env がありません。.env.example をコピーして作ってください。")
    d = {}
    for line in ENV.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            d[k.strip()] = v.strip().strip("\"'")
    for k in ("IG_ACCESS_TOKEN", "MEDIA_BASE_URL"):
        if not d.get(k):
            die(f".env の {k} が空です。")
    return d


def save_atomic(path, text):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def load():
    return json.loads(POSTS.read_text(encoding="utf-8"))


def save(posts):
    save_atomic(POSTS, json.dumps(posts, ensure_ascii=False, indent=2) + "\n")


def api(e, method, path, versioned=True, **params):
    host = e.get("API_HOST", "https://graph.instagram.com")
    url = host + ("/" + e.get("API_VERSION", "v25.0") if versioned else "") + path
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


def me(e):
    r = api(e, "GET", "/me", fields="user_id,username")
    return r["data"][0] if "data" in r else r


def media_url(e, rel, kind):
    if not (ROOT / rel).exists():
        die(f"{rel} がありません。")
    url = e["MEDIA_BASE_URL"].rstrip("/") + "/" + urllib.parse.quote(rel)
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
    acc = me(e)
    if e.get("IG_USERNAME") and e["IG_USERNAME"].lstrip("@") != acc["username"]:
        die(f"トークンのアカウント(@{acc['username']})が .env の IG_USERNAME と違います。")
    uid = acc["user_id"]
    print(f"@{acc['username']} に {p['id']} {p['word']} を送信中…")
    cid = api(e, "POST", f"/{uid}/media", media_type="REELS", video_url=video, cover_url=cover,
              caption=p["caption"], share_to_feed="true")["id"]
    wait = float(e.get("POLL_SECONDS", 15))
    for _ in range(40):
        time.sleep(wait)
        st = api(e, "GET", f"/{cid}", fields="status_code,status")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            die(f"動画の処理に失敗しました: {st.get('status')}（まだ投稿されていません）")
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
        return print("inboxフォルダにzipがありません。")
    for z in zips:
        with zipfile.ZipFile(z) as f:
            names = set(f.namelist())
            if "manifest.json" not in names:
                die(f"{z.name} にmanifest.jsonがありません。リール用のzipか確認してください。")
            items = json.loads(f.read("manifest.json").decode("utf-8"))
            have, new = {p["word"] for p in posts}, []
            num = max((int(p["id"]) for p in posts), default=0)
            for it in items:
                w = it["word"]
                if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", w):
                    die(f"{z.name}: 使えない名前です: {w!r}")
                if w in have:
                    print(w, "は追加済みなので飛ばします")
                    continue
                if not it.get("caption") or not {w + ".mp4", w + ".jpg"} <= names:
                    die(f"{z.name}: {w} の動画・サムネイル・投稿文がそろっていません。")
                have.add(w)
                num += 1
                new.append((f"{num:02d}", w, it["caption"]))
            (ROOT / "media").mkdir(exist_ok=True)
            for i, w, cap in new:
                for ext in ("mp4", "jpg"):
                    (ROOT / "media" / f"{i}_{w}.{ext}").write_bytes(f.read(f"{w}.{ext}"))
                posts.append(dict(id=i, word=w, video=f"media/{i}_{w}.mp4", cover=f"media/{i}_{w}.jpg",
                                  caption=cap, status="draft"))
                print("追加:", i, w)
        save(posts)
        (box / "done").mkdir(exist_ok=True)
        os.replace(z, box / "done" / z.name)
    print("内容を確認し、GitHubへpushしてから approve してください。")


def main():
    cmd, args = (sys.argv[1] if len(sys.argv) > 1 else "help"), sys.argv[2:]
    if cmd == "refresh":
        e = env()
        r = api(e, "GET", "/refresh_access_token", versioned=False,
                grant_type="ig_refresh_token", access_token=e["IG_ACCESS_TOKEN"])
        lines = ["IG_ACCESS_TOKEN=" + r["access_token"] if x.split("=", 1)[0].strip() == "IG_ACCESS_TOKEN" else x
                 for x in ENV.read_text(encoding="utf-8-sig").splitlines()]
        save_atomic(ENV, "\n".join(lines) + "\n")
        return print(f"トークンを延長しました（あと約{int(r['expires_in']) // 86400}日）")
    if cmd == "check":
        e = env()
        acc = me(e)
        print(f"接続OK: @{acc['username']}")
        q = api(e, "GET", f"/{acc['user_id']}/content_publishing_limit", fields="quota_usage")
        print("24時間以内のAPI投稿数:", q["data"][0]["quota_usage"])
        p = next((p for p in load() if p["status"] != "posted"), None)
        if not p:
            return print("公開URLの確認: 未投稿の動画がないので省略しました")
        media_url(e, p["video"], "video/"), media_url(e, p["cover"], "image/jpeg")
        return print("動画・サムネイルの公開URL: OK")
    posts = load()
    if cmd == "add":
        add(posts)
    elif cmd == "list":
        for p in posts:
            print(p["id"], p["word"].ljust(8), LABEL[p["status"]], p.get("posted_at", ""))
    elif cmd == "show":
        for p in pick(posts, args):
            print(f"[{p['id']} {p['word']}] {LABEL[p['status']]}\n{p['video']}\n{p['cover']}\n\n{p['caption']}\n")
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
            return print("承認済みで未投稿のものはありません。")
        publish(posts, p)
    else:
        print(__doc__)


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as x:
        die(str(x))
