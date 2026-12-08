# TextVideoEditer V3.0.094 編集画面・共通リポジトリリンク同期 実装計画

## 基準
- 直接の基準アプリ：V3.0.093 AssetRepositoryBridge
- 新バージョン：V3.0.094 EditorRepositoryLinks
- 対象：編集画面のプロジェクトと共通素材リポジトリ items / links の関係同期。

## 実装内容
1. 編集画面の中央保存関数 persist() から、プロジェクトID・名前・キャンバス情報・要素数・素材ID一覧の小さなスナップショットを共通リンク同期へ渡す。
2. 初回移行完了記録 migrationRuns の phase2 / completed が存在する場合だけ同期する。未移行プロファイルでは共通DBを書き換えない。
3. 共通 items の既存プロジェクト行を更新し、表示名・キャンバス情報・素材数・要素数を反映する。既存の labelIds、folderId、isFavorite、createdAt 等の管理属性は維持する。
4. プロジェクトに含まれる素材IDのうち、共通 items に登録済みであることを確認できたものだけを共通 links に追加・更新する。
5. 同一プロジェクトの relation='uses' リンクだけを対象に差分更新し、プロジェクト文書から外れた素材のリンクを整理する。他のrelationは削除しない。
6. 共通 items と links を同一の共通DB readwriteトランザクションで更新する。
7. デバウンス・署名キャッシュ・明示flushを設け、編集保存・画面遷移・閉じる前の同期を補助する。同期失敗は診断ログに記録し、従来のプロジェクト保存を妨げない。
8. 素材使用先レポートは、共通管理が有効な場合に共通 links を読み、使用先プロジェクト名を表示する。未移行時は従来の projectAssetLinks を表示する。

## データ保護
- TextVideoEditerAssets のDB_VERSION、Object Store、キーは変更しない。
- プロジェクト本文、素材Blob、サムネイル、autosave、recovery、編集履歴の保存形式や保存先は変更しない。
- 共通管理に存在しない素材IDからghost linkを生成しない。
- 旧 projectAssetLinks は既存保存処理が引き続き更新する互換索引として維持する。
- 共通DBの items / links 以外のStoreを変更しない。DB_VERSIONも変更しない。
- 初回メタデータ移行・バックアップゲートの動作は変更しない。

## 静的検証
- GitHub Actions の validate_site.py でHTML内の静的ID重複とインラインJavaScript構文を検査する。
- V3.0.094に必要な同期関数と persist() フックの存在を追加検証する。
- index.html と最新バージョン別HTMLの完全一致を検査する。

## 未検証
- 実ブラウザーでの移行済み／未移行プロファイルの切替。
- 実IndexedDBでのプロジェクト作成・編集・素材追加／削除・undo／redo時のlinks同期。
- 同期失敗・別タブ編集・同時更新・再試行の実動作。
- スマートフォンでの素材使用先レポート表示。
- 実ユーザーデータを使った試験。初回移行や本番データの変更試験は実施していない。
