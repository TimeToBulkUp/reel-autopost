# 英単語アカウント

「訳さず覚える英単語」シリーズの投稿データ。投稿先は @newstyleenglishstudy。
共通の決まり・しくみ・トークンの取り方は、親フォルダの CLAUDE.md にある。

## このアカウントだけの決まり
- 投稿文は日本語。単語は半角英小文字なので、zipの `slug` は省略してよい（`word` がそのままファイル名になる）
- 01〜14は手動で投稿済み（動画ファイルなし）。投稿済みとして登録してある
- `トークン入力.bat` はこのフォルダの `.env` を書き換える
- 2026-12-23 から、動画・サムネイル・投稿文の作成から投稿まで、英単語担当のトーク（Claude Code）で行う。チャット側のClaudeに zip を作ってもらう流れも残してあり、どちらでもよい（親の CLAUDE.md「新しい動画を作る・取り込む」）
- Claude Code で作るときの指示書は `英単語/動画の作り方.md`（15〜64番を作ったチャット側のClaudeが書いた）。作る前に必ず読む

## 制作ツール（このPCでの使い方）
- 場所は `%USERPROFILE%\LocalProjects\reel-maker`（リポジトリの外。公開しない）。`英単語/制作ツール.zip` は元のzipで、コミットしない
- 指示書の `py make.py …` は、このPCでは専用の環境（venv、Python 3.13）の Python で動かす：

      cd $env:USERPROFILE\LocalProjects\reel-maker
      .\.venv\Scripts\python.exe make.py preview 単語

- 音声モデルは `%USERPROFILE%\.reel-maker`、ブラウザは playwright の chromium。準備は済んでいる
- 2026-12-23 に確認済み：指示書のコードと zip の中身は同じ。16番 mouse を描き直すと実際の動画と同じ見た目になる。見本 cup で voice → render が Windows でも通った（1本約84秒、形式と音量も今の動画と同じ）
- `all` / `pack` は zip を `英単語/inbox` に直接入れる。作るだけなら `preview` / `voice` / `render`（出力は `out/`）
- PCには別に ffmpeg も winget で入れてある（確認用。ツール自体は imageio-ffmpeg の ffmpeg を使う）

## 状況（2026-12-23 時点）
- 動画は15〜64の50本を取り込み済み。動画は全本20秒・1080×1920・H.264＋AAC、投稿文は全本2200文字以内
- **15番はAPI経由で投稿済み**（2026-12-23、https://www.instagram.com/reel/DhSSfa5Jdw7/ ）
- **16〜64番も同じ日にまとめて投稿済み**（49本。ユーザーの指示）。01〜64がすべて投稿済みで、次は65番から
- `.env` の `IG_USERNAME` は設定済み

## 未解決・やりかけ
- 済み（2026-12-23）：トークンを作り直して `トークン入力.bat` で入力、`.env` の `MEDIA_BASE_URL` を `…/reel-autopost/英単語` に修正。
  `check` で「フォルダ: 英単語 → 投稿先: @newstyleenglishstudy」「公開URL: OK」を確認済み。
  （日本語のフォルダ名がURLに入ると止まる不具合を `post.py` で修正済み）
1. 古いトークン（チャットに貼られた値）を、Instagramの 設定 → ウェブサイトの権限 → アプリとウェブサイト で連携解除して無効にしたかは**未確認**。ユーザーに確かめる
2. 65番からの動画づくり（未着手）。単語と、見本 cup を使うかはユーザーが決める。**承認の言葉があるまで `approve` しない**
3. タスクスケジューラへの登録（未着手）。承認済みの投稿ができてから、ユーザーのOKを得て行う
