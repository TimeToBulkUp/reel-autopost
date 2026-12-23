# ハングルアカウント

ハングルのリールの投稿データ。共通の決まり・しくみ・トークンの取り方は、親フォルダの CLAUDE.md にある。

## このアカウントだけの決まり
- zipの `manifest.json` は、各単語に**半角英数字の `slug`** が必須（ファイル名と公開URLに使う）
  例: `{"word": "안녕", "slug": "annyeong", "caption": "…"}`。動画は `annyeong.mp4`、サムネイルは `annyeong.jpg`
- `slug` が無いと `add` は止まる。チャット側でzipを作り直してもらう

## 状況（2026-12-23 時点）
- 投稿先は **@newstylehangulstudy**。トークンを `トークン入力.bat` で `.env` に入れ、`check` で「フォルダ: ハングル → 投稿先: @newstylehangulstudy」を確認済み
  （Metaアプリは英単語と同じ `reel-autopost2`。`MEDIA_BASE_URL` は `…/reel-autopost/ハングル`）
- 投稿データはまだない（`posts.json` は空）。シリーズ名、投稿文の方針は**未定**
- `トークン入力.bat` はこのフォルダの `.env` を書き換える

## 次にやること
1. チャット側のClaudeで動画を作り、`reels_*.zip`（各単語に `slug` 付き）を受け取る
2. 親の CLAUDE.md の「新しい動画を取り込んで」の手順で取り込む。push の後に `check` で公開URLのOKを確かめる
3. 承認と投稿は、ユーザーが番号を挙げてOKを言ってから
