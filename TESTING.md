# HTTPS受け入れテスト

## 公開ページ

- 本体アプリ: https://show928.github.io/TextVideoEditerV3/
- 受け入れテスト案内: https://show928.github.io/TextVideoEditerV3/acceptance-tests.html
- 完全試験: https://show928.github.io/TextVideoEditerV3/TextVideoEditer_RecoveryAcceptanceTest_V3.0.090.html
- 最新の受け入れ結果: [V3.0.090 ブラウザー受け入れ試験結果](./reports/V3.0.090_acceptance_2026-12-08.md)

`main` への直接コミットのみで更新します。ブランチやPRは使いません。GitHub Actionsが最新のバージョン別HTMLを `index.html` に同期してから公開します。`index.html` の同期だけのコミットはループ防止のためworkflowのpush対象外です。GitHub Actionsの **Deploy browser acceptance test to GitHub Pages** で実行結果を確認できます。

## V3.0.091 静的検証記録

[静的検証・公開記録](./reports/V3.0.091_static_validation_2026-12-08.md)：HTML 4件、静的ID 1,510件、重複0件、JavaScript 22ブロック構文エラー0件。GitHub Pages公開ワークフローも成功。新しいバックアップゲートの実ブラウザー操作は未実施。

## V3.0.091 アプリ本体の変更

- V3.0.089を直接の基準にしたアプリ本体です。V3.0.090は受け入れ試験専用で、本体コードの更新版ではありません。
- 共通管理DBへの初回メタデータ登録前に、.tvebackupを生成し、既存の専用検証器でCRC・manifest・全DB Store・レコード・Blob参照を検証します。
- バックアップ生成前後で移行元の指紋を再照合し、作成中に対象が変化した場合は登録を止めます。
- ダウンロード後に利用者が端末保存を確認し、さらにメタデータ登録内容を確認するまで登録ボタンは有効になりません。
- プロジェクト本文・素材Blob・自動保存・復旧データの移動・削除は行いません。共通DBへの追加は既存の単一readwriteトランザクションで行います。
- ブラウザー実操作での新しい移行フローの受け入れ試験は、まだ実施していません。

## V3.0.090 完全試験

1. 完全試験ページをHTTPSで開く。
2. 実行環境欄で安全なコンテキスト、IndexedDB、Web Locks、Dedicated Workerが利用可能か確認する。
3. 「実IndexedDB・Web Locks試験を実行」を押す。
4. 各試験の合否を確認し、JSONレポートを保存する。
5. 「ページ再読み込み復旧試験」を実行し、再読み込み後の結果を確認する。
6. 「このテストの一時DBを削除」でテストDBを削除する。

## 2026-12-08 実行結果

ユーザーから提供されたGitHub Pages上のブラウザー実行レポート2件で、いずれも **7項目成功 / 7項目、失敗0件** を確認しました。2回目のレポートでは `dbNames: []` となっており、ページ側の削除処理の仕様と照合してテスト用DBの後片付け完了と判断しました。

| 検証項目 | 結果 |
|---|---|
| 実IndexedDB置換とDate・Set・Map・TypedArray・Blob復元 | 成功 |
| keyPath不一致時の書込み前拒否 | 成功 |
| 同一DBの複数Store置換の原子性 | 成功 |
| 2つ目のDB復元失敗後の複数DBロールバック | 成功 |
| Web Locks shared / exclusive競合 | 成功 |
| テストDB以外の隔離 | 成功 |
| ページ再読み込み後の退避データ復元 | 成功 |

## 安全性と制限

- 操作対象のDB名は `TextVideoEditerAcceptanceTest_` で始まる名前に限定。関数呼び出し直前にも検査します。
- テストページのスクリプトはIIFE内に隔離し、復元関数をグローバル公開しません。
- アプリ本番DB（`TextVideoEditerAssets`、`TextVideoEditerRepository`、`TextVideoEditerRestoreJournal`）は開きません。
- 複数DBロールバックはV3.0.089の単一DB復元関数と退避スナップショットを使った受け入れテスト用手順です。アプリ全体の起動復旧コーディネーターや実ユーザーデータの復元を保証しません。
- Web Locks試験はWorkerによる別実行コンテキスト競合です。実際の2ブラウザータブを使った検証とは異なります。
- 再読み込み試験はページ再読み込みのシミュレーションです。OSの強制終了・電源断を再現しません。
- 今回の成功はテスト専用DBでのブラウザー受け入れ結果です。本番アプリDBと実ユーザーデータの復元は対象外です。

## 基礎スモークテスト

トップページではHTTPS、IndexedDB、Blob、Web Locks等の基本API確認も行えます。
