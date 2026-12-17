# 検証レポート一覧

試験結果の原本をバージョン別に管理します。静的検査、隔離ブラウザー試験、実ユーザーデータ移行は別の検証として扱います。

| バージョン | レポート | 主な内容 |
|---|---|---|
| V3.0.090 | [受け入れ試験結果](./V3.0.090_acceptance_2026-12-08.md) | IndexedDB復元・型復元・原子性・ロールバック等、7 / 7成功 |
| V3.0.091 | [静的検証](./V3.0.091_static_validation_2026-12-08.md) | バックアップ必須ゲートの静的確認 |
| V3.0.092 | [静的検証](./V3.0.092_static_validation_2026-12-08.md) | プロジェクト／素材UI統一の静的確認 |
| V3.0.093 | [静的検証](./V3.0.093_static_validation_2026-12-08.md) | 素材管理メタデータの共通化 |
| V3.0.094 | [静的検証・ブラウザー受け入れ](./V3.0.094_static_validation_2026-12-08.md) | 静的検証と隔離Chromium試験18 / 18成功 |
| V3.0.094監査 | [受け入れ試験監査](./V3.0.094_acceptance_audit_2026-12-08.md) | CIログ・コミット適用範囲・テスト手法・未検証項目・再試行課題 |
| V3.0.095 | [同期再試行受け入れ](./V3.0.095_sync_retry_acceptance_2026-12-08.md) | transaction abort後の自動再試行・上限停止・明示flush回復、8 / 8成功 |
| V3.0.095 | [複数タブ同期受け入れ](./V3.0.095_multitab_sync_acceptance_2026-12-08.md) | 2タブ同時更新5回・後続更新・item／link整合性、6 / 6成功 |
| V3.0.095 | [DB障害・容量エラー受け入れ](./V3.0.095_storage_failure_acceptance_2026-12-08.md) | DB blockedタイムアウト／解除後再接続、素材追加UIのQuotaExceededError失敗経路、9 / 9成功 |
| V3.0.095 | [正常系素材インポート・プレビュー受け入れ](./V3.0.095_normal_import_acceptance_2026-12-09.md) | PNG・WebMの実ファイル入力、Blob SHA-256一致、メタデータ・プレビュー・共通items、再読み込み、15 / 15成功 |
| V3.0.095 | [ブラウザー互換性スモーク](./V3.0.095_browser_compatibility_2026-12-11.md) | Chromium・Firefox・WebKit各12 / 12成功、計36 / 36 |
| V3.0.095 | [レスポンシブ／タッチ操作受け入れ](./V3.0.095_mobile_layout_2026-12-11.md) | 390／360／320px、Chromium・Firefox・WebKit各28 / 28成功、計84 / 84 |
| V3.0.095 | [拡張メディア・大容量素材インポート](./V3.0.095_extended_media_import_2026-12-11.md) | JPEG・WebP・GIF・MP3・WAV・MP4・32 MiB WAV、Chromium・Firefox・WebKit各39 / 39成功、計117 / 117 |
| V3.0.095 | [ネイティブ容量超過・回復受け入れ](./V3.0.095_native_quota_recovery_2026-12-11.md) | tmpfs隔離Chromiumでnative QuotaExceededError → 失敗時保全 → 容量解放 → 約99 MiB WAV再取込、21 / 21成功 |
| V3.0.095 | [DB接続再試行・初回メタデータ移行UI](./V3.0.095_db_open_recovery_and_initial_metadata_migration_2026-12-13.md) | 非同期DB接続エラー・blocked upgrade 9 / 9成功。初回移行UIは8 / 9成功だが、移行プレビューで openDB スコープエラーを検出し未完了 |
| V3.0.095修正 | [DB再接続・初回メタデータ移行修正](./V3.0.095_recovery_fixes_acceptance_2026-12-17.md) | 同期SecurityError後の再接続を含むDB試験9 / 9、完全バックアップから明示確認・メタデータ登録までの移行UI 20 / 20成功 |

## V3.0.094試験監査

- [受け入れ試験監査レポート](./V3.0.094_acceptance_audit_2026-12-08.md)

## 最新の実ブラウザー試験

- [V3.0.095 DB再接続・移行UI修正試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/50005566566/artifacts/17093211673)
- [V3.0.095 ネイティブ容量超過・回復試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48797232861)
- [V3.0.095 初回メタデータ移行UI・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/49001165215)
- [V3.0.095 DB接続エラー・再試行・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/49000325105)
- [V3.0.095 拡張メディア・大容量素材インポート試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48791720534)

- [V3.0.095 レスポンシブ／タッチ操作試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48789023292)
- [V3.0.095 ブラウザー互換性スモーク・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48780552820)

- [V3.0.095 正常系素材インポート試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48232928606/artifacts/16251735090)

- [V3.0.095 DB障害・容量エラー試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48102387885)
- [V3.0.095 複数タブ同期試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48049688713)
- [V3.0.095 同期再試行試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/48028271445)
- [V3.0.094 編集画面・共通リンク試験・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038)

## 解釈上の注意

- 静的検査は構文・ID・ファイル整合性などを確認するもので、実UI操作を保証しません。
- 隔離ブラウザー試験は一時プロファイルとテストデータを使った試験で、実ユーザーデータの移行完了を意味しません。
- V3.0.090はバックアップ復元機能の専用検証版であり、アプリ本体のリリース更新ではありません。
