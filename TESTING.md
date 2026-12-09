# 試験・受け入れ確認ガイド

この文書はV3.0.095の検証結果と未完了試験をまとめる。試験の種類・対象バージョン・適用範囲を分け、隔離環境の成功を実ユーザーデータの安全性や全ブラウザー互換性の保証として扱わない。

## 1. 現行状態

- 現行アプリ：V3.0.095
- 公開先：https://show928.github.io/TextVideoEditerV3/
- 2026-12-09の整理開始時点のmain：`28f8a789179d4ac4fd83c0370f83b5be58538dc1`
- `index.html` とV3.0.095版HTMLのBlob SHA：`2dc79967a22d67799191c057279666e189e0400d`（一致）
- Pages Deploy： [GitHub Actions Run 48103327082](https://github.com/Show928/TextVideoEditerV3/actions/runs/48103327082)（成功）

## 2. 受け入れ試験一覧

| 対象 | 結果 | GitHub Actions | 主な検証対象 |
|---|---:|---|---|
| V3.0.094 編集画面・共通リンク連携 | **18 / 18** | [47994844038](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038) | 未移行・移行済み条件、プロジェクト作成、素材リンク同期、Undo／Redo、再読込 |
| V3.0.095 同期失敗時の再試行 | **8 / 8** | [48028271445](https://github.com/Show928/TextVideoEditerV3/actions/runs/48028271445) | transaction abort、一時障害からの自動再試行、4回で停止、明示flush |
| V3.0.095 複数タブ競合 | **6 / 6** | [48049688713](https://github.com/Show928/TextVideoEditerV3/actions/runs/48049688713) | 2タブ同時更新5回、project itemとuses linkの整合、後続更新 |
| V3.0.095 DB blocked・容量エラー | **9 / 9** | [48102387885](https://github.com/Show928/TextVideoEditerV3/actions/runs/48102387885) | blockedタイムアウト・解除後再接続、素材選択UIでのQuotaExceededError失敗経路 |
| V3.0.090 バックアップ復元 | **7 / 7** | [V3.0.090試験レポート](./reports/V3.0.090_acceptance_2026-12-08.md) | 専用IndexedDB上の型復元、原子性、ロールバック、Web Locks等 |

すべて失敗0件。V3.0.094の18/18はV3.0.094の統合試験、V3.0.095の3試験はV3.0.095で追加した同期・障害経路の限定試験であり、同一範囲の再実行ではない。

## 3. 試験ごとの条件と制限

### 3.1 V3.0.094 編集画面・共通リンク連携（18 / 18）

- 環境：GitHub Actions、Playwright、Chromium 159.0.8154.6。
- 新規一時Chromiumプロファイルを未移行用・移行済み用に作成。既存ユーザープロファイルは使用していない。
- プロジェクト作成はPlaywright UIから実行。素材Blob、旧素材メタデータ、移行マーカー、プロジェクト管理属性の一部はテストコードからIndexedDBへ直接投入。
- 素材の追加・解除・Undo・Redoの一部はDOMイベントで発火。利用者と同じ物理入力経路のフルE2Eではない。
- 初回移行画面、正常系のファイルピッカーによる実素材インポート、別ブラウザー・スマートフォンは対象外。
- 詳細：[V3.0.094試験監査](./reports/V3.0.094_acceptance_audit_2026-12-08.md)。

### 3.2 V3.0.095 同期失敗時の再試行（8 / 8）

- 対象：同期API `scheduleProjectLinkSync`／`flushProjectLinkSync`。
- テスト用migration markerと合成プロジェクトを一時プロファイルへ作成。IndexedDBのreadwrite `items + links` トランザクションにabortを注入。
- 一時障害では初回abort後の2回目で同期成功。継続障害では初回を含む最大4回で自動試行を停止し、保留データを明示flushで回復。
- 編集画面全体のフルE2E、DB blocked、QuotaExceededErrorは別試験。
- 詳細：[V3.0.095同期再試行レポート](./reports/V3.0.095_sync_retry_acceptance_2026-12-08.md)。

### 3.3 V3.0.095 複数タブ競合（6 / 6）

- 同一Chromiumコンテキストの同一オリジン2ページでIndexedDBを共有。
- BroadcastChannelで同一projectIdの異なる同期スナップショットを5回同時投入。最終project item名とuses linkのasset IDが同じ更新元に属することを確認。
- 順序を指定した後続更新も確認。JavaScript例外なし。一時プロファイル削除済み。
- 同期APIを用いた限定試験であり、編集画面全体の2タブ操作、別ブラウザー・別端末は対象外。
- 詳細：[V3.0.095複数タブ同期レポート](./reports/V3.0.095_multitab_sync_acceptance_2026-12-08.md)。

### 3.4 V3.0.095 DB blocked・QuotaExceededError（9 / 9）

- DB blocked：別ページが共通DB v1接続を保持。テスト専用コピーだけDB_VERSIONを2へ変更してopenを試し、約11.7秒で明示エラー、接続解除後の再接続を確認。
- 容量エラー：素材ライブラリの実ファイル選択UIからテストPNGを投入し、legacy `blobs` Storeへの最初の `put` にQuotaExceededErrorを決定的に注入。
- 失敗通知、素材登録の抑止、失敗Blob・メタデータが作成されないこと、事前保存した既存Blobの保持を確認。
- **制限：** QuotaExceededErrorはアプリの保存境界への注入であり、ブラウザーのネイティブ容量上限を実際に使い切った試験ではない。正常系の実ファイル保存・プレビュー生成も未検証。
- 詳細：[V3.0.095 DB障害レポート](./reports/V3.0.095_storage_failure_acceptance_2026-12-08.md)。

### 3.5 V3.0.090 バックアップ復元（7 / 7）

- 復元関数を専用テストDB上で実行した過去の隔離試験。
- 実ユーザーの本番DB、現行版の初回メタデータ移行、OS強制終了・電源断は対象外。
- 詳細：[V3.0.090復元試験レポート](./reports/V3.0.090_acceptance_2026-12-08.md)。

## 4. 未完了・未検証の試験

| 優先度 | 試験 | 未確認の内容 |
|---|---|---|
| 高 | 正常系の実素材インポート | ファイル選択、Blob保存、メタデータ登録、プレビュー生成、再読込後の保持 |
| 高 | 初回メタデータ移行UI | 移行プレビュー、バックアップ確認、明示操作、登録後の整合性 |
| 高 | 実ユーザーデータ | 読み取り専用棚卸し、完全バックアップ、指紋・件数照合。移行そのものは未実施 |
| 中 | Firefox／Safari（WebKit） | IndexedDB、Web Locks、ファイル選択、保存・再読込 |
| 中 | スマートフォン | タッチ操作、編集・素材管理、390／360／320px幅 |
| 中 | ネイティブ容量上限と回復 | 実容量上限の挙動、容量解放後の再試行 |
| 中 | DB接続拒否・恒久障害 | 利用者向け診断、再試行、復旧案内 |
| 中 | 異なるブラウザー・端末間の競合 | 同一Chromium内2タブ以外の同期挙動 |

## 5. 実行順

1. 新規一時プロファイルで正常系の実素材インポートをE2E確認する。
2. FirefoxとSafari／WebKitでIndexedDB・Web Locks・素材保存を確認する。
3. PC・スマートフォンと320px幅で主要操作を確認する。
4. DB接続拒否・恒久障害・ネイティブ容量上限の試験方法を、既存データに影響しない隔離環境で設計する。
5. 初回移行UIを合成データの隔離環境で通し、最後に実データの読み取り専用棚卸しと完全バックアップの検証へ進む。

## 6. 安全範囲

- 受け入れ試験は新規一時プロファイルと合成データを基本とし、既存ユーザープロファイルや本番DBを開かない。
- 試験用プロファイル・データは試験終了時に削除する。
- QuotaExceededErrorの注入試験とネイティブquota枯渇試験を混同しない。
- 静的検査・隔離ブラウザー試験の成功を、実ユーザーデータ移行・全ブラウザー互換性・全操作の完全E2Eと同一視しない。
- 実ユーザーデータの移行・変更・削除は、読み取り専用棚卸し、完全バックアップ作成・検証・端末保存確認、対象内容確認、利用者の明示操作がそろうまで行わない。

## 7. 関連文書

- [開発状況](./docs/current/status.md)
- [Living Plan](./docs/current/living-plan.md)
- [開発継続ルール](./docs/current/development-rules.md)
- [検証レポート一覧](./reports/README.md)
- [更新履歴](./CHANGELOG.md)
