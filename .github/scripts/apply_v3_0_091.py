from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
MARKER = ROOT / ".github/patches/v3.0.091.ready"
NEXT_MARKER_094 = ROOT / ".github/patches/v3.0.094.ready"
if NEXT_MARKER_094.exists():
    subprocess.run([sys.executable, ".github/scripts/apply_v3_0_094.py"], cwd=ROOT, check=True)
    raise SystemExit(0)

NEXT_MARKER_093 = ROOT / ".github/patches/v3.0.093.ready"
if NEXT_MARKER_093.exists():
    subprocess.run([sys.executable, ".github/scripts/apply_v3_0_093.py"], cwd=ROOT, check=True)
    raise SystemExit(0)

NEXT_MARKER = ROOT / ".github/patches/v3.0.092.ready"
if NEXT_MARKER.exists():
    subprocess.run([sys.executable, ".github/scripts/apply_v3_0_092.py"], cwd=ROOT, check=True)
    raise SystemExit(0)

if not MARKER.exists():
    print("No pending V3.0.091 release patch.")
    raise SystemExit(0)

BASE = ROOT / "TextVideoEditer_Ver.3.0.089_CrossTabRestoreLock.html"
OUTPUT = ROOT / "TextVideoEditer_Ver.3.0.091_PreMigrationBackupGuard.html"
if OUTPUT.exists():
    raise SystemExit("V3.0.091 output already exists; refusing to overwrite it.")
source = BASE.read_text(encoding="utf-8")

def replace_once(value, old, new, label):
    count = value.count(old)
    if count != 1:
        raise RuntimeError(label + ": expected one match, got " + str(count))
    return value.replace(old, new, 1)

source = replace_once(source,
    '<meta name="application-name" content="TextVideoEditer Ver.3.0.089">',
    '<meta name="application-name" content="TextVideoEditer Ver.3.0.091">',
    "application-name version")
source = replace_once(source,
    '<title>TextVideoEditer Ver.3.0.089</title>',
    '<title>TextVideoEditer Ver.3.0.091</title>',
    "document title")
source = replace_once(source, "appVersion:'3.0.089'", "appVersion:'3.0.091'", "backup manifest version")
source = replace_once(source,
    "fullBackupCompareVersions(manifest.appVersion,'3.0.089')",
    "fullBackupCompareVersions(manifest.appVersion,'3.0.091')",
    "backup validator version")

css_old = """@media(max-width:700px){#tveRepositoryManagementSettings .tve-repo-migration-head{align-items:flex-start;flex-direction:column}#tveRepositoryManagementSettings .tve-repo-migration-ack{font-size:11px}}
</style>"""
css_new = """@media(max-width:700px){#tveRepositoryManagementSettings .tve-repo-migration-head{align-items:flex-start;flex-direction:column}#tveRepositoryManagementSettings .tve-repo-migration-ack{font-size:11px}}
#tveRepositoryManagementSettings .tve-repo-backup-gate{display:grid;gap:8px;padding:10px;border:1px solid var(--border);border-radius:8px;background:var(--stage)}
#tveRepositoryManagementSettings .tve-repo-backup-gate[hidden]{display:none!important}
#tveRepositoryManagementSettings .tve-repo-backup-title{font-size:12px;font-weight:700}
#tveRepositoryManagementSettings .tve-repo-backup-help{font-size:10px;line-height:1.65;color:var(--muted)}
#tveRepositoryManagementSettings .tve-repo-backup-ack{display:flex;align-items:flex-start;gap:8px;padding:9px;border:1px solid var(--border);border-radius:8px;background:var(--panel);font-size:10px;line-height:1.65}
#tveRepositoryManagementSettings .tve-repo-backup-ack input{flex:0 0 auto;margin:2px 0 0;accent-color:var(--accent)}
#tveRepositoryManagementSettings .tve-repo-backup-ack[hidden]{display:none!important}
</style>"""
source = replace_once(source, css_old, css_new, "migration backup gate CSS")

html_old = """    <div><strong class="settings-section-title">移行時の注意事項</strong><ul class="tve-repo-issues" id="tveRepositoryMigrationIssues"></ul></div>
    <label class="tve-repo-migration-ack"><input type="checkbox" id="tveRepositoryMigrationAck"><span>既存のプロジェクト本文・素材Blob・自動保存・復旧データは変更せず、新しい共通管理DBにメタデータだけを追加することを確認しました。</span></label>"""
html_new = """    <div><strong class="settings-section-title">移行時の注意事項</strong><ul class="tve-repo-issues" id="tveRepositoryMigrationIssues"></ul></div>
    <div class="tve-repo-backup-gate" id="tveRepositoryBackupGate">
     <div class="tve-repo-backup-title">移行前の完全バックアップ</div>
     <div class="tve-repo-backup-help">プロジェクト本文・素材Blob・フォルダー・リンク・共通管理情報・編集履歴・自動保存・復旧データ・アプリ設定を含む .tvebackup を作成し、ZIP構造・CRC・レコード・バイナリ参照を検証してから端末へ保存します。検証または保存確認が完了するまで、共通管理への登録は実行できません。</div>
     <div class="tve-repo-actions"><button class="subtle-btn small" id="tveRepositoryBackupBtn" type="button" disabled>完全バックアップを作成・検証・保存</button><span class="tve-repo-status" id="tveRepositoryBackupStatus" role="status" aria-live="polite">先に移行対象を確認してください。</span></div>
     <label class="tve-repo-backup-ack" id="tveRepositoryBackupAckLabel" hidden><input type="checkbox" id="tveRepositoryBackupAck" disabled><span>検証済みの .tvebackup ファイルが端末に保存されたことを確認しました。</span></label>
    </div>
    <label class="tve-repo-migration-ack"><input type="checkbox" id="tveRepositoryMigrationAck" disabled><span>既存のプロジェクト本文・素材Blob・自動保存・復旧データは変更せず、新しい共通管理DBにメタデータだけを追加することを確認しました。</span></label>"""
source = replace_once(source, html_old, html_new, "migration backup gate HTML")

block_start = source.index("const tveRepoInspectBtn=")
block_end = source.index("\n</script>", block_start)
new_block = r"""const tveRepoInspectBtn=tveRepositoryQuery('#tveRepositoryInspectBtn'),tveRepoPreviewBtn=tveRepositoryQuery('#tveRepositoryMigrationPreviewBtn'),tveRepoMigrateBtn=tveRepositoryQuery('#tveRepositoryMigrateBtn');
const tveRepoBackupBtn=tveRepositoryQuery('#tveRepositoryBackupBtn'),tveRepoBackupStatus=tveRepositoryQuery('#tveRepositoryBackupStatus'),tveRepoBackupAck=tveRepositoryQuery('#tveRepositoryBackupAck'),tveRepoBackupAckLabel=tveRepositoryQuery('#tveRepositoryBackupAckLabel'),tveRepoMigrationAck=tveRepositoryQuery('#tveRepositoryMigrationAck');
let tveRepositoryPreparedMigration=null;
let tveRepositoryVerifiedBackup=null;
function syncTveRepositoryMigrationGate(){
 const previewReady=!!tveRepositoryPreparedMigration&&!tveRepositoryPreparedMigration.blocked;
 const backupReady=previewReady&&!!tveRepositoryVerifiedBackup&&tveRepositoryVerifiedBackup.sourceFingerprint===tveRepositoryPreparedMigration.sourceFingerprint&&!!tveRepoBackupAck?.checked;
 if(tveRepoBackupBtn)tveRepoBackupBtn.disabled=!previewReady||tveRepoBackupBtn.dataset.busy==='true';
 if(tveRepoMigrationAck)tveRepoMigrationAck.disabled=!backupReady;
 if(!backupReady&&tveRepoMigrationAck)tveRepoMigrationAck.checked=false;
 if(tveRepoMigrateBtn)tveRepoMigrateBtn.disabled=!backupReady||!tveRepoMigrationAck?.checked;
}
function resetTveRepositoryBackupGate(message){
 tveRepositoryVerifiedBackup=null;
 if(tveRepoBackupAck){tveRepoBackupAck.checked=false;tveRepoBackupAck.disabled=true}
 if(tveRepoBackupAckLabel)tveRepoBackupAckLabel.hidden=true;
 if(tveRepoMigrationAck){tveRepoMigrationAck.checked=false;tveRepoMigrationAck.disabled=true}
 if(tveRepoBackupStatus){tveRepoBackupStatus.dataset.state='';tveRepoBackupStatus.textContent=message||'完全バックアップを先に作成してください。'}
 syncTveRepositoryMigrationGate();
}
if(tveRepoInspectBtn&&tveRepoPreviewBtn&&tveRepoMigrateBtn&&tveRepoBackupBtn){
 tveRepoInspectBtn.addEventListener('click',()=>{
  tveRepoPreviewBtn.disabled=true;tveRepositoryQuery('#tveRepositoryMigration').hidden=true;tveRepositoryPreparedMigration=null;
  resetTveRepositoryBackupGate('棚卸し後に移行対象を確認してください。');
 });
 const originalInspectHandlerReady=()=>{
  tveRepoPreviewBtn.disabled=false;tveRepositoryQuery('#tveRepositoryMigration').hidden=false;
  tveRepositoryQuery('#tveRepositoryMigrationStatus').textContent='棚卸し済みです。移行対象を確認してください。';
 };
 const observer=new MutationObserver(()=>{
  const status=tveRepositoryQuery('#tveRepositoryInspectStatus');
  if(status?.textContent?.startsWith('検査完了：'))originalInspectHandlerReady();
 });
 observer.observe(tveRepositoryQuery('#tveRepositoryInspectStatus'),{attributes:true,attributeFilter:['data-state']});
 tveRepoPreviewBtn.addEventListener('click',async()=>{
  if(tveRepoPreviewBtn.disabled)return;
  tveRepoPreviewBtn.disabled=true;tveRepositoryPreparedMigration=null;
  resetTveRepositoryBackupGate('新しい移行対象を確認しています…');
  const status=tveRepositoryQuery('#tveRepositoryMigrationStatus');
  status.dataset.state='busy';status.textContent='移行対象とデータ指紋を確認しています…';
  try{
   tveRepositoryPreparedMigration=await TextVideoEditerRepositoryMigration.prepare();
   renderTextVideoRepositoryMigrationPreview(tveRepositoryPreparedMigration);
   status.dataset.state=tveRepositoryPreparedMigration.blocked?'error':'complete';
   status.textContent=tveRepositoryPreparedMigration.blocked?'IDの重複・欠損があるため移行できません。確認事項を解消してください。':'対象の確認が完了しました。完全バックアップを作成してください。';
  }catch(error){
   tveRepositoryPreparedMigration=null;resetTveRepositoryBackupGate('移行対象を確認できませんでした。');
   status.dataset.state='error';status.textContent='移行対象を確認できませんでした：'+String(error?.message||error);
  }finally{
   tveRepoPreviewBtn.disabled=false;syncTveRepositoryMigrationGate();
  }
 });
 if(tveRepoBackupAck)tveRepoBackupAck.addEventListener('change',syncTveRepositoryMigrationGate);
 if(tveRepoMigrationAck)tveRepoMigrationAck.addEventListener('change',syncTveRepositoryMigrationGate);
 tveRepoBackupBtn.addEventListener('click',async()=>{
  if(tveRepoBackupBtn.disabled||!tveRepositoryPreparedMigration||tveRepositoryPreparedMigration.blocked)return;
  const expectedFingerprint=tveRepositoryPreparedMigration.sourceFingerprint;
  tveRepoBackupBtn.dataset.busy='true';tveRepoBackupBtn.disabled=true;
  if(tveRepoBackupAck){tveRepoBackupAck.checked=false;tveRepoBackupAck.disabled=true}
  if(tveRepoBackupAckLabel)tveRepoBackupAckLabel.hidden=true;
  if(tveRepoMigrationAck){tveRepoMigrationAck.checked=false;tveRepoMigrationAck.disabled=true}
  tveRepositoryVerifiedBackup=null;syncTveRepositoryMigrationGate();
  if(tveRepoBackupStatus){tveRepoBackupStatus.dataset.state='busy';tveRepoBackupStatus.textContent='現在のデータを完全バックアップし、検証しています…'}
  try{
   const before=await TextVideoEditerRepositoryMigration.prepare();
   if(before.blocked||before.sourceFingerprint!==expectedFingerprint){
    if(!before.blocked){tveRepositoryPreparedMigration=before;renderTextVideoRepositoryMigrationPreview(before)}
    throw new Error('プレビュー後に移行対象が変化しています。最新の対象を確認してからバックアップを作成してください。');
   }
   const pkg=await exportFullApplicationBackup({returnPackage:true,quiet:true});
   if(!pkg?.archive||!(pkg.archive instanceof Blob))throw new Error('完全バックアップを作成できませんでした。プロジェクト保存状態と保存領域を確認してください。');
   const verified=await validateFullBackupPackage(pkg.archive);
   if(verified?.manifest?.appVersion!=='3.0.091')throw new Error('バックアップのアプリバージョンが一致しません。');
   if(!verified.manifest.databases.some(database=>database.name==='TextVideoEditerAssets'))throw new Error('メインデータベースを含まないバックアップは利用できません。');
   const after=await TextVideoEditerRepositoryMigration.prepare();
   if(after.blocked||after.sourceFingerprint!==before.sourceFingerprint){
    tveRepositoryPreparedMigration=after;renderTextVideoRepositoryMigrationPreview(after);
    throw new Error('バックアップ作成中に移行対象が変化しました。新しいプレビューでバックアップを作り直してください。');
   }
   downloadBlob(pkg.archive,pkg.filename);
   tveRepositoryVerifiedBackup={sourceFingerprint:after.sourceFingerprint,filename:pkg.filename,size:pkg.archive.size,exportedAt:verified.manifest.exportedAt,validatedAt:new Date().toISOString(),warningCount:verified.warnings.length};
   if(tveRepoBackupAckLabel)tveRepoBackupAckLabel.hidden=false;
   if(tveRepoBackupAck)tveRepoBackupAck.disabled=false;
   if(tveRepoBackupStatus){
    tveRepoBackupStatus.dataset.state='success';
    tveRepoBackupStatus.textContent='検証成功・ダウンロード開始：'+pkg.filename+'（'+(pkg.archive.size/1024/1024).toFixed(1)+' MB、警告 '+verified.warnings.length+'件）。端末への保存を確認してください。';
   }
  }catch(error){
   tveRepositoryVerifiedBackup=null;
   if(tveRepoBackupAckLabel)tveRepoBackupAckLabel.hidden=true;
   if(tveRepoBackupStatus){tveRepoBackupStatus.dataset.state='error';tveRepoBackupStatus.textContent='バックアップを使用できません：'+String(error?.message||error)}
  }finally{
   delete tveRepoBackupBtn.dataset.busy;syncTveRepositoryMigrationGate();
  }
 });
 tveRepoMigrateBtn.addEventListener('click',async()=>{
  if(tveRepoMigrateBtn.disabled||!tveRepoMigrationAck?.checked||!tveRepoBackupAck?.checked||!tveRepositoryVerifiedBackup||!tveRepositoryPreparedMigration)return;
  if(tveRepositoryVerifiedBackup.sourceFingerprint!==tveRepositoryPreparedMigration.sourceFingerprint){
   resetTveRepositoryBackupGate('移行対象が変わったためバックアップを作り直してください。');return;
  }
  tveRepoMigrateBtn.disabled=true;tveRepoPreviewBtn.disabled=true;
  const status=tveRepositoryQuery('#tveRepositoryMigrationStatus');status.dataset.state='busy';status.textContent='共通管理へメタデータを登録しています…';
  try{
   const result=await TextVideoEditerRepositoryMigration.commit(tveRepositoryPreparedMigration.sourceFingerprint);
   status.dataset.state='complete';
   status.textContent='登録完了：プロジェクト・素材 '+result.counts.items+'件、フォルダー '+result.counts.folders+'件、ラベル '+result.counts.labels+'件、関連 '+result.counts.links+'件を追加しました。既存データは変更していません。';
   tveRepositoryQuery('#tveRepositoryMigrationPreview').hidden=false;tveRepositoryPreparedMigration=null;
   resetTveRepositoryBackupGate('登録は完了しました。次回の移行には新しいプレビューとバックアップが必要です。');
  }catch(error){
   status.dataset.state='error';status.textContent='登録できませんでした：'+String(error?.message||error)+' 元データは変更していません。対象を再確認して再試行してください。';
   tveRepositoryPreparedMigration=null;tveRepositoryQuery('#tveRepositoryMigrationPreview').hidden=true;
   resetTveRepositoryBackupGate('移行に失敗しました。再検査・再プレビュー後にバックアップを作成してください。');
  }finally{
   tveRepoPreviewBtn.disabled=false;syncTveRepositoryMigrationGate();
  }
 });
 tveRepositoryQuery('#tveRepositoryMigrationCancelBtn').addEventListener('click',()=>{
  tveRepositoryQuery('#tveRepositoryMigrationPreview').hidden=true;
  tveRepositoryQuery('#tveRepositoryMigrationAck').checked=false;
  tveRepositoryPreparedMigration=null;
  resetTveRepositoryBackupGate('登録をキャンセルしました。');
  tveRepositoryQuery('#tveRepositoryMigrationStatus').textContent='登録をキャンセルしました。';
 });
 syncTveRepositoryMigrationGate();
}"""
source = source[:block_start] + new_block + source[block_end:]
source = replace_once(source,
    "<!-- V3.0.089: Hold a shared runtime lock in every active app tab; refuse restore unless an exclusive lock is immediately available. -->",
    "<!-- V3.0.089: Hold a shared runtime lock in every active app tab; refuse restore unless an exclusive lock is immediately available. -->\n<!-- V3.0.091: Require a verified full backup and explicit save acknowledgement before adding common repository metadata. -->",
    "V3.0.091 release note")

OUTPUT = ROOT / "TextVideoEditer_Ver.3.0.091_PreMigrationBackupGuard.html"
OUTPUT.write_text(source, encoding="utf-8")

def replace_file(path, old, new, label):
    value = path.read_text(encoding="utf-8")
    path.write_text(replace_once(value, old, new, label), encoding="utf-8")

replace_file(ROOT / "README.md", "## 最新の試験結果\n",
"""## アプリ本体

- [TextVideoEditer V3.0.091](./TextVideoEditer_Ver.3.0.091_PreMigrationBackupGuard.html)
- V3.0.089を基準に、共通管理への初回メタデータ登録前に完全バックアップを作成・検証し、端末保存の明示確認を必須化しました。

## 最新の試験結果
""", "README app link")

replace_file(ROOT / "TESTING.md", "## V3.0.090 完全試験\n",
"""## V3.0.091 アプリ本体の変更

- V3.0.089を直接の基準にしたアプリ本体です。V3.0.090は受け入れ試験専用で、本体コードの更新版ではありません。
- 共通管理DBへの初回メタデータ登録前に、.tvebackupを生成し、既存の専用検証器でCRC・manifest・全DB Store・レコード・Blob参照を検証します。
- バックアップ生成前後で移行元の指紋を再照合し、作成中に対象が変化した場合は登録を止めます。
- ダウンロード後に利用者が端末保存を確認し、さらにメタデータ登録内容を確認するまで登録ボタンは有効になりません。
- プロジェクト本文・素材Blob・自動保存・復旧データの移動・削除は行いません。共通DBへの追加は既存の単一readwriteトランザクションで行います。
- ブラウザー実操作での新しい移行フローの受け入れ試験は、まだ実施していません。

## V3.0.090 完全試験
""", "TESTING V3.0.091 notes")

replace_file(ROOT / "index.html",
"""<section>
<h2>完全受け入れテスト V3.0.090</h2>""",
"""<section>
<h2>TextVideoEditer V3.0.091 本体</h2>
<p>共通管理への登録前に完全バックアップの作成・検証・保存確認を必須にしたアプリ本体です。</p>
<p><a href="./TextVideoEditer_Ver.3.0.091_PreMigrationBackupGuard.html">TextVideoEditer V3.0.091 を開く</a></p>
</section>
<section>
<h2>完全受け入れテスト V3.0.090</h2>""", "homepage V3.0.091 link")

docs = ROOT / "docs"
docs.mkdir(exist_ok=True)
(docs / "TextVideoEditer_V3.0.091_Implementation_Plan.md").write_text("""# TextVideoEditer V3.0.091 実装計画・記録

## 基準
- 本体の基準ファイル：V3.0.089
- V3.0.090：復元関数の隔離受け入れ試験専用。アプリ本体の更新版ではない。
- 今回の対象：共通管理DBへの初回メタデータ登録前の完全バックアップゲート。

## 実装内容
1. タイトル画面のソフト設定にある「プロジェクト・素材の共通管理」の登録フローへ、完全バックアップ作成・検証・保存確認ステップを追加。
2. 既存の .tvebackup エクスポーターを returnPackage モードで呼び出し、既存の validateFullBackupPackage() によってZIP、CRC、manifest、DB／Store、レコード、バイナリ参照を検査。
3. バックアップ前に移行元の指紋がプレビューと一致することを確認。バックアップ後にも指紋を再照合し、作成中にデータが変化した場合は移行を停止。
4. バックアップファイルのダウンロード後、端末に保存したことを利用者が明示確認し、続いて従来のメタデータ追加確認を行うまで登録ボタンを無効にする。
5. 登録時も従来の commit() が指紋を再照合するため、バックアップ後の変更による古いプレビューの登録を拒否する。
6. .089 の本体ファイルは保持し、新しい .091 ファイルを別に作成。

## データ安全性
- 共通管理DBへの追加対象は従来どおり items、folders、labels、links、migrationRuns。
- 旧DBのプロジェクト本文、素材Blob、自動保存、復旧データを移動・削除しない。
- 登録は既存の単一IndexedDB readwriteトランザクションのまま維持。
- バックアップ作成時の保存キュー・編集履歴のflushは既存エクスポーターに委譲。
- ダウンロードの実際の保存完了はブラウザーから取得できないため、利用者の確認チェックを必要とする。ファイルの保存を自動断定しない。

## 検証状況
- HTML ID・JavaScript構文の静的検査：GitHub Actionsで実行。
- 実ブラウザーでの新しいバックアップゲートの一連操作：未実施。
- 実ユーザーデータに対する共通管理への移行：未実施。

## 次の作業
1. テスト用プロファイル・テストデータだけで、バックアップゲートの有効／無効とデータ変更時の停止を確認する。
2. .tvebackup のダウンロード後にファイルが保存されていることを確認してから、メタデータ登録の成功／トランザクション失敗を検証する。
3. 実データへの初回移行は、バックアップを確認し、利用者が別途明示した場合に限る。
""", encoding="utf-8")
(docs / "TextVideoEditer_開発継続ルール_V3.0.091.md").write_text("""# TextVideoEditer 開発継続ルール V3.0.091

## UI・モーション
- アニメーション制御はアプリ内ソフト設定を唯一の優先設定とする。
- OSの prefers-reduced-motion や matchMedia('(prefers-reduced-motion: reduce)') を動作制御に使用しない。
- 影・内側影・光彩・装飾的な半透明ぼかしを増やさない。境界線、面色、余白で領域を区切る。
- 既存ID、イベント委譲、キーボード操作、フォーカス復帰、PC／スマートフォンの操作経路を維持する。

## データ保護
- TextVideoEditerAssetsの既存Store・プロジェクト本文・素材Blob・自動保存・復旧データを共通管理DBへ移動・削除しない。
- TextVideoEditerRepositoryは管理用メタデータの索引であり、元データの保存先にしない。
- 初回メタデータ移行は利用者の明示操作のみで実行する。読み取り検査・プレビュー・指紋再照合を必須とする。
- 共通管理への登録前に.tvebackupを生成し、専用検証器で検証し、利用者が端末へ保存したことを確認する。
- バックアップ作成前・作成後・登録直前のソース指紋が一致しなければ停止し、再プレビュー／再バックアップを要求する。
- 共通DB登録は既存の1トランザクションで実行し、失敗時に部分登録を残さない。
- 削除・移動・一括操作を新設する場合は、元データ・使用関係・復旧経路を先に調査し、バックアップとロールバックの条件を定義する。

## バージョン運用
- 既存版を上書きせず、新しいバージョン名のHTMLを作成する。
- HTML本体、実装計画、開発継続ルール、検証記録を同じバージョンで更新する。
- 静的検査・模擬試験・実ブラウザー試験を区別し、未実施の項目を成功扱いにしない。
""", encoding="utf-8")

MARKER.unlink()
subprocess.run(["python3", ".github/scripts/validate_site.py"], check=True)
subprocess.run(["git", "add", "-A"], check=True)
subprocess.run(["git", "-c", "user.name=github-actions[bot]",
                "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                "commit", "-m", "Release TextVideoEditer V3.0.091 with migration backup gate"], check=True)
subprocess.run(["git", "push", "origin", "HEAD:main"], check=True)
print("V3.0.091 created, validated and pushed.")
