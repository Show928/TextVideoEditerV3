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

- V3.0.095 静的検証：成功。`index.html` とV3.0.095版HTMLのSHA一致。
- V3.0.095 同期失敗時の隔離Chromium試験：8 / 8成功、失敗0件。
- V3.0.095 複数タブ同期競合の隔離Chromium試験：6 / 6成功、失敗0件。
- V3.0.095 DB blocked・QuotaExceededError失敗経路の隔離Chromium試験：9 / 9成功、失敗0件（QuotaExceededErrorはアプリ保存境界への決定的注入。ネイティブ容量上限の実枯渇試験ではない）。
- V3.0.094 編集画面・共通リンク試験：18 / 18成功、失敗0件。
- V3.0.090 バックアップ復元受け入れ試験：7 / 7成功、失敗0件。
- 実ユーザーデータの初回移行：未実施。
- ネイティブ容量上限を実際に使い切る試験、正常系の素材実インポート、Safari／Firefox、スマートフォン：未完了。DB blockedと容量エラーのアプリ失敗経路は隔離Chromiumで確認済み。

詳細は[現行の開発状況](./docs/current/status.md)と[検証レポート一覧](./reports/README.md)を参照してください。

## Git運用

- main へ直接コミットします。作業用ブランチとPull Requestは使用しません。
- index.html は常に最新のバージョン別アプリ本体と一致させます。
- バージョン別HTMLは履歴として保持します。
- ドキュメントのみの更新ではアプリの実行コードを変更しません。
