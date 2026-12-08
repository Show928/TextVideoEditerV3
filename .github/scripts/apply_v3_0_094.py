from pathlib import Path
import re
import subprocess
import sys

ROOT = Path.cwd()
MARKER = ROOT / ".github/patches/v3.0.094.ready"
BASE = ROOT / "TextVideoEditer_Ver.3.0.093_AssetRepositoryBridge.html"
OUTPUT = ROOT / "TextVideoEditer_Ver.3.0.094_EditorRepositoryLinks.html"

if not MARKER.exists():
    print("No pending V3.0.094 release.")
    raise SystemExit(0)
if not BASE.exists() or OUTPUT.exists():
    raise SystemExit("V3.0.093 source is missing or V3.0.094 output already exists.")

source = BASE.read_text(encoding="utf-8")
if source.count("3.0.093") < 6:
    raise SystemExit("Unexpected V3.0.093 version-reference count; refusing to patch.")
source = source.replace("3.0.093", "3.0.094")

def replace_once(value, old, new, label):
    count = value.count(old)
    if count != 1:
        raise RuntimeError(label + ": expected exactly one match, got " + str(count))
    return value.replace(old, new, 1)

bridge_extension = r'''
/* V3.0.094 — editor project-to-asset relationships in the common repository.
 * Only completed phase-2 migrations are eligible. Legacy project documents,
 * asset records, Blob data, autosaves and recovery records remain untouched.
 */
const projectItemKey = id => 'project:' + encodeURIComponent(String(id == null ? '' : id));
const projectAssetLinkKey = (projectId, assetId) =>
 'link:' + encodeURIComponent(String(projectId)) + ':' + encodeURIComponent(String(assetId));
const projectLinkSyncTimers = new Map();
const projectLinkSyncPending = new Map();
const projectLinkSyncRunning = new Map();
const projectLinkSyncSignatures = new Map();

function projectLinkSyncSnapshot(project) {
 const projectId = String(project && project.id != null ? project.id : '');
 if (!projectId) return null;
 const assetIds = [...new Set((Array.isArray(project.assets) ? project.assets : [])
  .map(asset => String(asset && typeof asset === 'object' ? asset.id == null ? '' : asset.id : asset == null ? '' : asset))
  .filter(Boolean))].sort();
 const settings = project.projectSettings && typeof project.projectSettings === 'object' ? project.projectSettings : {};
 const elementCount = Array.isArray(project.elements) ? project.elements.length : Number(project.elementCount) || 0;
 const snapshot = {
  id: projectId,
  name: String(project.name || '名称未設定プロジェクト'),
  createdAt: project.createdAt || '',
  projectSettings: {
   width: Number(settings.width) || 1920,
   height: Number(settings.height) || 1080,
   fps: Number(settings.fps) || 30
  },
  elementCount,
  assets: assetIds.map(id => ({id}))
 };
 const signature = JSON.stringify({
  id: snapshot.id, name: snapshot.name, createdAt: snapshot.createdAt,
  settings: snapshot.projectSettings, elementCount, assetIds
 });
 return {snapshot, signature};
}

function buildLiveProjectItem(project, previous, assetCount) {
 const id = String(project.id), stamp = now();
 const settings = project.projectSettings || {};
 const oldMetadata = previous && previous.metadata && typeof previous.metadata === 'object' ? previous.metadata : {};
 return {
  ...(previous || {}),
  itemId: projectItemKey(id),
  legacyId: id,
  itemType: 'project',
  displayName: String(project.name || '名称未設定プロジェクト'),
  folderId: previous && previous.folderId != null ? previous.folderId : null,
  labelIds: previous && Array.isArray(previous.labelIds) ? previous.labelIds.slice() : [],
  isFavorite: previous ? !!previous.isFavorite : !!(project.favorite ?? project.isFavorite),
  createdAt: project.createdAt || previous && previous.createdAt || stamp,
  updatedAt: stamp,
  lastOpenedAt: previous && previous.lastOpenedAt || null,
  sizeBytes: previous && previous.sizeBytes != null ? previous.sizeBytes : null,
  availability: previous && previous.availability || 'unverified',
  storageRef: previous && previous.storageRef || {
   adapter: 'projectDocuments',
   key: id,
   fallbackKey: 'textvideoediter.projectDoc.' + id
  },
  metadata: {
   ...oldMetadata,
   width: Number(settings.width) || 1920,
   height: Number(settings.height) || 1080,
   fps: Number(settings.fps) || 30,
   assetCount: Number(assetCount) || 0,
   elementCount: Number(project.elementCount) || 0,
   sourceStore: 'projects'
  },
  importedAt: previous && previous.importedAt || stamp,
  sourceFingerprint: previous && previous.sourceFingerprint || 'project-editor-live-links',
  metadataVersion: 1
 };
}

async function syncProjectLinks(project) {
 const prepared = projectLinkSyncSnapshot(project);
 if (!prepared) return {ok:false,active:false,reason:'missing-project-id'};
 const state = await loadState();
 if (!state.active) return {ok:true,active:false,skipped:true};
 if (!state.db) return {ok:false,active:true,reason:'repository-unavailable'};
 const projectId = prepared.snapshot.id;
 const projectKey = projectItemKey(projectId);
 const assetIds = prepared.snapshot.assets.map(asset => String(asset.id));
 const availableIds = assetIds.filter(id => state.items.has(id));
 const availableSet = new Set(availableIds);
 if (!state.db.objectStoreNames.contains('links') || !state.db.objectStoreNames.contains('items')) {
  return {ok:false,active:true,reason:'repository-store-missing'};
 }
 const result = await new Promise(resolve => {
  let settled = false, tx;
  const finish = value => { if (settled) return; settled = true; resolve(value); };
  try {
   tx = state.db.transaction(['items','links'], 'readwrite');
   const itemStore = tx.objectStore('items');
   const linkStore = tx.objectStore('links');
   if (!linkStore.indexNames.contains('byProject')) {
    try { tx.abort(); } catch {}
    finish({ok:false,reason:'project-link-index-missing'});
    return;
   }
   const projectRequest = itemStore.get(projectKey);
   projectRequest.onsuccess = () => {
    const previous = projectRequest.result || null;
    itemStore.put(buildLiveProjectItem(prepared.snapshot, previous, assetIds.length));
   };
   projectRequest.onerror = () => { try { tx.abort(); } catch {} };
   const linksRequest = linkStore.index('byProject').getAll(projectKey);
   linksRequest.onsuccess = () => {
    const existing = Array.isArray(linksRequest.result) ? linksRequest.result : [];
    const previousById = new Map(existing.filter(row => row && row.id != null).map(row => [String(row.id),row]));
    const wanted = new Set();
    const stamp = now();
    for (const assetId of availableIds) {
     const id = projectAssetLinkKey(projectId, assetId);
     const previous = previousById.get(id) || {};
     const sourceValues = Array.isArray(previous.source) ? previous.source :
      previous.source ? [String(previous.source)] : [];
     const legacyIds = Array.isArray(previous.legacyLinkIds) ? previous.legacyLinkIds.map(String) : [];
     const legacyLinkId = projectId + '::' + assetId;
     if (!legacyIds.includes(legacyLinkId)) legacyIds.push(legacyLinkId);
     linkStore.put({
      ...previous,
      id,
      projectItemId: projectKey,
      assetItemId: 'asset:' + encodeURIComponent(assetId),
      projectLegacyId: projectId,
      assetLegacyId: assetId,
      relation: 'uses',
      validationStatus: 'confirmed',
      source: [...new Set([...sourceValues, 'editor-project.assets'])],
      legacyLinkIds: legacyIds,
      createdAt: previous.createdAt || stamp,
      updatedAt: stamp,
      metadataVersion: 1
     });
     wanted.add(id);
    }
    const referencedIds = new Set(assetIds);
    for (const row of existing) {
     if (!row || row.id == null || row.relation !== 'uses') continue;
     const id = String(row.id);
     const legacyAssetId = row.assetLegacyId == null ? '' : String(row.assetLegacyId);
     if (!wanted.has(id) && !referencedIds.has(legacyAssetId)) linkStore.delete(row.id);
    }
   };
   linksRequest.onerror = () => { try { tx.abort(); } catch {} };
   tx.oncomplete = () => finish({ok:true,active:true,linked:availableIds.length,missing:assetIds.length-availableIds.length});
   tx.onerror = () => finish({ok:false,reason:'transaction-error'});
   tx.onabort = () => finish({ok:false,reason:'transaction-aborted'});
  } catch (error) {
   finish({ok:false,reason:'transaction-start-failed',error:String(error && error.message || error)});
  }
 });
 return {...result,active:true,missingAssetIds:assetIds.filter(id => !availableSet.has(id))};
}

function scheduleProjectLinkSync(project) {
 const prepared = projectLinkSyncSnapshot(project);
 if (!prepared) return false;
 const id = prepared.snapshot.id;
 if (projectLinkSyncSignatures.get(id) === prepared.signature && !projectLinkSyncPending.has(id)) return false;
 projectLinkSyncPending.set(id, prepared);
 if (projectLinkSyncTimers.has(id)) clearTimeout(projectLinkSyncTimers.get(id));
 if (projectLinkSyncRunning.has(id)) return true;
 const timer = setTimeout(() => {
  projectLinkSyncTimers.delete(id);
  void flushProjectLinkSync(id);
 }, 1200);
 projectLinkSyncTimers.set(id, timer);
 return true;
}

async function flushProjectLinkSync(projectId) {
 const id = String(projectId || '');
 if (!id) return {ok:true,skipped:true};
 if (projectLinkSyncTimers.has(id)) {
  clearTimeout(projectLinkSyncTimers.get(id));
  projectLinkSyncTimers.delete(id);
 }
 if (projectLinkSyncRunning.has(id)) return projectLinkSyncRunning.get(id);
 const prepared = projectLinkSyncPending.get(id);
 if (!prepared) return {ok:true,skipped:true};
 projectLinkSyncPending.delete(id);
 const task = (async () => {
  const result = await syncProjectLinks(prepared.snapshot);
  if (result.ok && result.active !== false) projectLinkSyncSignatures.set(id, prepared.signature);
  else if (!result.ok && !projectLinkSyncPending.has(id)) {
   projectLinkSyncPending.set(id, prepared);
   try { OperationDiagnostics?.error?.('editor-common-project-links', new Error(result.reason || 'Common project links were not synchronized'), {projectId:id}); } catch {}
  }
  return result;
 })();
 projectLinkSyncRunning.set(id, task);
 try {
  return await task;
 } finally {
  if (projectLinkSyncRunning.get(id) === task) projectLinkSyncRunning.delete(id);
  const newer = projectLinkSyncPending.get(id);
  if (newer && newer.signature !== prepared.signature && !projectLinkSyncTimers.has(id)) {
   const timer = setTimeout(() => {
    projectLinkSyncTimers.delete(id);
    void flushProjectLinkSync(id);
   }, 250);
   projectLinkSyncTimers.set(id, timer);
  }
 }
}

async function getUsageByAsset() {
 const state = await loadState();
 if (!state.active) return {active:false,byAsset:new Map()};
 if (!state.db) return {active:true,byAsset:new Map(),error:'repository-unavailable'};
 const [links,items] = await Promise.all([readAll(state.db,'links'),readAll(state.db,'items')]);
 const projectNames = new Map(items.filter(row => row && row.itemType === 'project' && row.itemId)
  .map(row => [String(row.itemId),String(row.displayName || '名称未設定プロジェクト')]));
 const byAsset = new Map();
 for (const link of links) {
  if (!link || link.relation !== 'uses' || link.assetLegacyId == null) continue;
  const assetId = String(link.assetLegacyId);
  const projectId = String(link.projectLegacyId == null ? '' : link.projectLegacyId);
  if (!assetId || !projectId) continue;
  let usage = byAsset.get(assetId);
  if (!usage) {
   usage = {count:0,projectIds:[],projectNames:[]};
   byAsset.set(assetId,usage);
  }
  if (usage.projectIds.includes(projectId)) continue;
  usage.projectIds.push(projectId);
  usage.projectNames.push(projectNames.get(String(link.projectItemId)) || '名称未設定プロジェクト');
  usage.count = usage.projectIds.length;
 }
 return {active:true,byAsset};
}
'''

return_old = " return Object.freeze({loadState,mergeAssets,mergeFolders,saveAssets,saveFolder,markFolderDeleted,applyFolderDelete,removeAssets,getStatus,invalidate});"
return_new = " return Object.freeze({loadState,mergeAssets,mergeFolders,saveAssets,saveFolder,markFolderDeleted,applyFolderDelete,removeAssets,syncProjectLinks,scheduleProjectLinkSync,flushProjectLinkSync,getUsageByAsset,getStatus,invalidate});"
source = replace_once(source, return_old, bridge_extension + "\n" + return_new, "editor/common link synchronization methods")

persist_old = " ProjectEditorHistoryStore.schedule();\n if(baseline){"
persist_new = " ProjectEditorHistoryStore.schedule();\n try{window.TextVideoEditerAssetHubOrganization?.scheduleProjectLinkSync?.(state.project)}catch(error){try{OperationDiagnostics?.error?.('editor-common-project-links-schedule',error)}catch{}}\n if(baseline){"
source = replace_once(source, persist_old, persist_new, "central editor persistence hook")

flush_start = source.index("async function flushCurrentProjectSave(){")
flush_end = source.index("\nfunction scheduleProjectSave(){", flush_start)
flush_function = r'''async function flushCurrentProjectSave(){
 if(!projectEditorActive||!state.project)return true;
 const projectId=String(state.project.id||'');
 const flushCommonLinks=async()=>{
  try{
   const result=await window.TextVideoEditerAssetHubOrganization?.flushProjectLinkSync?.(projectId);
   if(result&&result.ok===false)try{OperationDiagnostics?.error?.('editor-common-project-links-flush',new Error(result.reason||'Common project links were not synchronized'),{projectId})}catch{}
  }catch(error){try{OperationDiagnostics?.error?.('editor-common-project-links-flush',error,{projectId})}catch{}}
 };
 if(!hasPendingProjectSave()){await flushCommonLinks();return true}
 if(projectSaveTimer){clearTimeout(projectSaveTimer);projectSaveTimer=0}
 captureProjectEditorState();projectEditorDirty=true;const revision=++projectMutationRevision,snapshot=clone(state.project);
 const result=await enqueueProjectSnapshot(snapshot,revision,{historyReason:'画面を離れる前',forceHistory:true});
 if(result.ok){
  if(result.mode==='fallback')toast('簡易保存しました。大容量素材を含む場合はバックアップをおすすめします。');
  await flushCommonLinks();
 }
 return !!result.ok;
}'''
source = source[:flush_start] + flush_function + source[flush_end:]

usage_start = source.index("async function showLibraryUsageReport(){")
usage_end = source.index("\n}\n\nfunction buildAssetLibraryRecord", usage_start) + 2
usage_function = r'''async function showLibraryUsageReport(){
 const commonUsageTask=(async()=>{try{return await window.TextVideoEditerAssetHubOrganization.getUsageByAsset()}catch{return {active:false,byAsset:new Map()}}})();
 const [assets,folders,legacyLinks,projects,commonUsage]=await Promise.all([getAssetLibraryRecords(),getLibraryFolders(),idbGetAll('projectAssetLinks'),getProjectRecords(),commonUsageTask]);
 const useMap=new Map(),projectNames=new Map(projects.map(project=>[String(project.id),project.name||'名称未設定プロジェクト'])),projectSets=new Map();
 for(const link of legacyLinks){
  const assetId=String(link.assetId||''),projectId=String(link.projectId||'');
  if(!assetId||!projectId)continue;
  useMap.set(assetId,(useMap.get(assetId)||0)+1);
  if(!projectSets.has(assetId))projectSets.set(assetId,[]);
  projectSets.get(assetId).push(projectNames.get(projectId)||'不明なプロジェクト');
 }
 if(commonUsage?.active&&commonUsage.byAsset instanceof Map){
  useMap.clear();projectSets.clear();
  for(const [assetId,usage] of commonUsage.byAsset){
   useMap.set(String(assetId),Number(usage?.count)||0);
   projectSets.set(String(assetId),Array.isArray(usage?.projectNames)?usage.projectNames.slice():[]);
  }
 }
 const used=assets.filter(asset=>(useMap.get(String(asset.id))||0)>0),shared=assets.filter(asset=>(useMap.get(String(asset.id))||0)>1),unused=assets.filter(asset=>(useMap.get(String(asset.id))||0)===0),total=assets.reduce((sum,asset)=>sum+(Number(asset.size)||0),0);
 const typeRows=['video','audio','image'].map(type=>({type,label:type==='video'?'動画':type==='audio'?'音声':'画像',items:assets.filter(asset=>asset.type===type)}));
 const byFolder=new Map();
 for(const asset of assets){const name=folders.length?getLibraryFolderPath(asset.folderId,folders)||'未分類':asset.folderId?'フォルダー':'未分類';byFolder.set(name,(byFolder.get(name)||0)+(Number(asset.size)||0))}
 const largest=[...assets].sort((a,b)=>(Number(b.size)||0)-(Number(a.size)||0)).slice(0,10);
 const body=$('#hubLibraryUsageBody');
 const typeHtml=typeRows.map(row=>'<tr><td>'+row.label+'</td><td>'+row.items.length+'</td><td>'+formatHubBytes(row.items.reduce((sum,asset)=>sum+(Number(asset.size)||0),0))+'</td></tr>').join('');
 const largestHtml=largest.map(asset=>'<tr><td class="hub-usage-name">'+escapeHtml(asset.name||'名称未設定')+'</td><td>'+escapeHtml((projectSets.get(String(asset.id))||[]).join('、')||'未使用')+'</td><td>'+formatHubBytes(asset.size)+'</td></tr>').join('');
 const folderHtml=[...byFolder].sort((a,b)=>b[1]-a[1]).map(entry=>'<tr><td class="hub-usage-name">'+escapeHtml(entry[0])+'</td><td>'+formatHubBytes(entry[1])+'</td></tr>').join('');
 const usageSource=commonUsage?.active?'使用先は共通リポジトリのリンク情報を表示しています。':'共通管理への初回移行前のため、従来のプロジェクト素材リンクを表示しています。';
 body.innerHTML='<div class="hub-usage-metrics"><div class="hub-usage-metric"><strong>'+assets.length+'</strong><span>登録素材</span></div><div class="hub-usage-metric"><strong>'+formatHubBytes(total)+'</strong><span>素材合計容量</span></div><div class="hub-usage-metric"><strong>'+used.length+'</strong><span>使用中素材</span></div><div class="hub-usage-metric"><strong>'+unused.length+'</strong><span>未使用素材</span></div></div><p class="hub-history-subtitle">'+usageSource+'</p><div class="hub-usage-section-title">種類別の内訳</div><table class="hub-usage-table"><thead><tr><th>種類</th><th>件数</th><th>容量</th></tr></thead><tbody>'+typeHtml+'</tbody></table><div class="hub-usage-section-title">共有・未使用状況</div><p class="hub-history-subtitle">複数プロジェクトで共有：'+shared.length+'件 ／ 未使用：'+unused.length+'件 ／ プロジェクト数：'+projects.length+'件</p><div class="hub-usage-section-title">容量の大きい素材 上位10件</div>'+(largest.length?'<table class="hub-usage-table"><thead><tr><th>素材</th><th>使用先</th><th>容量</th></tr></thead><tbody>'+largestHtml+'</tbody></table>':'<div class="hub-usage-empty">素材はまだありません。</div>')+'<div class="hub-usage-section-title">フォルダー別容量</div>'+(byFolder.size?'<table class="hub-usage-table"><thead><tr><th>フォルダー</th><th>容量</th></tr></thead><tbody>'+folderHtml+'</tbody></table>':'<div class="hub-usage-empty">フォルダーはありません。</div>');
 $('#hubLibraryUsageModal').hidden=false;
}'''
source = source[:usage_start] + usage_function + source[usage_end:]

for token in ["syncProjectLinks","scheduleProjectLinkSync","flushProjectLinkSync","getUsageByAsset","scheduleProjectLinkSync?.(state.project)"]:
    if token not in source:
        raise RuntimeError("V3.0.094 implementation missing " + token)
if source.count("3.0.094") < 6:
    raise RuntimeError("Unexpected V3.0.094 version-reference count.")

OUTPUT.write_text(source, encoding="utf-8")
(ROOT / "index.html").write_text(source, encoding="utf-8")

plan = """# TextVideoEditer V3.0.094 編集画面・共通リポジトリリンク同期 実装計画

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
"""
(ROOT / "docs/TextVideoEditer_V3.0.094_Implementation_Plan.md").write_text(plan, encoding="utf-8")

rules_path = ROOT / "docs/TextVideoEditer_開発継続ルール_V3.0.093.md"
rules = rules_path.read_text(encoding="utf-8")
rules += """

## V3.0.094 追加ルール：編集画面・共通リンク
- 編集画面のプロジェクト素材参照は、共通リポジトリの phase2 / completed を確認したプロファイルだけ items / links に同期する。
- 同期対象は小さなプロジェクト管理メタデータと素材IDリンクのみ。プロジェクト本文やBlobを共通DBへコピーしない。
- project itemの既存 labelIds / folderId / isFavorite 等を同期時に初期化・上書きしない。
- 共通linksは relation='uses' の当該プロジェクト分だけを差分更新する。他のrelationを削除しない。
- 共通DBに存在しないasset itemのリンクを作らない。旧DBのprojectAssetLinksは互換索引として維持する。
- 同期失敗は診断記録と再試行対象にし、プロジェクト本文の従来保存を妨げない。
"""
(ROOT / "docs/TextVideoEditer_開発継続ルール_V3.0.094.md").write_text(rules, encoding="utf-8")

living_source = ROOT / "docs/TextVideoEditer_タイトル・プロジェクト・素材管理_V3.0.093.md"
living = living_source.read_text(encoding="utf-8")
living += """

---

# V3.0.094 追補：編集画面と共通素材リポジトリの関連同期

## 編集画面の連携
- 編集画面の persist() を共通同期の入口とし、プロジェクトIDと素材ID集合をデバウンスして共通リポジトリへ反映する。
- 共通 items のプロジェクト行は表示名・キャンバス設定・素材数・要素数を更新する。
- 共通 links は projectItemId / assetItemId を使い、relation='uses' として素材使用関係を記録する。
- リンク同期は共通DB内の items と links の同一トランザクションで行う。
- 使用先レポートは共通linksが有効な場合、共通側のプロジェクト名・使用数を表示する。

## 変更しない領域
- 旧TextVideoEditerAssets DBのスキーマ、プロジェクト本文、素材Blob、サムネイル、autosave、recovery、編集履歴。
- 既存の旧 projectAssetLinks 保存経路。
- 初回移行前のプロファイルと、phase2 / completed のない共通DB。

## 受け入れ試験
実ブラウザーでのIndexedDBリンク同期、別タブ競合、未移行プロファイル、スマートフォン表示は別途確認する。静的検証だけで受け入れ完了とはしない。
"""
(ROOT / "docs/TextVideoEditer_タイトル・プロジェクト・素材管理_V3.0.094.md").write_text(living, encoding="utf-8")

readme_path = ROOT / "README.md"
readme = readme_path.read_text(encoding="utf-8")
readme = replace_once(readme,
 "- [バージョン別HTML V3.0.093](./TextVideoEditer_Ver.3.0.093_AssetRepositoryBridge.html)\n- [V3.0.093 静的検証・公開記録](./reports/V3.0.093_static_validation_2026-12-08.md)\n- [タイトル・プロジェクト・素材管理の継続計画](./docs/TextVideoEditer_タイトル・プロジェクト・素材管理_V3.0.093.md)\n- [V3.0.093 実装計画](./docs/TextVideoEditer_V3.0.093_Implementation_Plan.md)\n- バックアップ確認付きメタデータ移行後、素材の管理情報を共通リポジトリへ同期するブリッジを追加しました。素材Blobやプロジェクト本文は従来DBに残します。",
 "- [バージョン別HTML V3.0.094](./TextVideoEditer_Ver.3.0.094_EditorRepositoryLinks.html)\n- [V3.0.094 静的検証記録](./reports/V3.0.094_static_validation_2026-12-08.md)\n- [タイトル・プロジェクト・素材管理の継続計画](./docs/TextVideoEditer_タイトル・プロジェクト・素材管理_V3.0.094.md)\n- [V3.0.094 実装計画](./docs/TextVideoEditer_V3.0.094_Implementation_Plan.md)\n- 編集画面から共通リポジトリのプロジェクト素材リンクを同期し、使用先レポートも共通リンクから参照します。素材Blobやプロジェクト本文は従来DBに残します。",
 "README latest application section")
readme = readme.replace("**V3.0.093 静的検査・Pagesデプロイ：成功（2026-12-08）。実ブラウザー受け入れ試験・既存データ移行試験は未実施です。**",
 "**V3.0.094 静的検査：このリリース処理で実行。実ブラウザー受け入れ試験・既存データ移行試験は未実施です。**")
readme = readme.replace("[静的検証記録](./reports/V3.0.093_static_validation_2026-12-08.md)",
 "[静的検証記録](./reports/V3.0.094_static_validation_2026-12-08.md)")
readme_path.write_text(readme, encoding="utf-8")

testing_path = ROOT / "TESTING.md"
testing = testing_path.read_text(encoding="utf-8")
testing = testing.replace("# HTTPS受け入れテスト\n\n", """# HTTPS受け入れテスト

## V3.0.094 編集画面・共通リンク同期

- 編集画面の中央保存経路からプロジェクトitemと共通linksの関係をデバウンス同期する。
- 同期はphase2 / completedの移行記録が存在するプロファイルのみ有効。未移行プロファイルでは共通DBへ書き込まない。
- items と links の単一トランザクションで更新し、labelIds・folderId・favorite等の既存プロジェクト管理情報を保持する。
- 共通linksが有効な場合、素材使用先レポートに共通リポジトリのプロジェクト名を表示する。
- 素材Blob・サムネイル・プロジェクト本文・自動保存・復旧データ・編集履歴は従来DBに残す。
- 静的検査ではHTML内ID重複、JavaScript構文、必須同期フック、index.htmlと最新本体の一致を確認する。
- 実ブラウザーでのIndexedDB CRUD、移行済み／未移行切替、別タブ競合、失敗時再試行、PC／スマートフォン表示は未実施。

""",1)
testing_path.write_text(testing, encoding="utf-8")

changelog_path = ROOT / "CHANGELOG.md"
changelog = changelog_path.read_text(encoding="utf-8")
changelog = changelog.replace("# TextVideoEditer 更新履歴\n\n", """# TextVideoEditer 更新履歴

## V3.0.094 — 2026-12-08
- 編集画面の中央保存経路から、共通リポジトリのプロジェクトitemと素材使用linksをデバウンス同期。
- 同期対象のプロジェクト管理情報は差分更新し、既存labelIds・folderId・favoriteを維持。
- 共通 items / links を同一トランザクションで更新し、共通DBに存在しない素材のghost linkを作らない。
- 素材使用先レポートは共通linksが有効な場合にプロジェクト名と使用先情報を表示。
- 旧DBのスキーマ、プロジェクト本文、素材Blob、自動保存、復旧データ、編集履歴の保存先は変更なし。
- 実ブラウザー受け入れ試験は未実施。

""",1)
changelog_path.write_text(changelog, encoding="utf-8")

MARKER.unlink()

validation = subprocess.run(["python3", ".github/scripts/validate_site.py"], cwd=ROOT, text=True, capture_output=True)
if validation.returncode:
    raise SystemExit("V3.0.094 static validation failed:\n" + validation.stdout + "\n" + validation.stderr)
summary = validation.stdout.strip()
match = re.search(r"Validated (\d+) HTML files, (\d+) static IDs, (\d+) inline JavaScript blocks", summary)
if not match:
    raise SystemExit("Could not parse static validation summary: " + summary)

report = """# V3.0.094 静的検証記録

- 実行日：2026-12-08
- 対象アプリ：TextVideoEditer_Ver.3.0.094_EditorRepositoryLinks.html
- 静的検証：成功

## 静的検証結果
- HTMLファイル：""" + match.group(1) + """件
- 静的ID：""" + match.group(2) + """件
- インラインJavaScript：""" + match.group(3) + """ブロック
- 重複ID：0件（検査成功）
- JavaScript構文エラー：0件（Node.js --check成功）
- V3.0.094の必須リンク同期関数・persistフック：検査成功
- index.htmlと最新バージョン別HTML：完全一致

## 実装範囲
- 完了済みphase2メタデータ移行を確認したプロファイルだけ、編集画面のプロジェクトitemと素材使用linksを同期。
- 共通 items / links の同一トランザクションで関係を更新。
- プロジェクト管理属性 labelIds / folderId / isFavorite を保持。
- 使用先レポートは共通linksからプロジェクト名と使用数を取得。未移行時は旧索引を使用。
- 旧DBのスキーマ・プロジェクト本文・素材Blob・サムネイル・autosave・recovery・編集履歴は変更なし。

## 未検証
- 実ブラウザーでのIndexedDB書き込み・読み戻しと同期結果。
- 移行済み／未移行プロファイルの切替動作。
- 別タブ競合、DBブロック、書込み失敗、再試行。
- PC／スマートフォンの表示と実操作。
- 実ユーザーデータでの操作。実データ移行は行っていない。

静的検査の成功は、実ブラウザーや実ユーザーデータでの受け入れ成功を意味しない。
"""
(ROOT / "reports/V3.0.094_static_validation_2026-12-08.md").write_text(report, encoding="utf-8")

validation = subprocess.run(["python3", ".github/scripts/validate_site.py"], cwd=ROOT, text=True, capture_output=True)
if validation.returncode:
    raise SystemExit("Final V3.0.094 static validation failed:\n" + validation.stdout + "\n" + validation.stderr)

subprocess.run(["git", "add", "-A"], cwd=ROOT, check=True)
if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=ROOT).returncode == 0:
    raise SystemExit("V3.0.094 generated no staged changes.")
subprocess.run([
    "git", "-c", "user.name=github-actions[bot]",
    "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
    "commit", "-m", "Generate TextVideoEditer V3.0.094 editor repository links"
], cwd=ROOT, check=True)
subprocess.run(["git", "push", "origin", "HEAD:main"], cwd=ROOT, check=True)
print(OUTPUT.name + " created.")
print(summary)
print("index.html synchronized and pushed to main.")
