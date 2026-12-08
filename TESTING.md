# 試験・受け入れ確認ガイド

この文書は、現在の受け入れ試験、残っている試験、過去バージョンの試験方法を整理します。静的検査、隔離ブラウザー試験、実ユーザーデータ移行は別の検証として扱います。

## 1. 現行版 V3.0.095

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

1. 同一プロジェクトを複数タブから同時更新する試験はV3.0.095で実施済み（5回の同時更新と後続更新の順序確認、6 / 6成功）。異なる端末・ブラウザー間は未検証。
2. transaction abort後の上限付き再試行はV3.0.095で8 / 8確認済み。DB blockedの12秒タイムアウトとブロック解除後の再接続も確認済み。QuotaExceededErrorは実UIの失敗処理を決定的注入で確認済み。ネイティブ容量上限の枯渇、DB接続拒否、恒久障害時の利用者向け通知は未検証。
3. 実際のファイル選択UIからの素材インポート。
4. 実際の初回メタデータ移行フロー。
5. Firefox／Safari（WebKit）でのIndexedDB・Web Locks・画面動作。
6. スマートフォンでの編集画面・使用先表示・幅320pxのレイアウト。
7. 実ユーザーデータの読み取り専用棚卸しと、バックアップ後の初回移行。

### 1.5 V3.0.094で確認した再試行課題とV3.0.095での対応

V3.0.094のコード監査で、同一signatureの同期失敗時に自動再試行が設定されない経路を確認しました。この問題はV3.0.095で修正し、テスト専用Chromiumプロファイルでtransaction abortを注入して、初回失敗後の再試行成功、4回での打ち切り、上限後の明示flush回復を確認しました（8 / 8成功）。

詳細：[V3.0.094監査](./reports/V3.0.094_acceptance_audit_2026-12-08.md)、[V3.0.095試験記録](./reports/V3.0.095_sync_retry_acceptance_2026-12-08.md)。

### 1.6 V3.0.095 同期失敗時の再試行

- 結果：**8 / 8成功、失敗0件**。
- 実行：GitHub Actions [Run 48028271445](https://github.com/Show928/TextVideoEditerV3/actions/runs/48028271445)。
- 環境：Playwright／Chromium 159.0.8154.6、新規の一時Chromiumプロファイル。
- 障害注入：IndexedDBのreadwrite `items` + `links` トランザクションだけを対象にabortを注入。
- 一時障害：初回abort後の2回目の試行で同期成功（初回含む2試行、abort 1回）。
- 継続障害：自動試行は初回を含め4回で停止し、共通itemは作成されない。
- 回復：上限到達後も保留した同期データを明示flushし、共通item登録が成功。
- JavaScript例外：0件。テスト用一時プロファイルは閉じて削除。
- テスト用migration markerと合成プロジェクトを直接作成し、同期APIの `scheduleProjectLinkSync` / `flushProjectLinkSync` を呼び出しています。編集画面のフルUI操作、DB blocked、QuotaExceededErrorの試験ではありません（複数タブは別の1.8節で検証）。
- [試験記録](./reports/V3.0.095_sync_retry_acceptance_2026-12-08.md) / [Run・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48028271445)

### 1.7 残っているV3.0.095以降の試験

1. DB blocked、QuotaExceededError、DB接続拒否、恒久障害時の利用者向け通知。
2. 実際のファイル選択UIからの素材インポート。
3. 実際の初回メタデータ移行フロー。
4. Firefox／Safari（WebKit）、スマートフォンでの動作。
5. 実ユーザーデータの読み取り専用棚卸しと、バックアップ後の初回移行。

### 1.9 V3.0.095 DB blocked・容量エラー処理の隔離Chromium試験

- 結果：**9 / 9成功、失敗0件**。
- 実行：GitHub Actions [Run 48102387885](https://github.com/Show928/TextVideoEditerV3/actions/runs/48102387885)。
- Artifact：[V3.0.095-storage-failure-acceptance-report](https://github.com/Show928/TextVideoEditerV3/actions/runs/48102387885/artifacts/16186937881)。
- 環境：Playwright／Chromium 159.0.8154.6、新規の一時Chromiumプロファイル2つ。両プロファイルとも試験後に削除。
- DB blocked試験：ブロッカー用ページが共通DB v1接続を保持し、テスト専用コピーだけDB_VERSIONを2へ上げてopenを試行。アプリの12秒タイムアウトが約11.7秒で明示エラーを返すこと、ブロッカー接続解除後にDB v2（folders／items／labels／links／migrationRuns）を再オープンできることを確認。
- 容量エラー処理：素材ライブラリの実ファイル選択UI（`#hubLibraryInput`）からテストPNGを投入。テスト用プロファイル内で最初のlegacy `blobs` 書き込みにだけ `DOMException('QuotaExceededError')` を注入し、アプリの `saveBlob` 失敗分岐・利用者通知を確認。
- 容量エラー後も事前保存した既存Blobは保持され、失敗したBlobと素材メタデータは作成されない。未処理JavaScript例外は0件。
- **重要な制限：** QuotaExceededErrorはIndexedDB `IDBObjectStore.put` の境界へ決定的に注入したものです。ブラウザーのネイティブ容量割当を実際に使い切った試験ではありません。ネイティブ容量上限、Safari／Firefoxごとのquota挙動は別途検証が必要です。
- DB blocked試験では実際の別ページ接続によるバージョン更新ブロックを使いましたが、DB_VERSIONを上げたのはテスト用コピーだけです。公開アプリ本体・ユーザープロファイル・本番DBは変更していません。

詳細レポート：[V3.0.095 DB障害受け入れ試験](./reports/V3.0.095_storage_failure_acceptance_2026-12-08.md)。

### 1.8 V3.0.095 複数タブ同期競合の隔離試験

- Run：[48049688713](https://github.com/Show928/TextVideoEditerV3/actions/runs/48049688713)、Artifact ID：`16162866537`。
- 試験対象コミット：`23899199c76d3f75b9cd10533f4f2fd15def1a68`。
- 環境：Playwright／Chromium、新規の一時プロファイル。同一オリジンの2ページで共通IndexedDBを共有。
- 結果：**6 / 6成功、失敗0件**。
- 2タブをBroadcastChannelの同一合図で起動し、同一projectIdに異なるプロジェクト名・素材IDを同時同期する試験を5回実施。両タブの同期結果はすべて`ok:true`で、最終project itemの表示名と`uses` linkの素材IDが同じ更新元に一致。
- 別試験でTab Aの同期完了後にTab Bから更新し、後続のTab Bのプロジェクト名・素材linkが最終状態へ反映されることを確認。
- JavaScript例外0件。一時プロファイルは終了後に削除。
- テスト用migration marker・合成素材2件・合成プロジェクトを直接作成し、`scheduleProjectLinkSync`／`flushProjectLinkSync` APIを実行。編集画面全体を2タブで操作するE2E、別ブラウザー／別端末、実ユーザーデータは対象外。

詳細：[V3.0.095複数タブ同期受け入れレポート](./reports/V3.0.095_multitab_sync_acceptance_2026-12-08.md)。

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
