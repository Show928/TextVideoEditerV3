# TextVideoEditer 更新履歴

## V3.0.095 — 2026-12-17 修正・受け入れ

- 共通RepositoryのDB open処理を修正。Promiseキャッシュを `indexedDB.open()` 呼び出し前に設定し、同期 `SecurityError` 後に拒否済みPromiseが残らないようにした。request error／blocked timeout／connection close時も対象Promiseだけをcacheから解除する。
- 初回移行モジュールのscriptスコープ依存を解消。アプリ本体IIFE内に読み取り専用旧DBブリッジを設け、Store一覧・Blobキー・プロジェクト本文を明示APIから取得する。
- バックアップ作成・ZIP検証・ダウンロード開始も本体IIFE内のBackup Bridge経由に変更。バックアップ確認前に移行ボタンが有効にならない制御を維持。
- DB接続再試験：同期SecurityError後の再接続、別タブupgrade blocked、blocker解放後の再接続を **9 / 9成功**。
- 初回メタデータ移行UI：合成データの隔離Chromiumで **20 / 20成功**。読み取り検査、移行プレビュー、.tvebackup生成・ZIP／CRC検証・保存、バックアップ保存確認、移行内容の明示確認、メタデータ登録、旧DBスナップショット不変性を確認。
- GitHub Actions：[Run 50005566566](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566)、[検証Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566/artifacts/17093211673)。
- 詳細：[V3.0.095修正・受け入れレポート](./reports/V3.0.095_recovery_fixes_acceptance_2026-12-17.md)。
- 修正コミット：[017a0699](https://github.com/Show928/TextVideoEditerV3/commit/017a0699553c65d96d6a53536075eb91a66117e7)。`index.html` とV3.0.095版HTMLのBlob SHAは `7fd5e7714f450550ca1fe88d52ff1583eeb5dcc0` で一致。Pages Build／Deploy [50005677987](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005677987) 成功。
- この移行UI試験は合成データの一時プロファイル内のみ。実ユーザーデータの移行は未実施。

## V3.0.095 — 2026-12-08
- 共通プロジェクト素材リンク同期が失敗した際、同一スナップショットを保持して自動再試行する制御を追加。
- 初回試行後、400ms・1,200ms・3,000msの段階的バックオフで最大3回再試行（初回を含め最大4回）。
- 新しい編集内容が発生した場合は古い再試行を取り消して最新スナップショットを優先。
- 再試行上限後は保留データと診断情報を維持し、無限ループを防止。明示flushで再送可能。
- テスト専用Chromiumプロファイルでtransaction abortを注入し、回復・4回での停止・明示flush回復を確認：8 / 8成功、失敗0件。
- 既存DBスキーマ、プロジェクト本文、素材Blob、サムネイル、自動保存、復旧データは変更なし。本番データ移行も未実施。
- [V3.0.095同期再試行試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48028271445)
- 2タブを同時起動する競合試験を追加。同一projectIdの異なる素材リンクで5回同時更新し、project itemとlinkの整合性・後続更新を確認：6 / 6成功、失敗0件。
- [V3.0.095複数タブ同期試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48049688713)
- 同じく隔離Chromium上で別タブによるIndexedDB version upgrade blockedを発生させ、12秒タイムアウトとブロック解除後の再接続を確認。
- 素材ライブラリの実ファイル選択UIからQuotaExceededErrorを注入し、Blob／素材メタデータを作成せず、既存Blobを保持することを確認。9 / 9成功。
- 上記9/9はIDBObjectStore.put境界への決定的なQuotaExceededError注入試験。別途、Chromiumの隔離プロファイルを320 MiB tmpfsに置き、実測192 MiB origin quotaでnative QuotaExceededErrorを発生させる試験を実施。素材追加UIの失敗通知・既存Blob保持・baseline解放後の同じWAV再取込・SHA-256・再読み込み保持まで **21 / 21成功**。
- [V3.0.095 DB障害受け入れ試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48102387885)
- V3.0.095正常系素材インポート試験を追加し、隔離Chromiumで15 / 15成功。PNG・WebMの実ファイル入力、Blob保存、プレビュー生成、共通items同期、再読み込み保持を確認。
- [V3.0.095 正常系素材インポート・プレビュー試験（15 / 15成功）](https://github.com/Show928/TextVideoEditerV3/actions/runs/48232928606)。新規一時ChromiumプロファイルでPNG／WebMを素材追加UIから入力し、Blob SHA-256、assetLibrary metadata、画像／動画preview、JPEGサムネイル、共通items同期、再読み込み後の保持を確認。合成移行マーカーを使った試験であり、初回移行UI・実ユーザーデータは対象外。
- ブラウザー互換性スモークを追加。隔離Chromium・Firefox・WebKitでIndexedDB、Web Locks、Web Crypto、PNG追加、Blob SHA-256、共通items参照、再読み込み保持を各12 / 12成功、合計36 / 36。失敗0件。
- [ブラウザー互換性試験 Run 48780552820](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820)。Chromium Artifact：[16520376154](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820/artifacts/16520376154)、Firefox Artifact：[16521635780](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820/artifacts/16521635780)、WebKit Artifact：[16520986570](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820/artifacts/16520986570)。
- Playwright WebKitはSafari実機と同一ではない。macOS／iOS Safari実機は未検証。
- レスポンシブ／タッチ操作試験を追加。390／360／320pxで、プロジェクト／素材ライブラリの横はみ出しなし、タブ・検索・表示形式切替、新規作成ダイアログの表示・キャンセルをChromium・Firefox・WebKitで各28 / 28成功、計84 / 84。実端末・OSキーボード・セーフエリアは対象外。
- [レスポンシブ／タッチ操作試験 Run 48789023292](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292)。Chromium Artifact：[16523973646](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292/artifacts/16523973646)、Firefox Artifact：[16523118976](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292/artifacts/16523118976)、WebKit Artifact：[16523734262](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292/artifacts/16523734262)。
- 拡張メディア形式・大容量素材インポート受け入れ試験を追加。JPEG／WebP／GIF／MP3／WAV／MP4／32 MiB WAVを素材追加UIから入力し、Blob SHA-256、メタデータ、画像プレビュー、音声波形、MP4サムネイル、共通items、再読み込み保持を確認。Chromium・Firefox・WebKitで各39/39、計117/117成功、失敗0件。
- [拡張メディア受け入れ試験 Run 48791720534](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534)。Chromium Artifact：[16525112875](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534/artifacts/16525112875)、Firefox Artifact：[16525304662](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534/artifacts/16525304662)、WebKit Artifact：[16525309846](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534/artifacts/16525309846)。
- 32 MiB WAVのBlob保存・再読み込みを確認したが、ネイティブ容量上限の枯渇・回復試験ではない。Playwright file chooserによる自動入力、合成migration markerの隔離試験であり、初回移行UI・実ユーザーデータは対象外。
- [ネイティブ容量超過・回復受け入れ試験 Run 48797232861](https://github.com/Show928/TextVideoEditerV3/actions/runs/48797232861)、[JSON Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48797232861/artifacts/16528032046)。
- V3.0.095アプリ本体のHTML・DBスキーマは変更なし。今回の更新は受け入れ試験コード・文書のみ。

## V3.0.094 — 2026-12-08
- 編集画面の中央保存経路から、共通リポジトリのプロジェクトitemと素材使用linksをデバウンス同期。
- 同期対象のプロジェクト管理情報は差分更新し、既存labelIds・folderId・favoriteを維持。
- 共通 items / links を同一トランザクションで更新し、共通DBに存在しない素材のghost linkを作らない。
- 素材使用先レポートは共通linksが有効な場合にプロジェクト名と使用先情報を表示。
- 旧DBのスキーマ、プロジェクト本文、素材Blob、自動保存、復旧データ、編集履歴の保存先は変更なし。
- Chromium 159.0.8154.6の隔離一時プロファイルによる実ブラウザー受け入れ試験：18 / 18成功、失敗0件。実ユーザーデータ移行、複数タブ競合、Safari／Firefox、スマートフォン試験は未実施。
- [受け入れ試験ログ・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038)

## V3.0.093 — 2026-12-08
- バックアップ確認付きの明示的メタデータ移行が完了したプロファイルに限り、素材管理の共通リポジトリブリッジを有効化。
- 素材名・種別・容量・お気に入り・タグ・フォルダー・MIME・波形・fingerprint等を共通itemsへ同期。
- 素材フォルダーの作成・名前変更・親移動・削除を共通foldersへ同期。
- 素材Blob・サムネイル実体・プロジェクト本文・自動保存・復旧データは従来DBに維持。
- 実ブラウザー受け入れ試験と実ユーザーデータ移行は未実施。

## V3.0.092 — 2026-12-08
- プロジェクトと素材ライブラリの複数選択モードを統一。
- 素材ライブラリにフォルダーカードを追加し、パンくずと連動した階層移動を実装。
- フォルダーツリーは折りたたみ式ファイル操作パネル内の補助機能として維持。
- DBスキーマ、素材Blob、プロジェクト本文、自動保存、復旧データの保存先・形式は変更なし。

## V3.0.091 — 2026-12-08
- 共通管理のメタデータ登録前に完全バックアップの作成・検証・端末保存確認を必須化。
- バックアップ前後に移行元指紋を照合し、対象が変化した場合は登録を停止。

## 公開・更新の運用
- GitHub main へ直接コミット。作業用ブランチとPRは使わない。
- 公開URLの index.html が常に最新の本体アプリ。
- バージョン別HTMLは履歴として維持し、Actionsが最新バージョンを index.html に同期。
- 更新時はこのファイルにも変更内容・検証状況を追記し、チャットで報告する。

## リリース別実装計画

- [V3.0.091](./docs/releases/V3.0.091/implementation-plan.md)
- [V3.0.092](./docs/releases/V3.0.092/implementation-plan.md)
- [V3.0.093](./docs/releases/V3.0.093/implementation-plan.md)
- [V3.0.095](./docs/releases/V3.0.095/implementation-plan.md)
- [V3.0.094](./docs/releases/V3.0.094/implementation-plan.md)

現行の継続的な設計・運用方針は [docs/README.md](./docs/README.md) を参照してください。
