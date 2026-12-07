# HTTPS受け入れテスト

## 公開ページ

- サイト: https://show928.github.io/TextVideoEditerV3/
- 完全試験: https://show928.github.io/TextVideoEditerV3/TextVideoEditer_RecoveryAcceptanceTest_V3.0.090.html

GitHub Pagesは `main` ブランチのルートから公開します。現在のPagesビルド方式はブランチ公開（Jekyll）です。Actions専用デプロイ方式へ切り替えないでください。

## V3.0.090 完全試験

1. 完全試験ページをHTTPSで開く。
2. 実行環境欄で安全なコンテキスト、IndexedDB、Web Locks、Dedicated Workerが利用可能か確認する。
3. 「実IndexedDB・Web Locks試験を実行」を押す。
4. 各試験の合否を確認し、JSONレポートを保存する。
5. 「ページ再読み込み復旧試験」を実行し、再読み込み後の結果を確認する。
6. 「このテストの一時DBを削除」でテストDBを削除する。

## 検証対象

- V3.0.089から抽出した復元関数6個（SHA-256はHTML内の `PRODUCTION_FUNCTION_HASHES` に記録）
- IndexedDBの既存DBオープンとスキーマ・Store構成照合
- Date、Set、Map、TypedArray、Blobの復元
- keyPath不一致時の書込み前拒否
- 一意Index違反による、複数ObjectStoreを含む1トランザクションの原子性
- 2つ目のDB復元失敗後に、先行DBを退避データから戻すロールバック手順
- Workerを使ったWeb Locksのshared/exclusive競合
- ページ再読み込み後のテストジャーナル復旧シミュレーション

## 安全性と制限

- 操作対象のDB名は `TextVideoEditerAcceptanceTest_` で始まる名前に限定。関数呼び出し直前にも検査します。
- テストページのスクリプトはIIFE内に隔離し、復元関数をグローバル公開しません。
- アプリ本番DB（`TextVideoEditerAssets`、`TextVideoEditerRepository`、`TextVideoEditerRestoreJournal`）は開きません。
- 複数DBロールバックはV3.0.089の単一DB復元関数と退避スナップショットを使った受け入れテスト用手順です。アプリ全体の起動復旧コーディネーターや実ユーザーデータの復元を保証しません。
- Web Locks試験はWorkerによる別実行コンテキスト競合です。実際の2ブラウザータブを使った検証とは異なります。
- 再読み込み試験はページ再読み込みのシミュレーションです。OSの強制終了・電源断を再現しません。
- Chromiumでのローカル実行はこの実行環境の管理者ポリシーによりブロックされました。GitHub Pages上でのネイティブIndexedDB/Web Locks試験は、ページ公開後に対応ブラウザーで実行してください。

## 基礎スモークテスト

トップページではHTTPS、IndexedDB、Blob、Web Locks等の基本API確認も行えます。
