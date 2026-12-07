# TextVideoEditerV3 — Browser acceptance test

このリポジトリは、TextVideoEditer のバックアップ／復元機能に関するブラウザー受け入れ試験を行うためのテスト用サイトです。

## 現在のテストページ

- `/` — HTTPS・IndexedDB・トランザクション・Web Locks の実環境チェック
- テストは `TextVideoEditerAcceptanceTest_` で始まる専用 IndexedDB だけを使用します。
- 本番DB名（`TextVideoEditerAssets`、`TextVideoEditerRepository`、`TextVideoEditerRestoreJournal`）は開きません。

## 注意

このページはブラウザー実行環境の基礎確認用です。TextVideoEditer V3.0.089 の本番復元関数を使う完全受け入れ試験とは別物であり、全体復元・本番ロールバックの合格を意味しません。完全試験には配布済み V3.0.090 テストキットのページを別途配置する必要があります。

## GitHub Pages

Settings → Pages → Build and deployment → Source を **GitHub Actions** に設定してください。設定後、`main` への push で自動公開します。
