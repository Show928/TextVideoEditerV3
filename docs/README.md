# 開発ドキュメント一覧

このフォルダーの文書は、**現行の正本**、**バージョン別のリリース記録**、**過去時点のスナップショット**に分けて管理します。

## 1. 現行の正本（更新する文書）

今後の開発で参照・更新する文書です。新しいバージョンを作るときは、原則としてこの3文書を継続更新します。

| 文書 | 内容 |
|---|---|
| [開発状況](./current/status.md) | 現在のバージョン、実装・検証状況、未完了事項、次の作業 |
| [継続実装計画（Living Plan）](./current/living-plan.md) | UI、データ構造、移行、各Phaseの詳細な設計・変更履歴 |
| [開発継続ルール](./current/development-rules.md) | データ保護、UI、バージョン、Git運用の固定ルール |

## 2. リリース別の設計記録（原則変更しない）

各バージョンの実装範囲・検証条件・未完了事項を、そのリリース時点の記録として保存します。

| バージョン | 実装計画 | 開発ルールのスナップショット |
|---|---|---|
| V3.0.091 | [implementation-plan.md](./releases/V3.0.091/implementation-plan.md) | [development-rules.md](./releases/V3.0.091/development-rules.md) |
| V3.0.092 | [implementation-plan.md](./releases/V3.0.092/implementation-plan.md) | [development-rules.md](./releases/V3.0.092/development-rules.md) |
| V3.0.093 | [implementation-plan.md](./releases/V3.0.093/implementation-plan.md) | [development-rules.md](./releases/V3.0.093/development-rules.md) |
| V3.0.095 | [implementation-plan.md](./releases/V3.0.095/implementation-plan.md) | [development-rules.md](./releases/V3.0.095/development-rules.md) |
| V3.0.094 | [implementation-plan.md](./releases/V3.0.094/implementation-plan.md) | [development-rules.md](./releases/V3.0.094/development-rules.md) |

## 3. 過去のLiving Planスナップショット

- [V3.0.092時点](./archive/living-plan-snapshots/V3.0.092.md)
- [V3.0.093時点](./archive/living-plan-snapshots/V3.0.093.md)

これらは当時の内容を保存するためのアーカイブです。継続更新は行わず、現行の [Living Plan](./current/living-plan.md) を更新します。

## 4. リポジトリ直下の運用文書

- [README.md](../README.md)：リポジトリの入口・公開先。
- [TESTING.md](../TESTING.md)：現在の試験方法、受け入れ状況、安全範囲。
- [CHANGELOG.md](../CHANGELOG.md)：バージョンごとの変更履歴。
- [検証レポート一覧](../reports/README.md)：静的検証・受け入れ試験の結果。

## 5. 更新ルール

1. 現況・継続計画・継続ルールは docs/current/ の正本を更新する。
2. バージョンごとの実装計画と、その時点の継続ルールは docs/releases/Vx.y.zz/ に保存する。
3. 過去のLiving Planは削除・上書きせず、スナップショットとして残す。
4. 試験結果は reports/ に置き、実施していない試験を成功として記載しない。
5. 新しいMDを追加したら、この一覧とルートREADMEの導線を更新する。
