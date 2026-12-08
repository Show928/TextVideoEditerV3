# 試験・受け入れ確認ガイド

この文書は、現在の受け入れ試験、残っている試験、過去バージョンの試験方法を整理します。各試験の詳細結果は reports/ に保管します。

## 1. 現行版 V3.0.094

### 完了した隔離Chromium試験

- 結果：**18 / 18成功、失敗0件**
- 実行環境：Chromium 159.0.8154.6（Playwright）
- 実行方法：新規の一時ユーザープロファイルを未移行／移行済みの2種類作成。
- 主な確認：未移行時の旧保存経路維持、移行済み時の共通素材item登録、編集画面からのプロジェクト作成・素材追加、共通 uses link同期、既存管理属性と別relationの保持、使用先照会、ghost link抑止、素材解除、Undo／Redo、再読み込み後の本文・Blob・link維持。
- 一時プロファイルはジョブ終了時に削除。実ユーザーデータは使用していません。

[実行ログ・JSON Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038)  
[試験結果レポート](./reports/V3.0.094_static_validation_2026-12-08.md)

### 未完了の受け入れ試験

1. 複数タブから同一プロジェクトを編集した場合の競合・更新順序。
2. 共通DBのblocked、transaction abort、書込み失敗、容量不足（QuotaExceededError）と再試行。
3. Safari／FirefoxでのIndexedDB・Web Locks・画面動作。
4. スマートフォンでの編集画面・使用先表示・幅320pxのレイアウト。
5. 実ユーザーデータの棚卸しと初回メタデータ移行（明示確認・完全バックアップの後に限る）。

### 再試験時の基本手順

- 本番とは分離した新規ブラウザープロファイルを使用する。
- テスト対象プロジェクト・素材はダミーデータを使う。
- IndexedDBの書込み前後で items、links、旧DBの本文・Blobを照合する。
- 実行結果、ブラウザー／OS、プロファイルの状態、失敗内容をJSONまたはログに残す。
- 試験終了後にテスト用プロファイルを破棄する。
- 実ユーザーデータの移行・削除は、受け入れ試験とは分離し、事前バックアップと利用者の明示操作なしに行わない。

## 2. V3.0.090 バックアップ・復元の隔離試験

- 結果：**7 / 7成功、失敗0件**（2026-12-08）。
- 対象：TextVideoEditerAcceptanceTest_ で始まるテスト専用IndexedDB。
- 主な確認：実IndexedDB置換、Date／Set／Map／TypedArray／Blob復元、keyPath不一致の書込み前拒否、同一DB複数Storeの原子性、複数DB失敗後のロールバック、Web Locks shared／exclusive競合、ページ再読み込み後のジャーナル復旧。
- 2回目のユーザー提供レポートでは dbNames: [] を確認し、試験用DBの後片付け完了と判断しています。

[V3.0.090 試験結果](./reports/V3.0.090_acceptance_2026-12-08.md)  
[旧復元試験ページ](https://show928.github.io/TextVideoEditerV3/TextVideoEditer_RecoveryAcceptanceTest_V3.0.090.html)

この試験はV3.0.089から抽出した復元関数をテスト専用DBで実行したもので、実ユーザーデータや本番DBの復元を意味しません。Web Locksの競合はWorkerによる別実行コンテキスト試験で、実際の複数タブ試験ではありません。OS強制終了・電源断も再現していません。

## 3. 過去バージョンの静的検証

- [V3.0.091 静的検証](./reports/V3.0.091_static_validation_2026-12-08.md)
- [V3.0.092 静的検証](./reports/V3.0.092_static_validation_2026-12-08.md)
- [V3.0.093 静的検証](./reports/V3.0.093_static_validation_2026-12-08.md)
- [V3.0.094 静的検証・受け入れ結果](./reports/V3.0.094_static_validation_2026-12-08.md)

## 4. 安全範囲

- V3.0.090の復元試験は専用プレフィックスのDBだけを操作します。本番DB（TextVideoEditerAssets、TextVideoEditerRepository、TextVideoEditerRestoreJournal）は対象外です。
- V3.0.094の受け入れ試験は新規一時プロファイルを使用し、実ユーザープロファイルや実ユーザーデータは使用していません。
- 静的検査や隔離試験の成功を、実ユーザーデータ移行・すべてのブラウザーでの動作保証と同一視しません。
- 本番の初回メタデータ移行は、読み取り専用棚卸し、完全バックアップ作成・検証・端末保存確認、対象内容の確認、利用者の明示操作を必須とします。

## 5. 関連文書

- [ドキュメント一覧](./docs/README.md)
- [現行の開発状況](./docs/current/status.md)
- [継続実装計画](./docs/current/living-plan.md)
- [開発継続ルール](./docs/current/development-rules.md)
