# HTTPSテストサイトの設定・実行手順

## 1. GitHub Pagesを有効化

1. このリポジトリの **Settings → Pages** を開く。
2. **Build and deployment → Source** を **GitHub Actions** にする。
3. 保存する。

この設定はリポジトリの管理者が一度行います。ワークフローから自動変更する設定にはしていません。

## 2. 公開ワークフロー

`.github/workflows/pages.yml` は `main` への push と手動実行に対応します。Actions タブで **Deploy browser acceptance test to GitHub Pages** の実行状況を確認します。

## 3. 公開URL

公開後のURLは次の形式です。

`https://show928.github.io/TextVideoEditerV3/`

デプロイ成功をActionsで確認するまでは、公開済みとは扱いません。

## 4. テスト実行

1. HTTPSのページを開き、実行環境の表示で安全なコンテキスト・IndexedDB・Web Locksを確認する。
2. 「環境テストを実行」を押し、IndexedDB読み書き、トランザクション中断、テストDB間の補償ロールバック模擬、Web Locksを確認する。
3. 「再読み込み復旧テスト」を押し、テスト用ジャーナルからの再読み込み復旧を確認する。
4. JSONレポートを保存する。
5. 「テストDBを削除」で専用DBを削除する。

## 5. 試験上の制限

- 使用するDB名は `TextVideoEditerAcceptanceTest_` で始まる専用DBのみ。
- TextVideoEditer本番のIndexedDB名・データにはアクセスしない。
- このサイトのトップページはブラウザー環境のスモークテスト。V3.0.089の本番復元コーディネーターを通した完全受け入れ試験ではない。
- 複数DBのロールバックは補償処理を模擬したテストであり、本番復元処理そのものの合格証明ではない。
- 再読み込み試験はOS強制終了・電源断の再現ではない。
- 実データの復元を試す前に、完全受け入れ試験ページをこのリポジトリへ別途配置し、ソース一致を再検証する。

## 6. トラブル時

- Pagesのデプロイが `configure-pages` で失敗する場合、Settings → Pages の Source が GitHub Actions か再確認する。
- `GITHUB_TOKEN` でPagesサイトを自動で有効化する設定は使用していない。
- テストDB削除が blocked の場合、同じサイトを開いた別タブを閉じてから再実行する。
