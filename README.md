# 初期設定（最初の1回だけ）

Claude Codeをこのフォルダで開き、「READMEの初期設定を一緒に進めて」と頼めば、順番に案内してくれます。

コマンドは `python post.py ...` ですが、Windowsで `python` が動かない場合は `py post.py ...` を使ってください。

## 1. Instagramをプロアカウントにする
アプリの設定から「クリエイター」か「ビジネス」に切り替える（非公開アカウントでは使えない）。

## 2. 動画の置き場所を作る（GitHub Pages）
Instagramは、公開URLから動画を取りに来ます。
1. GitHubに公開リポジトリ `reel-autopost` を作り、このフォルダをpushする
2. リポジトリの Settings → Pages で、mainブランチの / (root) を公開する

※ 投稿前の動画・投稿文も、URLを知っている人は見られる状態になります。

## 3. アクセストークンを取る（Meta for Developers）

2025年以降に作ったアプリでは、以前の「Instagramログインによる API設定」は選べません。
代わりに**統合ログイン（Instagram API with Unified Login）**を使います。

1. https://developers.facebook.com で開発者登録する
2. 右上の「マイアプリ」→「アプリを作成」
   - ユースケースは **「その他」**、アプリタイプは **「ビジネス」**
3. ビジネスポートフォリオを作り、アプリに紐づける
   - https://business.facebook.com で作成（無料。個人でも作れる）
   - 作ったばかりのFacebookアカウントだと断られることがある。時間をおいて再挑戦する
4. アプリの左メニュー → Instagram → **「API setup with Unified login」** を開く
5. 設定（configuration）を作る
   - 権限に **instagram_basic** と **instagram_content_publish** が入っていること
   - リダイレクトURLは https のものが必要。GitHub PagesのURLをそのまま使える
6. 「Generate access tokens」で自分のInstagramアカウントを追加する
   - Instagram側で招待の承認が必要（設定 → ウェブサイトの権限 → アプリとウェブサイト → テスター招待）
7. 「Generate token」を押してトークンをコピーする
   - **表示は1回だけ**。閉じる前にメモ帳へ貼る

自分のアカウントだけに使うなら、アプリ審査は不要です（Standard Accessで足ります）。
画面の表記は変わることがあります。

## 4. .env を作る
`.env.example` を `.env` という名前でコピーし、メモ帳で3つの値を入れる。
`IG_USERNAME` は必須です（投稿先を特定し、別アカウントへの誤投稿を防ぎます）。
トークンはパスワードと同じ扱いです。チャットに貼ったり、GitHubに上げたりしないでください。

## 5. 確認
    python post.py check

# 新しい動画が届いたら（毎回）

1. チャットで受け取った `reels_*.zip` を、展開せずに `inbox` フォルダへ入れる
2. Claude Codeに「新しい動画を取り込んで」と頼む
3. 内容を見て「15から20、投稿していいよ」のように承認する

01〜14は手動で投稿済みとして登録してあります（動画ファイルは入っていません）。

# トークンの期限

    python post.py refresh

残り日数を表示します。期限が近づいたら、手順3の「Generate token」でトークンを作り直し、
`.env` の `IG_ACCESS_TOKEN` を貼り替えてください（統合ログインには自動延長の仕組みがありません）。
