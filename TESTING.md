# 試験・受け入れ確認ガイド

この文書は、現在の受け入れ試験、残っている試験、過去バージョンの試験方法を整理します。静的検査、隔離ブラウザー試験、実ユーザーデータ移行は別の検証として扱います。

## 1. 現行版 V3.0.094

### 1.1 確認済みCI実行

- 結果：**18 / 18成功、失敗0件**
- 実行環境：GitHub Actions、Playwright、Chromium 159.0.8154.6
- 試験Run：[47994844038](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038)
- 試験対象コミット：`d2e7e50ab04ad68e98695b0581b4252907d61511`
- 試験Job：`147235591832`（completed / success）
- レポートArtifact：[V3.0.094-browser-acceptance-report](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038/artifacts/16138259445)

監査時点の `main` は `ad52a67fc72d4286cf064ebbcb5de606e3e797dc`。試験コミットから現在の `main` までの差分は文書・README・CHANGELOG・TESTINGの変更のみで、アプリHTMLと受け入れ試験スクリプトは変更されていません。現在の `index.html` とV3.0.094版HTMLのBlob SHAも一致しています（`39061587990d2b81c6755009b2d01955373c11f8`）。

現在の `main` に対するアプリ更新WorkflowとPagesビルドも成功しています。
- [アプリ更新Workflow](https://github.com/Show928/TextVideoEditerV3/actions/runs/47996862145)
- [Pagesビルド・デプロイ](https://github.com/Show928/TextVideoEditerV3/actions/runs/47996861596)

### 1.2 18件で確認した内容

1. 未移行用の新規Chromiumプロファイル作成。
2. 未移行状態で旧素材DBへBlob・メタデータを保存。
3. 未移行状態で共通itemsへ自動登録しない。
4. 未移行プロファイルでJavaScript例外がない。
5. 移行済み用の新規Chromiumプロファイル作成。
6. 移行済み条件でBlob・旧メタデータ・共通itemを保存。
7. 編集画面UIから新規プロジェクトを作成。
8. 編集画面の共通ライブラリ操作で素材を追加。
9. 共通linksへのuses関係同期。
10. project itemのfolderId・labelIds・favorite・追加metadataを保持。
11. uses以外のrelationを保持。
12. 素材使用先レポートからプロジェクトを照会。
13. 存在しない素材のghost linkを作らない。
14. 素材を外した際にuses linkだけを削除。
15. Undoでuses linkを再同期。
16. Redoでuses linkを再削除。
17. 再読み込み後にプロジェクト本文・Blob・linkを保持。
18. 移行済みプロファイルでJavaScript例外がない。

### 1.3 試験方法と適用範囲

- アプリはCIジョブ内のローカルHTTPサーバーから読み込みました。
- 未移行／移行済みの2種類の新規一時Chromiumプロファイルを作成し、既存ブラウザープロファイルは開いていません。
- 各プロファイルは試験終了時にcontextを閉じ、一時ディレクトリを削除する実装です。
- プロジェクトの新規作成はPlaywrightのUI操作で実行しています。
- 一方、素材Blob・旧メタデータ・移行完了マーカー、プロジェクトのfolderId・labelIds・favorite等の一部は試験スクリプトからIndexedDBへ直接投入しています。
- 移行済み状態は実際の初回移行画面を通したものではなく、テスト用migrationRunsレコードとlocalStorageマーカーを直接作成して再現しています。
- 素材の追加・解除・Undo・Redo等の一部はDOMのdispatch_event("click")でイベントを発火しています。すべてが利用者と同じ物理入力経路で操作されたわけではありません。
- 試験後のDB検査もIndexedDBを直接読み取って行っています。

したがって、この18/18は**隔離Chromium上でV3.0.094の編集画面連携・同期経路の一部を確認した結果**です。初回移行フロー、ファイルピッカーからの実素材インポート、信頼済みユーザー入力を通した全操作の完全なE2E試験を意味しません。

### 1.4 未完了・未検証の項目

1. 同一プロジェクトを複数タブから同時編集した場合の競合と更新順序。
2. IndexedDB blocked、transaction abort、書込み失敗、QuotaExceededError時の処理と再試行。
3. 実際のファイル選択UIからの素材インポート。
4. 実際の初回メタデータ移行フロー。
5. Firefox／Safari（WebKit）でのIndexedDB・Web Locks・画面動作。
6. スマートフォンでの編集画面・使用先表示・幅320pxのレイアウト。
7. 実ユーザーデータの読み取り専用棚卸しと、バックアップ後の初回移行。

### 1.5 同期失敗時のコード確認メモ

V3.0.094の `flushProjectLinkSync` は同期失敗時に保留データをMapへ戻して診断ログを記録します。一方、同一signatureの失敗では、finally節の再スケジュール条件（保留signatureが今回のsignatureと異なる場合）を満たさず、自動再試行タイマーが設定されない経路を確認しました。

これはソースコードの読み取りによる指摘であり、障害注入によるランタイム再現は未実施です。次段階で一時プロファイルに失敗を注入するテストを追加し、再試行方針を決めてから修正してください。再試行回数の上限、待機時間、恒久失敗時の利用者向け表示も設計対象です。

詳細は[V3.0.094受け入れ試験監査レポート](./reports/V3.0.094_acceptance_audit_2026-12-08.md)を参照してください。

## 2. V3.0.090 バックアップ・復元の隔離試験

- 結果：**7 / 7成功、失敗0件**（2026-12-08）。
- 対象：TextVideoEditerAcceptanceTest_ で始まるテスト専用IndexedDB。
- 主な確認：実IndexedDB置換、Date／Set／Map／TypedArray／Blob復元、keyPath不一致の書込み前拒否、同一DB複数Storeの原子性、複数DB失敗後のロールバック、Web Locks shared／exclusive競合、ページ再読み込み後のジャーナル復旧。
- 2回目のユーザー提供レポートではdbNames: []を確認し、試験用DBの後片付け完了と判断しています。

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
- V3.0.094の受け入れ試験はCIの新規一時プロファイルを使用し、既存ユーザープロファイルや実ユーザーデータを使用していません。
- 静的検査や隔離試験の成功を、実ユーザーデータ移行・すべてのブラウザーでの動作保証と同一視しません。
- 本番の初回メタデータ移行は、読み取り専用棚卸し、完全バックアップ作成・検証・端末保存確認、対象内容の確認、利用者の明示操作を必須とします。

## 5. 関連文書

- [ドキュメント一覧](./docs/README.md)
- [現行の開発状況](./docs/current/status.md)
- [継続実装計画](./docs/current/living-plan.md)
- [開発継続ルール](./docs/current/development-rules.md)
- [検証レポート一覧](./reports/README.md)
