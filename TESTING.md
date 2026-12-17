# 試験・受け入れ確認ガイド

この文書はV3.0.095の検証結果と未完了試験をまとめる。試験の種類・対象バージョン・適用範囲を分け、隔離環境の成功を実ユーザーデータの安全性や全ブラウザー互換性の保証として扱わない。

## 1. 現行状態

- 現行アプリ：V3.0.095
- 公開先：https://show928.github.io/TextVideoEditerV3/
- 修正後アプリコミット：`017a0699553c65d96d6a53536075eb91a66117e7`
- 通常系素材インポート試験対象コミット：`918bb692ce5033e6bf2370220bbfca07ea62ced3`
- ネイティブ容量超過・回復試験対象コミット：`57a234d3d938b768b2956006c876f6013476002e`
- `index.html` とV3.0.095版HTMLのBlob SHA：`7fd5e7714f450550ca1fe88d52ff1583eeb5dcc0`（一致）
- 修正・受け入れWorkflow：[Run 50005566566](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566)（DB 9/9・移行UI 20/20成功）
- Pages Build／Deploy：[Run 50005677987](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005677987)（成功）

## 2. 受け入れ試験一覧

| 対象 | 結果 | GitHub Actions | 主な検証対象 |
|---|---:|---|---|
| V3.0.094 編集画面・共通リンク連携 | **18 / 18** | [47994844038](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038) | 未移行・移行済み条件、プロジェクト作成、素材リンク同期、Undo／Redo、再読込 |
| V3.0.095 同期失敗時の再試行 | **8 / 8** | [48028271445](https://github.com/Show928/TextVideoEditerV3/actions/runs/48028271445) | transaction abort、一時障害からの自動再試行、4回で停止、明示flush |
| V3.0.095 複数タブ競合 | **6 / 6** | [48049688713](https://github.com/Show928/TextVideoEditerV3/actions/runs/48049688713) | 2タブ同時更新5回、project itemとuses linkの整合、後続更新 |
| V3.0.095 DB blocked・容量エラー | **9 / 9** | [48102387885](https://github.com/Show928/TextVideoEditerV3/actions/runs/48102387885) | blockedタイムアウト・解除後再接続、素材選択UIでのQuotaExceededError失敗経路 |
| V3.0.090 バックアップ復元 | **7 / 7** | [V3.0.090試験レポート](./reports/V3.0.090_acceptance_2026-12-08.md) | 専用IndexedDB上の型復元、原子性、ロールバック、Web Locks等 |
| V3.0.095 正常系素材インポート | **15 / 15** | [48232928606](https://github.com/Show928/TextVideoEditerV3/actions/runs/48232928606) | PNG・WebMのfile input、Blob SHA-256一致、メタデータ、プレビュー、共通items、再読込、クリーンアップ |
| V3.0.095 ブラウザー互換性スモーク | **Chromium・Firefox・WebKit 各12 / 12（計36 / 36）** | [48780552820](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820) | IndexedDB、Web Locks、Web Crypto、PNG追加・Blob SHA-256・共通参照・再読み込み、各エンジンでクリーンアップ |
| V3.0.095 レスポンシブ／タッチ操作 | **Chromium・Firefox・WebKit 各28 / 28（計84 / 84）** | [48789023292](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292) | 390／360／320px、横はみ出し、タブ・検索・表示形式・新規作成ダイアログ |
| V3.0.095 拡張メディア・大容量素材インポート | **Chromium・Firefox・WebKit 各39 / 39（計117 / 117）** | [48791720534](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534) | JPEG・WebP・GIF・MP3・WAV・MP4・32 MiB WAV、Blob SHA-256、プレビュー、共通items、再読込 |
| V3.0.095 ネイティブ容量超過・回復 | **21 / 21** | [48797232861](https://github.com/Show928/TextVideoEditerV3/actions/runs/48797232861) | tmpfs隔離Chromium、native QuotaExceededError、失敗時の保持、容量解放後の再取込・再読込 |
| V3.0.095 DB再接続・初回メタデータ移行 | **DB 9 / 9、移行UI 20 / 20** | [50005566566](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566) | 同期SecurityError後の再接続、blocked解除、readonly棚卸し、完全バックアップ生成・検証・保存、明示確認、登録、旧DB不変性 |

上表の完了済み試験は失敗0件。ブラウザー互換性スモークはChromium・Firefox・WebKitが各12/12成功し、計36/36。V3.0.094の18/18はV3.0.094の統合試験、V3.0.095の試験は同期・障害経路等の限定試験であり、同一範囲の再実行ではない。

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

### 3.5 V3.0.095 正常系素材インポート（15 / 15）

- 環境：GitHub Actions、Playwright、Chromium 159.0.8154.6、新規一時persistent profile。
- 合成済み移行マーカーをテスト用Repository DBに作成し、移行済みプロファイルの共通metadata同期経路を確認。これは初回移行UIの試験ではない。
- 実アプリの素材追加UIをクリックし、Playwright file chooser APIで合成PNG（64×48）とWebM（2秒、320×180）を選択。アプリ通常のfile input change／import処理を通す。
- 保存Blobと元ファイルのSHA-256一致、assetLibraryの種別・MIME・容量、画像・動画のpreviewVersion=2、寸法・再生時間を確認。
- 動画のJPEGサムネイルBlob（6,291 bytes）が従来IndexedDBのblobs Storeへ保存され、共通itemsにはstorageRef.adapter=assetLibraryと既存Blobキーが登録された。
- 再読み込み後もBlob SHA-256、previewVersion、共通item、素材カードのプレビュー表示を確認。未処理JavaScript例外0件。一時プロファイルとWebrootを削除。
- **制限：** ファイル入力は自動化されたfile chooser APIで行い、人間のOSダイアログ操作ではない。PNG・WebMの2形式のみ。初回移行UI、音声・他形式、大容量、Firefox／Safari、スマートフォンは対象外。
- Artifact：[JSONレポート](https://github.com/Show928/TextVideoEditerV3/actions/runs/48232928606/artifacts/16251735090)。
- 詳細：[V3.0.095正常系素材インポートレポート](./reports/V3.0.095_normal_import_acceptance_2026-12-09.md)。

### 3.6 V3.0.090 バックアップ復元（7 / 7）

- 復元関数を専用テストDB上で実行した過去の隔離試験。
- 実ユーザーの本番DB、現行版の初回メタデータ移行、OS強制終了・電源断は対象外。
- 詳細：[V3.0.090復元試験レポート](./reports/V3.0.090_acceptance_2026-12-08.md)。

### 3.6 V3.0.095 ブラウザー互換性スモーク（Chromium・Firefox・WebKit各12 / 12）

- GitHub Actions：[Run 48780552820](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820)。
- Chromium Artifact：[16520376154](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820/artifacts/16520376154)。Firefox Artifact：[16521635780](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820/artifacts/16521635780)。WebKit Artifact：[16520986570](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820/artifacts/16520986570)。
- 各ブラウザーで新規一時プロファイルを作成し、合成migration markerと128×72 PNGだけを使用。
- IndexedDB create/write/read、Web Locks排他ロック、Web Crypto SHA-256、アプリ起動、素材追加UI、メタデータ登録、Blob SHA-256一致、共通items参照、再読み込み後の保持、JS例外なし、一時データ削除を確認。
- Chromium・Firefox・WebKitはそれぞれ12/12成功、合計36/36、失敗0件。
- **制限：** PNGのみのスモーク試験。Playwright WebKitはmacOS／iOS Safari実機を意味しない。Safari実機、モバイルUI、WebM／音声／大容量は対象外。
- 詳細：[V3.0.095ブラウザー互換性レポート](./reports/V3.0.095_browser_compatibility_2026-12-11.md)。

### 3.7 V3.0.095 レスポンシブ表示・タッチ操作（3エンジン各28 / 28）

- GitHub Actions：[Run 48789023292](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292)。Chromium Artifact：[16523973646](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292/artifacts/16523973646)、Firefox Artifact：[16523118976](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292/artifacts/16523118976)、WebKit Artifact：[16523734262](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292/artifacts/16523734262)。
- 390×844、360×800、320×720 CSS px、deviceScaleFactor 2、Playwright `has_touch=True` のタッチ入力エミュレーション。
- 各幅でプロジェクト／素材ライブラリのdocumentElement・body scrollWidthを検査。全エンジン・全幅でページ全体の横はみ出しなし。
- 素材ライブラリへのタッチ切替、検索詳細パネルと入力、リスト／グリッド切替、プロジェクト画面への復帰、新規作成ダイアログの幅内表示、名前入力後のキャンセルを確認。
- JavaScript例外なし。一時プロファイルとWebrootの削除を確認。各エンジン28/28、合計84/84成功。
- **制限：** 実iOS／Android端末、OSキーボード、セーフエリア、画面回転、編集タイムライン、実素材の編集操作は対象外。Playwrightのタッチエミュレーションであり、実端末の認証ではない。
- 詳細：[V3.0.095レスポンシブ・タッチ操作レポート](./reports/V3.0.095_mobile_layout_2026-12-11.md)。

### 3.8 V3.0.095 拡張メディア形式・大容量素材インポート（各39 / 39、合計117 / 117）

- GitHub Actions：[Run 48791720534](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534)。
- Chromium Artifact：[16525112875](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534/artifacts/16525112875)、Firefox Artifact：[16525304662](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534/artifacts/16525304662)、WebKit Artifact：[16525309846](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534/artifacts/16525309846)。
- 各エンジンで新規一時プロファイル、合成migration marker、合成ファイル7件を使用。素材追加UIのfile inputからJPEG・WebP・GIF・MP3・WAV・MP4・32 MiB WAVを投入。
- 7件すべてのBlob保存と元ファイルSHA-256一致、種別・MIME・容量メタデータ、共通 `items` の保存先参照、再読み込み後のBlob・メタデータ・カード表示を確認。
- JPEG／WebP／GIFは画像プレビューと寸法、MP3／WAVは再生時間と波形、MP4は再生時間・映像寸法・JPEGサムネイルを確認。
- 32 MiB WAV（音声データ32 MiB＋WAVヘッダー44 bytes）は保存・SHA-256・再生時間メタデータまで確認。アプリの8 MiB／90秒ガードで波形デコードを回避。
- Chromium・Firefox・WebKitは各39/39成功、計117/117、失敗0件。JavaScript未処理例外なし。一時プロファイル・Webroot・合成ファイルを削除。
- WAV MIMEはブラウザーにより `audio/wav`／`audio/x-wav`／`audio/vnd.wave` の別名で報告されるため、これらを許容。
- **制限：** 32 MiB保存は最大サイズやネイティブ容量上限の保証ではなく、ネイティブquota枯渇・回復試験ではない。音声の実出力再生、長時間動画全編・シーク、初回移行UI、手動OSファイルダイアログ、実Safari、iOS／Android実端末、実ユーザーデータは対象外。
- 詳細：[V3.0.095拡張メディア・大容量素材レポート](./reports/V3.0.095_extended_media_import_2026-12-11.md)。

### 3.9 V3.0.095 ネイティブ容量超過・回復（21 / 21）

- GitHub Actions：[Run 48797232861](https://github.com/Show928/TextVideoEditerV3/actions/runs/48797232861)。[JSON Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48797232861/artifacts/16528032046)。
- Ubuntu runner上で新規Chromium persistent profileを320 MiBのtmpfsへ隔離。Chromiumのorigin quota実測値は192 MiB（201,326,592 bytes）。CDP quota overrideは使用していない。
- 合成baseline Blob（103,809,024 bytes）を保存後、同サイズのIndexedDB追加書込みがcommit時にabortし、transaction errorが `QuotaExceededError` になることを確認。IndexedDBのput差替え・エラー注入なし。
- 素材ライブラリの通常UIから約99 MiBの合成WAVを追加すると容量不足通知が表示され、失敗素材のBlob／メタデータは作成されず、baseline Blobは保持された。
- baseline Blobだけを削除し、IndexedDBキーの消失を確認。origin quotaは同じ192 MiBのまま、usageは103,832,917 bytesから24,984 bytesに減少。
- 同じWAV（103,809,068 bytes）をUIから再取込でき、Blob SHA-256（`914304476ae8b5696fdaddb782164575e840294e3009cec5268989ce49bcdfaf`）、素材メタデータ、共通itemsのassetLibrary参照、再読込後の素材カードを確認。
- **21 / 21成功、未処理JavaScript例外0件。** 一時profile、Webroot、合成ファイル、320 MiB tmpfsを削除。
- **制限：** Linux CI上のtmpfsで制御したChromium quotaであり、物理端末や通常利用環境の既定quotaを測定したものではない。Firefox／WebKit／Safari実機、iOS／Android実端末、初回移行UI、手動OSファイルダイアログ、実ユーザーデータは対象外。
- 詳細：[V3.0.095 ネイティブ容量超過・回復レポート](./reports/V3.0.095_native_quota_recovery_2026-12-11.md)。

### 3.10 V3.0.095 DB接続再試行・初回メタデータ移行修正（DB 9 / 9、移行UI 20 / 20）

- GitHub Actions：[Run 50005566566](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566)、[Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566/artifacts/17093211673)。
- DB接続試験：同期 `SecurityError` 後の再接続、共通DB version upgrade blockedの12秒エラー、blocker解放後の再接続と必須Storeを確認。9/9成功。
- 初回移行UI試験：合成の旧DBにプロジェクト1件・素材1件・フォルダー1件・関連1件を作成。復旧候補を「後で確認」で閉じても保持、読み取り検査前後の旧DB不変、移行プレビュー成功を確認。
- 完全バックアップ `.tvebackup`（20,703 bytes）を作成し、ZIP／CRC／DBレコード／バイナリ参照を検証。警告0件。Playwrightのダウンロード先に保存されたことを確認。
- バックアップ保存確認と移行内容確認の両方を明示しない限り登録ボタンが無効。両方の確認後に限り、共通Repositoryへmetadataを登録。
- 合成データの登録結果：items 2（project 1・asset 1）、folders 1、labels 1、links 1。migration auditを確認。
- 移行前後の旧DBスナップショット比較で、旧プロジェクト本文・素材Blob・autosave・recoveryDraft・旧メタデータが不変。未処理page error 0件。一時プロファイル・Webroot・合成バックアップを削除。
- 詳細：[V3.0.095修正・受け入れレポート](./reports/V3.0.095_recovery_fixes_acceptance_2026-12-17.md)。
- **制限：** GitHub Actions上の隔離Chromiumと合成データによるUI試験。Safari実機、Firefox／WebKitでの移行UI、iOS／Android実端末、実ユーザーデータ移行は対象外。

## 4. 未完了・未検証の試験

| 優先度 | 試験 | 未確認の内容 |
|---|---|---|
| 高 | 実ユーザーデータ | 読み取り専用棚卸し、完全バックアップ、指紋・件数照合。移行そのものは未実施 |
| 中 | macOS／iOS Safari実機 | Playwright WebKitの限定スモークは12/12成功。Safari実機でのIndexedDB・ファイル操作は未検証 |
| 中 | iOS／Android実端末 | OSキーボード、セーフエリア、画面回転、実機での編集・素材管理操作 |
| 中 | 異なるブラウザー・端末間の競合 | 同一Chromium内2タブ以外の同期挙動 |

## 5. 実行順

1. macOS／iOS Safari実機でIndexedDB・Web Locks・素材の追加／再読込を確認する。Playwright WebKitの結果をSafari実機の合格扱いにしない。
2. iOS／Android実端末でOSキーボード、セーフエリア、画面回転、主要操作を確認する。
3. DB接続拒否・恒久障害の通知、再試行・復旧経路を隔離環境で検証する。
4. 実ユーザーデータは読み取り専用棚卸し・完全バックアップ・対象確認を別途行い、利用者の明示操作があるまで移行しない。

## 6. 安全範囲

- 受け入れ試験は新規一時プロファイルと合成データを基本とし、既存ユーザープロファイルや本番DBを開かない。
- 試験用プロファイル・データは試験終了時に削除する。ネイティブquota試験では320 MiBの一時tmpfs上にChromium profileを置き、tmpfsも終了時に解除する。
- QuotaExceededErrorの注入試験とネイティブquota枯渇試験を混同しない。
- 静的検査・隔離ブラウザー試験の成功を、実ユーザーデータ移行・全ブラウザー互換性・全操作の完全E2Eと同一視しない。
- 実ユーザーデータの移行・変更・削除は、読み取り専用棚卸し、完全バックアップ作成・検証・端末保存確認、対象内容確認、利用者の明示操作がそろうまで行わない。

## 7. 関連文書

- [開発状況](./docs/current/status.md)
- [Living Plan](./docs/current/living-plan.md)
- [開発継続ルール](./docs/current/development-rules.md)
- [検証レポート一覧](./reports/README.md)
- [更新履歴](./CHANGELOG.md)
