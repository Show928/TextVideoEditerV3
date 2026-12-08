# TextVideoEditerV3

TextVideoEditer の本体アプリとブラウザー受け入れテストを公開しています。

## GitHub Pages

- 本体アプリ（常に最新）: https://show928.github.io/TextVideoEditerV3/
- 受け入れテスト案内: https://show928.github.io/TextVideoEditerV3/acceptance-tests.html
- V3.0.090 復元受け入れテスト: https://show928.github.io/TextVideoEditerV3/TextVideoEditer_RecoveryAcceptanceTest_V3.0.090.html

`main` へ直接コミットする運用です。作業用ブランチ・PRは使いません。`TextVideoEditer_Ver.*.html` のうち最も新しいバージョンをGitHub Actionsが `index.html` に同期してから公開します。`index.html` だけの同期コミットは再実行ループを避けるためデプロイ対象から除外します。

## アプリ本体

- [最新のTextVideoEditer（index.html）](./)
- [バージョン別HTML V3.0.093](./TextVideoEditer_Ver.3.0.093_AssetRepositoryBridge.html)
- [V3.0.093 静的検証・公開記録](./reports/V3.0.093_static_validation_2026-12-08.md)
- [タイトル・プロジェクト・素材管理の継続計画](./docs/TextVideoEditer_タイトル・プロジェクト・素材管理_V3.0.093.md)
- [V3.0.093 実装計画](./docs/TextVideoEditer_V3.0.093_Implementation_Plan.md)
- バックアップ確認付きメタデータ移行後、素材の管理情報を共通リポジトリへ同期するブリッジを追加しました。素材Blobやプロジェクト本文は従来DBに残します。

## 更新履歴

[CHANGELOG.md](./CHANGELOG.md) にバージョンごとの変更内容を記録します。更新時はチャットでも、バージョン・変更点・検証状況をお知らせします。

## 最新の試験結果

**V3.0.093 静的検査・Pagesデプロイ：成功（2026-12-08）。実ブラウザー受け入れ試験・既存データ移行試験は未実施です。**

[静的検証記録](./reports/V3.0.093_static_validation_2026-12-08.md)

**V3.0.090 ブラウザー受け入れ試験：7 / 7 成功、失敗0件（2026-12-08）。テスト用DBの後片付けも完了。**

[試験結果の詳細](./reports/V3.0.090_acceptance_2026-12-08.md)

## テストDBの安全範囲

テストページが作成・変更・削除する IndexedDB は `TextVideoEditerAcceptanceTest_` で始まるものに限定しています。復元関数の呼び出し前にもプレフィックスを検査します。

## 注意

受け入れテストはV3.0.089から抽出した復元関数を専用DBで動かす隔離試験です。実際のユーザーデータや本番アプリのDBを復元するものではありません。OS強制終了・電源断試験や全ブラウザー互換性の保証も含みません。詳細は [TESTING.md](./TESTING.md) を参照してください。
