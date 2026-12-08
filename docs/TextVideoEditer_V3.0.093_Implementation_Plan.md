# TextVideoEditer V3.0.093 素材管理メタデータ共通化 実装計画・記録

## 基準
- 直接の基準アプリ：V3.0.092_UnifiedManagementUI
- 新バージョン：V3.0.093_AssetRepositoryBridge
- 目的：素材ライブラリの管理メタデータを、明示的な初回移行済みプロファイルに限ってTextVideoEditerRepositoryへ接続する。

## 実装内容
1. migrationRunsにphase2 / completedがある場合だけ共通ブリッジを有効化。未移行プロファイルは従来DBのまま。
2. 素材itemsをasset:<legacyId>、素材foldersをfolder:assetFolder:<legacyId>で管理。projectフォルダーとはfolderKindで分離。
3. 素材一覧読み込み時、共通メタデータと旧assetLibraryレコードを更新日時で照合し、表示データを統合。
4. 素材フォルダー一覧読み込み時、共通foldersと旧assetFoldersを統合し、削除記録（tombstone）を反映。
5. 素材メタデータ登録・一括更新・お気に入り・タグ・名前変更・フォルダー移動を共通itemsへ同期。
6. フォルダー作成・編集・親移動を共通foldersへ同期。削除時は素材・子フォルダーの移動と削除記録を共通DBの単一トランザクションで更新。
7. 既存の素材使用先チェックを維持し、素材本体の削除成功後に共通itemsと関連linksを整理。
8. 移行成功後に初期化フラグを設定。素材ライブラリに共通管理が有効／未移行の状態表示を追加。

## データ保護
- 初回移行はV3.0.091からの完全バックアップ生成・検証・端末保存確認ゲートが完了したときだけ有効。
- 未移行ユーザーの元データを自動登録しない。
- TextVideoEditerAssetsのDB_VERSION・Object Store・キーを変更しない。
- 実Blob・サムネイル・プロジェクト本文・自動保存・復旧データは従来DBに残す。
- 旧assetLibrary / assetFoldersは旧版互換用ミラーとして維持。
- 共通DBと旧DBは別トランザクションのため、横断した原子性はない。更新日時比較と診断記録を追加し、実ブラウザーでの失敗・再試行試験を残課題とする。

## 静的検証結果
- GitHub Actions workflow run 47971582276：成功。
- HTML 7件、静的ID 3,773件、重複ID 0件。
- インラインJavaScript 52ブロック、Node.js構文検査成功。
- index.htmlとバージョン別V3.0.093本体の内容一致。
- GitHub Pages build／deploy成功。

## 未完了
1. 移行未実施／移行済みの専用テストプロファイルで実DB CRUDを確認。
2. 素材フォルダーの親子操作・削除記録と旧DBミラーの整合を確認。
3. 別タブ、旧版タブ、DBブロック、書込失敗、再読み込み時の再試行を検証。
4. スマートフォンのファイル操作・複数選択・階層ナビゲーションを検証。
5. 編集画面の素材選択と共通itemId / linksの双方向連携（Phase 6）。
6. 実ユーザーデータの移行は未実施。受け入れ試験完了後に別途判断する。
