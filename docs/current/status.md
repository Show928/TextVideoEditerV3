# TextVideoEditer 開発状況

- 更新日：2026-12-17
- 現行アプリ：**V3.0.095 EditorRepositorySyncRetry**
- 公開URL：https://show928.github.io/TextVideoEditerV3/
- リポジトリ：https://github.com/Show928/TextVideoEditerV3
- 詳細設計・変更履歴：[Living Plan](./living-plan.md)
- 試験の詳細：[TESTING.md](../../TESTING.md) ／ [検証レポート一覧](../../reports/README.md)

## 1. 現在のリポジトリ・公開状態

| 項目 | 確認結果 |
|---|---|
| ブランチ | `main` のみ |
| 最新アプリ修正コミット | `017a0699553c65d96d6a53536075eb91a66117e7` |
| ブラウザー互換性試験対象main | `7023fb25f5c1c1db087545e448f904f4f43d9a99` |
| 正常系素材インポート試験対象コミット | `918bb692ce5033e6bf2370220bbfca07ea62ced3` |
| ネイティブ容量超過・回復試験対象コミット | `57a234d3d938b768b2956006c876f6013476002e` |
| 最新アプリ | V3.0.095 |
| `index.html` Blob SHA | `7fd5e7714f450550ca1fe88d52ff1583eeb5dcc0` |
| V3.0.095版HTML Blob SHA | `7fd5e7714f450550ca1fe88d52ff1583eeb5dcc0` |
| HTMLファイル数 | 9 |
| DB修正・隔離受け入れWorkflow | [Run 50005566566](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566) 成功 |
| GitHub Pages Build／Deploy | [Run 50005677987](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005677987) 成功 |

`index.html` とV3.0.095版HTMLのBlob SHAは一致している。同期DB再試行と初回メタデータ移行の修正を反映。アプリバージョンはV3.0.095を維持し、Pages Build／Deployも成功。

## 2. 実装済みの主な機能

| 領域 | 状態 | 内容 |
|---|---|---|
| プロジェクト／素材管理UI | 実装済み | 共通ヘッダー、タブ、フォルダーカード、パンくず、複数選択、ファイル操作パネル |
| 共通リポジトリ | 実装済み | `items`、`folders`、`labels`、`links`、`migrationRuns` |
| 明示的メタデータ移行 | コード実装・隔離試験済み | readonly棚卸し、指紋照合、完全バックアップ検証・保存確認、明示操作後のmetadata登録 |
| 編集画面との連携 | 実装済み | プロジェクト情報と素材使用関係を共通 `items / links` へ同期 |
| 同期失敗時の再試行 | 実装済み | 400ms・1,200ms・3,000ms、初回を含め最大4回。上限後は保留し、明示flushで再送可能 |
| 障害時の基本処理 | 隔離試験済み | 同期SecurityError後のPromise再接続、DB blockedタイムアウト・解除後再接続、QuotaExceededError時の素材追加失敗処理 |

## 3. 完了した受け入れ試験

| 対象 | 結果 | 試験の範囲 |
|---|---:|---|
| V3.0.094 編集画面・共通リンク連携 | **18 / 18** | 隔離Chromium。UI経由の一部操作とテストコードによるDBデータ投入を併用 |
| V3.0.095 同期失敗時の再試行 | **8 / 8** | transaction abort注入、上限4回、明示flushによる回復 |
| V3.0.095 複数タブ競合 | **6 / 6** | 同一Chromium内の2タブで同時更新5回と順序指定更新 |
| V3.0.095 DB blocked・容量エラー | **9 / 9** | blockedタイムアウト・再接続、素材選択UIからのQuotaExceededError失敗経路 |
| V3.0.095 正常系素材インポート | **15 / 15** | PNG・WebMの実ファイル入力、Blob SHA-256、メタデータ、プレビュー、共通items、再読み込み |
| V3.0.095 ブラウザー互換性スモーク | **Chromium・Firefox・WebKit 各12 / 12（計36 / 36）** | IndexedDB、Web Locks、Web Crypto、PNG追加、Blob照合、再読み込み、クリーンアップ |
| V3.0.095 レスポンシブ／タッチ操作 | **Chromium・Firefox・WebKit 各28 / 28（計84 / 84）** | 390／360／320px、横はみ出し、タブ・検索・表示切替、ダイアログ |
| V3.0.095 拡張メディア・大容量素材インポート | **Chromium・Firefox・WebKit 各39 / 39（計117 / 117）** | JPEG・WebP・GIF・MP3・WAV・MP4・32 MiB WAV、Blob SHA-256、プレビュー、共通items、再読込 |
| V3.0.095 ネイティブ容量超過・回復 | **21 / 21** | 192 MiB origin quotaの隔離Chromium、QuotaExceededError、失敗保全、容量解放後の再取込 |
| V3.0.095 DB再接続・初回メタデータ移行 | **DB 9 / 9、移行UI 20 / 20** | 同期SecurityError、blocked解除、backup生成・検証・明示確認、metadata登録、旧DB不変性 |
| V3.0.090 バックアップ復元 | **7 / 7** | 復元機能の専用隔離DB試験。現行アプリの初回移行試験ではない |

すべて失敗0件。各試験のRun・試験条件・制限は[TESTING.md](../../TESTING.md)と[検証レポート一覧](../../reports/README.md)に記録している。

### 正常系素材インポート試験の範囲

- 新規一時Chromiumプロファイルと合成ファイルを使用。
- 合成の移行完了マーカーを使った移行済み経路の試験。初回移行UI・バックアップゲートは対象外。
- アプリの素材追加UIからPNG（64×48）とWebM（2秒、320×180）を入力。
- 元ファイルと保存BlobのSHA-256一致、メタデータ、画像・動画プレビュー、動画JPEGサムネイル、共通items参照を確認。
- 再読み込み後のBlob・メタデータ・共通item・カードプレビューを確認。
- ファイル入力はPlaywright file chooser APIによる自動入力。人間によるOSダイアログ操作ではない。
- この15/15試験の対象はPNG／WebM。追加形式・音声・32 MiB WAVは別途[拡張メディア試験](../../reports/V3.0.095_extended_media_import_2026-12-11.md)で検証済み。実Safari・実端末は別項目。
- 詳細：[正常系素材インポート受け入れレポート](../../reports/V3.0.095_normal_import_acceptance_2026-12-09.md)。

### 拡張メディア・大容量素材試験（117 / 117）

- Chromium・Firefox・WebKit各39/39成功。合成のJPEG／WebP／GIF／MP3／WAV／MP4／32 MiB WAVを素材追加UIから入力。
- すべてのBlobでSHA-256一致、共通items参照、再読み込み後の保持を確認。画像寸法・プレビュー、音声の再生時間・波形、MP4の映像寸法・JPEGサムネイルを確認。
- 32 MiB WAVの保存に成功したが、ネイティブquotaを枯渇させた試験ではない。
- 詳細：[拡張メディア・大容量素材レポート](../../reports/V3.0.095_extended_media_import_2026-12-11.md)、[GitHub Actions](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534)。

### ネイティブ容量超過・回復試験（21 / 21）

- Linux CIの320 MiB tmpfs上に新規Chromium profileを作成。Chromiumが報告したorigin quotaは192 MiBで、CDP overrideは未使用。
- 99 MiB baseline保存後の追加書込みでnative `QuotaExceededError` を確認。素材追加UIの失敗通知、baseline保持、失敗素材未登録を検証。
- baseline削除後、同じ約99 MiB WAVを素材追加UIから再取込。Blob SHA-256、メタデータ、共通items参照、再読込後のカード表示を確認。
- 21/21成功、未処理JavaScript例外0件。一時profile・tmpfs・Webroot・合成WAVを削除。
- 詳細：[容量超過・回復レポート](../../reports/V3.0.095_native_quota_recovery_2026-12-11.md) ／ [GitHub Actions](https://github.com/Show928/TextVideoEditerV3/actions/runs/48797232861)。
- 制限：Linux CI上のChromiumの隔離quota試験。物理端末の既定quota、Safari／Firefox／WebKit、モバイル実機は未検証。

### DB再接続・初回メタデータ移行UI（DB 9 / 9、移行UI 20 / 20）

- 修正コミット：[017a0699](https://github.com/Show928/TextVideoEditerV3/commit/017a0699553c65d96d6a53536075eb91a66117e7)。同期 `SecurityError` 後のPromise再接続を修正し、DB blocked解除後の再接続を確認。
- 移行モジュールの旧DB読み取りとプロジェクト本文取得を、アプリ本体IIFE内の読み取り専用Bridge経由へ統一。バックアップ作成・検証・ダウンロードも本体IIFEのBackup Bridge経由に変更。
- 初回移行UIは合成データで、読み取り検査・プレビュー・完全バックアップ生成／検証／保存・二段階の明示確認・metadata登録まで20/20成功。
- 登録は合成の一時プロファイル内のみ。旧DBのプロジェクト本文・素材Blob・autosave・recoveryDraftは前後比較で不変。
- 詳細：[修正・受け入れレポート](../../reports/V3.0.095_recovery_fixes_acceptance_2026-12-17.md) ／ [GitHub Actions](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566)。

## 4. 未完了・未検証の項目

| 優先度 | 項目 | 現状 |
|---|---|---|
| 高 | 実ユーザーデータの移行 | 未実施。読み取り専用棚卸し・完全バックアップ・内容確認・明示操作が必要 |
| 中 | macOS／iOS Safari実機 | Playwright WebKitは12/12成功。Safari実機でのIndexedDB・ファイル操作は未検証 |
| 中 | iOS／Android実端末 | OSキーボード、セーフエリア、画面回転、実機上の編集・素材管理操作は未検証 |
| 中 | 別ブラウザー・別端末間の同時編集 | 同一Chromium内2タブ以外は未検証 |

ブラウザー互換性試験の詳細：[互換性レポート](../../reports/V3.0.095_browser_compatibility_2026-12-11.md)。レスポンシブ試験：[タッチ操作・画面幅レポート](../../reports/V3.0.095_mobile_layout_2026-12-11.md)。3エンジン各28/28はPlaywrightのタッチエミュレーションであり、iOS／Android実端末の確認ではない。

## 5. 次の作業順

1. **ブラウザー互換性**：macOS／iOS Safari実機でIndexedDB、Web Locks、素材追加・再読み込みを確認する。Playwright WebKitとSafari実機は別扱いとする。
2. **実端末検証**：iOS／AndroidでOSキーボード、セーフエリア、画面回転と主要操作を確認する。
3. **実ユーザーデータ移行準備**：まず本番プロファイルの読み取り専用棚卸しと完全バックアップを別工程で行う。実際の登録は利用者の明示操作があるまで実施しない。

## 6. データ保護上の固定条件

- 既存の素材DBスキーマ、Object Store、キー、Blob保存形式を不用意に変更しない。
- プロジェクト本文、素材Blob、サムネイル、自動保存、復旧データ、編集履歴を共通管理のために複製・削除しない。
- 試験は新規の一時プロファイルと合成データを基本とし、試験終了後に削除する。ネイティブquota試験ではChromium profileを320 MiBのtmpfsへ隔離し、tmpfsも解除する。
- 実ユーザーデータの移行・更新・削除は、読み取り棚卸し、完全バックアップの作成・検証・保存確認、対象内容の確認、利用者の明示操作より前に実行しない。
- 静的検査・隔離試験の成功を、実データ移行や全ブラウザーでの動作保証と同一視しない。
