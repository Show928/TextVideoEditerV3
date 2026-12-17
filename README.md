# TextVideoEditerV3

TextVideoEditerのアプリ本体、開発ドキュメント、ブラウザー受け入れ試験記録を管理するリポジトリです。

## 公開アプリ

- **最新版（V3.0.095）**: https://show928.github.io/TextVideoEditerV3/
- [V3.0.095 バージョン別HTML](./TextVideoEditer_Ver.3.0.095_EditorRepositorySyncRetry.html)
- [V3.0.094 バージョン別HTML](./TextVideoEditer_Ver.3.0.094_EditorRepositoryLinks.html)
- [受け入れテスト案内](https://show928.github.io/TextVideoEditerV3/acceptance-tests.html)

## 開発ドキュメント

- [ドキュメント一覧・読み方](./docs/README.md)
- [現行の開発状況](./docs/current/status.md)
- [継続実装計画（Living Plan）](./docs/current/living-plan.md)
- [開発継続ルール](./docs/current/development-rules.md)
- [V3.0.095 リリース実装計画](./docs/releases/V3.0.095/implementation-plan.md)
- [V3.0.094 リリース実装計画](./docs/releases/V3.0.094/implementation-plan.md)

## テスト・記録

- [試験方法と未検証項目](./TESTING.md)
- [受け入れ試験・静的検証レポート一覧](./reports/README.md)
- [更新履歴](./CHANGELOG.md)

## 最新の検証状況

### 完了した隔離試験

| 対象 | 結果 | 主な確認範囲 |
|---|---:|---|
| V3.0.094 編集画面・共通リンク連携 | 18 / 18 | プロジェクト管理情報、素材リンク、Undo／Redo、再読込 |
| V3.0.095 同期失敗時の再試行 | 8 / 8 | transaction abort、一時障害からの再試行、上限停止、明示flush |
| V3.0.095 複数タブ競合 | 6 / 6 | 同一Chromium内2タブ、同時更新、item／link整合性 |
| V3.0.095 DB blocked・容量エラー | 9 / 9 | blockedタイムアウト・再接続、QuotaExceededError時の失敗処理 |
| V3.0.095 正常系素材インポート | 15 / 15 | PNG・WebM、Blob SHA-256、メタデータ、プレビュー、再読込 |
| V3.0.095 ブラウザー互換性スモーク | Chromium・Firefox・WebKit 各12 / 12（計36 / 36） | IndexedDB、Web Locks、Web Crypto、PNG追加・Blob照合・再読込 |
| V3.0.095 レスポンシブ／タッチ操作 | Chromium・Firefox・WebKit 各28 / 28（計84 / 84） | 390／360／320px、横はみ出し、タブ・検索・表示切替、ダイアログ |
| V3.0.095 拡張メディア・大容量素材インポート | Chromium・Firefox・WebKit 各39 / 39（計117 / 117） | JPEG・WebP・GIF・MP3・WAV・MP4・32 MiB WAV、Blob SHA-256、プレビュー、共通items、再読込 |
| V3.0.095 ネイティブ容量超過・回復 | Chromium 21 / 21 | 192 MiB origin quota、QuotaExceededError、失敗時の既存Blob保持、容量解放後の再取込・再読込 |
| V3.0.095 DB再接続・初回メタデータ移行 | DB 9 / 9、移行UI 20 / 20 | 同期SecurityError後の再接続、blocked解除、readonly棚卸し、完全バックアップ、明示確認、メタデータ登録、旧DB不変性 |
| V3.0.090 バックアップ復元 | 7 / 7 | 専用IndexedDB上の型復元、原子性、ロールバック等 |

いずれも記録上の失敗は0件です。すべて隔離環境・合成データによる限定試験であり、全機能の完全E2Eや実ユーザーデータの安全性を保証するものではありません。

### 未完了・未検証

- macOS／iOS Safariの実機試験。Playwright WebKitは合格済みだが、Safari実機とは別の検証。
- iOS／Android実端末でのソフトウェアキーボード、セーフエリア、画面回転、物理端末上の指操作。
- 実ユーザーデータの移行。**現時点で未実施。**

初回メタデータ移行UIは、合成データの隔離Chromium試験で20 / 20成功しました。完全バックアップの生成・検証・保存、二段階の明示確認、メタデータ登録、旧DB不変性まで確認しています。DB再接続試験も同期SecurityErrorとblocked解除を含め9 / 9成功です。詳細：[修正・受け入れレポート](./reports/V3.0.095_recovery_fixes_acceptance_2026-12-17.md)、[GitHub Actions](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566)。

正常系素材インポート15 / 15は、新規一時Chromiumプロファイルで合成済み移行マーカーを使い、PNGとWebMをアプリの素材追加UIから取り込んだ試験です。初回移行UIや人間によるOSファイルダイアログ操作は対象外です。従来の9/9容量エラー試験は保存境界への決定的注入です。別途、隔離Chromiumのtmpfs上でnative QuotaExceededErrorと容量解放後の再取込を21/21で確認しました。32 MiB WAV試験はそのサイズの保存確認であり、最大サイズの保証ではありません。

素材インポート試験の詳細：[拡張メディア・大容量素材レポート](./reports/V3.0.095_extended_media_import_2026-12-11.md)。 ネイティブ容量試験：[容量超過・回復レポート](./reports/V3.0.095_native_quota_recovery_2026-12-11.md)。ブラウザー試験の詳細：[互換性レポート](./reports/V3.0.095_browser_compatibility_2026-12-11.md) ／ [レスポンシブ・タッチ操作レポート](./reports/V3.0.095_mobile_layout_2026-12-11.md)。詳細は[現行の開発状況](./docs/current/status.md)、[試験・受け入れ確認ガイド](./TESTING.md)、[検証レポート一覧](./reports/README.md)を参照してください。

## Git運用

- main へ直接コミットします。作業用ブランチとPull Requestは使用しません。
- index.html は常に最新のバージョン別アプリ本体と一致させます。
- バージョン別HTMLは履歴として保持します。
- ドキュメントのみの更新ではアプリの実行コードを変更しません。
