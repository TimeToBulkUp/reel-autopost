# 初期設定（最初の1回だけ）

Claude Codeをこのフォルダで開き、「READMEの初期設定を一緒に進めて」と頼めば、順番に案内してくれます。

## 1. Instagramをプロアカウントにする
アプリの設定から「クリエイター」か「ビジネス」に切り替える（非公開アカウントでは使えない）。

## 2. 動画の置き場所を作る（GitHub Pages）
Instagramは、公開URLから動画を取りに来ます。
1. GitHubに公開リポジトリ `reel-autopost` を作り、このフォルダをpushする
2. リポジトリの Settings → Pages で、mainブランチの / (root) を公開する

※ 投稿前の動画・投稿文も、URLを知っている人は見られる状態になります。

## 3. アクセストークンを取る（Meta for Developers）
1. https://developers.facebook.com で開発者登録し、Instagram用のアプリを作る
2. 左メニューの Instagram → API setup with Instagram login（business login）を開く
3. 自分のInstagramアカウントを追加する
4. アカウントの横の Generate token を押し、ログインしてトークンをコピーする
   （権限は instagram_business_basic と instagram_business_content_publish）

自分のアカウントだけに使うなら、アプリ審査は不要です。画面の表記は変わることがあります。

## 4. .env を作る
`.env.example` を `.env` という名前でコピーし、メモ帳で3つの値を入れる。
トークンはパスワードと同じ扱いです。チャットに貼ったり、GitHubに上げたりしないでください。

## 5. 確認
    python post.py check

# 新しい動画が届いたら（毎回）

1. チャットで受け取った `reels_*.zip` を、展開せずに `inbox` フォルダへ入れる
2. Claude Codeに「新しい動画を取り込んで」と頼む
3. 内容を見て「15から20、投稿していいよ」のように承認する

01〜14は手動で投稿済みとして登録してあります（動画ファイルは入っていません）。
