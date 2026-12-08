# TextVideoEditerV3

TextVideoEditer の本体アプリとブラウザー受け入れテストを公開しています。

## GitHub Pages

- 本体アプリ（常に最新）: https://show928.github.io/TextVideoEditerV3/
- 受け入れテスト案内: https://show928.github.io/TextVideoEditerV3/acceptance-tests.html
- V3.0.090 復元受け入れテスト: https://show928.github.io/TextVideoEditerV3/TextVideoEditer_RecoveryAcceptanceTest_V3.0.090.html

`main` へ直接コミットする運用です。作業用ブランチ・PRは使いません。`TextVideoEditer_Ver.*.html` のうち最も新しいバージョンをGitHub Actionsが `index.html` に同期してから公開します。`index.html` だけの同期コミットは再実行ループを避けるためデプロイ対象から除外します。

## アプリ本体

- [開発状況整理（V3.0.094）](./docs/TextVideoEditer_開発状況整理_V3.0.094.md)
- [最新のTextVideoEditer（index.html）](./)
- [バージョン別HTML V3.0.094](./TextVideoEditer_Ver.3.0.094_EditorRepositoryLinks.html)
- [V3.0.094 静的検証記録](./reports/V3.0.094_static_validation_2026-12-08.md)
- [タイトル・プロジェクト・素材管理の継続計画](./docs/TextVideoEditer_タイトル・プロジェクト・素材管理_V3.0.094.md)
- [V3.0.094 実装計画](./docs/TextVideoEditer_V3.0.094_Implementation_Plan.md)
- 編集画面から共通リポジトリのプロジェクト素材リンクを同期し、使用先レポートも共通リンクから参照します。素材Blobやプロジェクト本文は従来DBに残します。

## 更新履歴

[CHANGELOG.md](./CHANGELOG.md) にバージョンごとの変更内容を記録します。更新時はチャットでも、バージョン・変更点・検証状況をお知らせします。

## 最新の試験結果

**V3.0.094 静的検査成功。隔離Chromium受け入れ試験も18 / 18成功（2026-12-08）。実ユーザーデータの移行は未実施です。**

[静的検証・ブラウザー試験記録](./reports/V3.0.094_static_validation_2026-12-08.md)

[実ブラウザー受け入れ試験実行ログ・Artifact](https://github.com/Show928/TextVideoEditerV3/actions/runs/47994844038)

**V3.0.090 ブラウザー受け入れ試験：7 / 7 成功、失敗0件（2026-12-08）。テスト用DBの後片付けも完了。**

[試験結果の詳細](./reports/V3.0.090_acceptance_2026-12-08.md)

## テストDBの安全範囲

テストページが作成・変更・削除する IndexedDB は `TextVideoEditerAcceptanceTest_` で始まるものに限定しています。復元関数の呼び出し前にもプレフィックスを検査します。

## 注意

受け入れテストはV3.0.089から抽出した復元関数を専用DBで動かす隔離試験です。実際のユーザーデータや本番アプリのDBを復元するものではありません。OS強制終了・電源断試験や全ブラウザー互換性の保証も含みません。詳細は [TESTING.md](./TESTING.md) を参照してください。
