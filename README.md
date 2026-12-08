# TextVideoEditerV3

TextVideoEditer のブラウザー受け入れテストサイトです。

## GitHub Pages

- サイト: https://show928.github.io/TextVideoEditerV3/
- 基礎スモークテスト: トップページ
- V3.0.090 復元受け入れテスト: https://show928.github.io/TextVideoEditerV3/TextVideoEditer_RecoveryAcceptanceTest_V3.0.090.html

`main` ブランチへの push と workflow_dispatch で GitHub Actions がサイト全体をデプロイします。

## アプリ本体

- [TextVideoEditer V3.0.091](./TextVideoEditer_Ver.3.0.091_PreMigrationBackupGuard.html)
- [V3.0.091 静的検証・公開記録](./reports/V3.0.091_static_validation_2026-12-08.md)
- V3.0.089を基準に、共通管理への初回メタデータ登録前に完全バックアップを作成・検証し、端末保存の明示確認を必須化しました。

## 最新の試験結果

**V3.0.090 ブラウザー受け入れ試験：7 / 7 成功、失敗0件（2026-12-08）。テスト用DBの後片付けも完了。**

[試験結果の詳細](./reports/V3.0.090_acceptance_2026-12-08.md)

## テストDBの安全範囲

テストページが作成・変更・削除する IndexedDB は `TextVideoEditerAcceptanceTest_` で始まるものに限定しています。復元関数の呼び出し前にもプレフィックスを検査します。

## 注意

受け入れテストはV3.0.089から抽出した復元関数を専用DBで動かす隔離試験です。実際のユーザーデータや本番アプリのDBを復元するものではありません。OS強制終了・電源断試験や全ブラウザー互換性の保証も含みません。詳細は [TESTING.md](./TESTING.md) を参照してください。
