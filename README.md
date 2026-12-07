# TextVideoEditerV3

TextVideoEditer のブラウザー受け入れテストサイトです。

## GitHub Pages

- サイト: https://show928.github.io/TextVideoEditerV3/
- 基礎スモークテスト: トップページ
- V3.0.090 復元受け入れテスト: https://show928.github.io/TextVideoEditerV3/TextVideoEditer_RecoveryAcceptanceTest_V3.0.090.html

Pages は `main` ブランチのルートから公開します。変更はGitHub Pagesのブランチ公開処理によって自動反映されます。

## テストDBの安全範囲

テストページが作成・変更・削除する IndexedDB は `TextVideoEditerAcceptanceTest_` で始まるものに限定しています。TextVideoEditer本番DB名は使用しません。復元関数呼び出し前にもプレフィックスを検査します。

## 注意

受け入れテストはV3.0.089から抽出した復元関数を専用DBで動かす隔離試験です。実際のユーザーデータや本番アプリのDBを復元するものではありません。OS強制終了・電源断試験や全ブラウザー互換性の保証も含みません。詳細は [TESTING.md](./TESTING.md) を参照してください。
