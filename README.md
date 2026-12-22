# Design Notes 公開手順（無料）

## 1. GitHubにアップロード
1. https://github.com でアカウントを作成（無料）
2. 右上の「+」→ **New repository**。名前は `design-notes`、**Public** を選んで作成
3. 「uploading an existing file」から次の4つをドラッグして Commit
   - `index.html`
   - `fetch_articles.py`
   - `articles.json`
   - `README.md`（なくても可）
4. 自動更新の設定ファイルは、フォルダ名が `.` で始まるためアップロードで漏れやすいです。
   **Add file → Create new file** を開き、ファイル名欄に `.github/workflows/update.yml` と入力
   （`/` を打つとフォルダになります）。`update.yml` の中身を貼り付けて Commit

## 2. サイトを公開
**Settings → Pages** で Source を `Deploy from a branch`、Branch を `main` / `(root)` にして Save。
数分後、`https://（ユーザー名）.github.io/design-notes/` で見られます。

## 3. 初回の記事取得
**Actions** タブ → `update-articles` → **Run workflow**。
成功すると `articles.json` が更新され、ページに記事と画像が並びます。以降は2日おきに自動実行されます。

## うまくいかないとき
- Actions の実行ログに `OK` / `FAIL` が媒体ごとに出ます。FAIL の媒体はRSSのURLが違う可能性があります。
  `fetch_articles.py` 上部の `FEEDS` を直せば直ります。
- 媒体を足したいときも `FEEDS` に1行追加するだけです。
- 画像は元サイトのものを表示しているだけで、保存・転載はしていません。個人の閲覧用としてお使いください。

