from pathlib import Path
import subprocess

ROOT = Path.cwd()
MARKER = ROOT / ".github/patches/v3.0.093.ready"
BASE = ROOT / "TextVideoEditer_Ver.3.0.092_UnifiedManagementUI.html"
OUTPUT = ROOT / "TextVideoEditer_Ver.3.0.093_AssetRepositoryBridge.html"

if not MARKER.exists():
    print("No pending V3.0.093 release.")
    raise SystemExit(0)
if not BASE.exists() or OUTPUT.exists():
    raise SystemExit("V3.0.092 source is missing or V3.0.093 output already exists.")

source = BASE.read_text(encoding="utf-8")

def replace_once(value, old, new, label):
    count = value.count(old)
    if count != 1:
        raise RuntimeError(label + ": expected exactly one match, got " + str(count))
    return value.replace(old, new, 1)

def replace_scoped(value, start_marker, end_marker, old, new, label):
    start = value.index(start_marker)
    end = value.index(end_marker, start + len(start_marker))
    block = value[start:end]
    count = block.count(old)
    if count != 1:
        raise RuntimeError(label + ": expected exactly one scoped match, got " + str(count))
    return value[:start] + block.replace(old, new, 1) + value[end:]

if source.count("3.0.092") != 6:
    raise SystemExit("Unexpected V3.0.092 version-reference count; refusing to patch.")
source = source.replace("3.0.092", "3.0.093")

bridge = r'''
/* V3.0.093 — Common repository bridge for asset management metadata.
 * Activation requires a completed phase-2 migration report. The legacy database
 * remains the physical Blob/project-data store. No Blob data is copied here.
 */
const TextVideoEditerAssetHubOrganization = (() => {
 'use strict';
 const DB_FLAG = 'textvideoediter.repository.initialized.v1';
 const itemId = id => 'asset:' + encodeURIComponent(String(id == null ? '' : id));
 const folderId = id => 'folder:' + encodeURIComponent('assetFolder:' + String(id == null ? '' : id));
 const now = () => new Date().toISOString();
 const normalize = value => String(value || '').normalize('NFKC').replace(/\s+/g,' ').trim().toLocaleLowerCase('ja-JP');
 let cachedState = null, cachedAt = 0, statePromise = null;

 function isAssetFolder(row) {
  const id = String(row && row.id || '');
  return !!row && (row.folderKind === 'asset' || row.source === 'assetFolders' || id.startsWith('folder:assetFolder%3A'));
 }
 function readAll(db, name) {
  return new Promise((resolve, reject) => {
   let rows = [];
   try {
    const tx = db.transaction(name, 'readonly'), request = tx.objectStore(name).getAll();
    request.onsuccess = () => { rows = Array.isArray(request.result) ? request.result : []; };
    request.onerror = () => reject(request.error || new Error(name + 'を読み取れません。'));
    tx.oncomplete = () => resolve(rows);
    tx.onerror = () => reject(tx.error || new Error(name + 'の読み取りに失敗しました。'));
    tx.onabort = () => reject(tx.error || new Error(name + 'の読み取りが中断されました。'));
   } catch (error) { reject(error); }
  });
 }
 async function repositoryMayExist() {
  let known = false;
  try { known = localStorage.getItem(DB_FLAG) === '1'; } catch {}
  if (!known && typeof indexedDB !== 'undefined' && typeof indexedDB.databases === 'function') {
   try {
    const rows = await indexedDB.databases();
    known = rows.some(row => row && row.name === 'TextVideoEditerRepository');
   } catch {}
  }
  return known;
 }
 async function loadState(force = false) {
  if (!force && cachedState && Date.now() - cachedAt < 650) return cachedState;
  if (!force && statePromise) return statePromise;
  statePromise = (async () => {
   const api = window.TextVideoEditerRepository;
   if (!api || typeof api.open !== 'function' || !(await repositoryMayExist())) {
    return {active:false,db:null,items:new Map(),folders:[],folderByLegacy:new Map(),labels:new Map(),migratedAt:''};
   }
   const db = await api.open();
   const runs = await readAll(db, 'migrationRuns');
   const completed = runs.filter(row =>
    row && row.kind === 'metadata-migration' && row.phase === 'phase2' && row.status === 'completed'
   );
   if (!completed.length) {
    return {active:false,db,items:new Map(),folders:[],folderByLegacy:new Map(),labels:new Map(),migratedAt:''};
   }
   const [itemRows,allFolders,labelRows] = await Promise.all([
    readAll(db,'items'), readAll(db,'folders'), readAll(db,'labels')
   ]);
   const items = new Map(itemRows.filter(row =>
    row && row.legacyId != null && row.storageRef && row.storageRef.adapter === 'assetLibrary'
   ).map(row => [String(row.legacyId),row]));
   const folders = allFolders.filter(isAssetFolder);
   const folderByLegacy = new Map(folders.filter(row => row.legacyId != null && !row.isDeleted)
    .map(row => [String(row.legacyId),row]));
   const labels = new Map(labelRows.filter(row => row && row.id).map(row => [String(row.id),row]));
   const migratedAt = completed.map(row => row.completedAt || row.startedAt || '').sort().pop() || '';
   return {active:true,db,items,folders,folderByLegacy,labels,migratedAt};
  })();
  try {
   cachedState = await statePromise;
   cachedAt = Date.now();
   return cachedState;
  } finally { statePromise = null; }
 }
 function invalidate() { cachedState = null; cachedAt = 0; statePromise = null; }
 function commonFolderLegacyId(state, commonId) {
  if (!commonId) return '';
  const row = state.folders.find(folder => String(folder.id) === String(commonId) && !folder.isDeleted);
  return row && row.legacyId != null ? String(row.legacyId) : '';
 }
 async function mergeAssets(legacyRows) {
  const rows = Array.isArray(legacyRows) ? legacyRows : [];
  const state = await loadState();
  if (!state.active) return rows;
  return rows.map(row => {
   const item = state.items.get(String(row.id));
   if (!item) return row;
   const commonTime = Date.parse(item.updatedAt || item.importedAt || '') || 0;
   const legacyTime = Date.parse(row.updatedAt || row.addedAt || '') || 0;
   if (legacyTime > commonTime) return row;
   const meta = item.metadata && typeof item.metadata === 'object' ? item.metadata : {};
   const commonFolderId = item.folderId == null ? '' : commonFolderLegacyId(state,item.folderId);
   const folderValue = item.folderId ? commonFolderId : String(meta.legacyFolderId || '');
   return {
    ...row,
    name:String(item.displayName || row.name || '名称未設定素材'),
    type:['video','audio','image'].includes(item.itemType) ? item.itemType : row.type,
    favorite:!!item.isFavorite,
    folderId:folderValue,
    updatedAt:item.updatedAt || row.updatedAt,
    addedAt:item.createdAt || row.addedAt,
    size:item.sizeBytes == null ? row.size : Number(item.sizeBytes) || 0,
    mimeType:meta.mimeType == null ? row.mimeType : String(meta.mimeType || ''),
    duration:meta.duration == null ? row.duration : Number(meta.duration) || null,
    width:meta.width == null ? row.width : Number(meta.width) || 0,
    height:meta.height == null ? row.height : Number(meta.height) || 0,
    waveform:Array.isArray(meta.waveform) ? meta.waveform : row.waveform,
    fingerprint:meta.fingerprint == null ? row.fingerprint : String(meta.fingerprint || ''),
    fingerprintVersion:meta.fingerprintVersion == null ? row.fingerprintVersion : Number(meta.fingerprintVersion) || 0,
    duplicateOf:meta.duplicateOf == null ? row.duplicateOf : String(meta.duplicateOf || ''),
    tags:Array.isArray(meta.legacyTags) ? meta.legacyTags : row.tags
   };
  });
 }
 async function mergeFolders(legacyRows) {
  const legacy = Array.isArray(legacyRows) ? legacyRows : [];
  const state = await loadState();
  if (!state.active) return legacy;
  const output = [], legacyById = new Map(legacy.map(row => [String(row.id),row]));
  const commonIds = new Set(), tombstones = new Map();
  for (const row of state.folders) {
   if (row.legacyId == null) continue;
   const id = String(row.legacyId);
   if (row.isDeleted) {
    tombstones.set(id,Date.parse(row.deletedAt || row.updatedAt || '') || 0);
    continue;
   }
   commonIds.add(id);
   const old = legacyById.get(id);
   const commonTime = Date.parse(row.updatedAt || '') || 0;
   const legacyTime = Date.parse(old && old.updatedAt || '') || 0;
   if (old && legacyTime > commonTime) { output.push(old); continue; }
   const parentLegacy = row.parentId ? commonFolderLegacyId(state,row.parentId) : '';
   const meta = row.metadata && typeof row.metadata === 'object' ? row.metadata : {};
   output.push({
    ...(old || {}), id,
    name:String(row.name || old && old.name || 'フォルダー'),
    parentId:parentLegacy || String(meta.legacyParentId || ''),
    createdAt:row.createdAt || old && old.createdAt || now(),
    updatedAt:row.updatedAt || old && old.updatedAt || now()
   });
  }
  for (const old of legacy) {
   const id = String(old.id);
   if (commonIds.has(id)) continue;
   const deletedAt = tombstones.get(id) || 0;
   const legacyTime = Date.parse(old.updatedAt || '') || 0;
   if (deletedAt && deletedAt >= legacyTime) continue;
   if (!output.some(row => String(row.id) === id)) output.push(old);
  }
  return output;
 }
 function buildAssetItem(asset, previous, state) {
  const id = String(asset.id), stamp = now(), legacyFolderId = String(asset.folderId || '');
  const folder = legacyFolderId ? state.folderByLegacy.get(legacyFolderId) : null;
  const mediaType = ['video','audio','image'].includes(asset.type) ? asset.type : 'other';
  const oldMeta = previous && previous.metadata && typeof previous.metadata === 'object' ? previous.metadata : {};
  let labelIds = previous && Array.isArray(previous.labelIds) ? previous.labelIds.slice() : [];
  if (!previous && Array.isArray(asset.tags)) {
   const labelsByName = new Map([...state.labels.values()].map(label => [normalize(label.name),String(label.id)]));
   labelIds = [...new Set(asset.tags.map(tag => labelsByName.get(normalize(tag))).filter(Boolean))];
  }
  return {
   ...(previous || {}),
   itemId:itemId(id),legacyId:id,itemType:mediaType,
   displayName:String(asset.name || '名称未設定素材'),
   folderId:folder ? String(folder.id) : null,
   labelIds,isFavorite:!!asset.favorite,
   createdAt:asset.addedAt || previous && previous.createdAt || stamp,
   updatedAt:asset.updatedAt || stamp,
   lastOpenedAt:previous && previous.lastOpenedAt || null,
   sizeBytes:Number(asset.size) || 0,
   availability:previous && previous.availability || 'unverified',
   storageRef:{adapter:'assetLibrary',key:id,blobKey:id,thumbnailKey:'__tved_asset_preview__:'+id},
   metadata:{
    ...oldMeta,
    mimeType:String(asset.mimeType || ''),
    duration:Number(asset.duration) || 0,
    width:Number(asset.width) || 0,
    height:Number(asset.height) || 0,
    waveform:Array.isArray(asset.waveform) ? asset.waveform : null,
    fingerprint:String(asset.fingerprint || ''),
    fingerprintVersion:Number(asset.fingerprintVersion) || 0,
    duplicateOf:String(asset.duplicateOf || ''),
    legacyFolderId,
    legacyTags:Array.isArray(asset.tags) ? asset.tags.slice() : [],
    sourceStore:'assetLibrary'
   },
   importedAt:previous && previous.importedAt || stamp,
   sourceFingerprint:previous && previous.sourceFingerprint || 'asset-hub-user-metadata',
   metadataVersion:1
  };
 }
 async function saveAssets(assets) {
  const state = await loadState();
  if (!state.active) return {ok:true,active:false};
  if (!state.db) return {ok:false,active:true};
  const rows = [...new Map((assets || []).filter(row => row && row.id != null)
   .map(row => [String(row.id),row])).values()];
  if (!rows.length) return {ok:true,active:true};
  const ok = await new Promise(resolve => {
   let tx;
   try {
    tx = state.db.transaction('items','readwrite');
    const store = tx.objectStore('items');
    for (const asset of rows) {
     const request = store.get(itemId(asset.id));
     request.onsuccess = () => store.put(buildAssetItem(asset,request.result || null,state));
     request.onerror = () => { try { tx.abort(); } catch {} };
    }
    tx.oncomplete = () => resolve(true);
    tx.onerror = () => resolve(false);
    tx.onabort = () => resolve(false);
   } catch { resolve(false); }
  });
  if (ok) invalidate();
  return {ok,active:true};
 }
 async function saveFolder(folder) {
  const state = await loadState();
  if (!state.active) return {ok:true,active:false};
  if (!state.db || !folder || folder.id == null) return {ok:false,active:true};
  const legacyId = String(folder.id),parentLegacy = String(folder.parentId || '');
  const parent = parentLegacy ? state.folderByLegacy.get(parentLegacy) : null;
  if (parentLegacy && !parent) return {ok:false,active:true};
  const commonId = folderId(legacyId), stamp = now();
  return await new Promise(resolve => {
   let tx;
   try {
    tx = state.db.transaction('folders','readwrite');
    const store = tx.objectStore('folders'), request = store.get(commonId);
    request.onsuccess = () => {
     const previous = request.result || {};
     store.put({
      ...previous,id:commonId,legacyId,folderKind:'asset',source:'assetFolders',
      name:String(folder.name || 'フォルダー'),
      parentId:parent ? String(parent.id) : '',
      createdAt:folder.createdAt || previous.createdAt || stamp,
      updatedAt:folder.updatedAt || stamp,
      metadata:{...(previous.metadata || {}),legacyParentId:parentLegacy},
      isDeleted:false,deletedAt:null,metadataVersion:1
     });
    };
    request.onerror = () => { try { tx.abort(); } catch {} };
    tx.oncomplete = () => resolve({ok:true,active:true});
    tx.onerror = () => resolve({ok:false,active:true});
    tx.onabort = () => resolve({ok:false,active:true});
   } catch { resolve({ok:false,active:true}); }
  }).then(result => { if (result.ok) invalidate(); return result; });
 }
 async function applyFolderDelete(legacyId,parentLegacy,assets,children) {
  const state = await loadState();
  if (!state.active) return {ok:true,active:false};
  if (!state.db) return {ok:false,active:true};
  const parent = parentLegacy ? state.folderByLegacy.get(String(parentLegacy)) : null;
  if (parentLegacy && !parent) return {ok:false,active:true};
  const stamp = now(), targetId = folderId(legacyId);
  const ok = await new Promise(resolve => {
   let tx;
   try {
    tx = state.db.transaction(['items','folders'],'readwrite');
    const items = tx.objectStore('items'),folders = tx.objectStore('folders');
    for (const asset of assets || []) {
     const request = items.get(itemId(asset.id));
     request.onsuccess = () => { items.put(buildAssetItem(asset,request.result || null,state)); };
     request.onerror = () => { try { tx.abort(); } catch {} };
    }
    for (const child of children || []) {
     const request = folders.get(folderId(child.id));
     request.onsuccess = () => {
      const previous = request.result;
      if (!previous) { try { tx.abort(); } catch {} return; }
      folders.put({...previous,name:String(child.name || previous.name),parentId:parent ? String(parent.id) : '',updatedAt:stamp,metadata:{...(previous.metadata || {}),legacyParentId:String(parentLegacy || '')}});
     };
     request.onerror = () => { try { tx.abort(); } catch {} };
    }
    const request = folders.get(targetId);
    request.onsuccess = () => {
     const previous = request.result || state.folderByLegacy.get(String(legacyId)) || {id:targetId,legacyId:String(legacyId),folderKind:'asset',source:'assetFolders',name:'削除済みフォルダー'};
     folders.put({...previous,isDeleted:true,deletedAt:stamp,updatedAt:stamp});
    };
    request.onerror = () => { try { tx.abort(); } catch {} };
    tx.oncomplete = () => resolve(true);
    tx.onerror = () => resolve(false);
    tx.onabort = () => resolve(false);
   } catch { resolve(false); }
  });
  if (ok) invalidate();
  return {ok,active:true};
 }
 async function markFolderDeleted(legacyId) { return applyFolderDelete(legacyId,'',[],[]); }
 async function removeAssets(ids) {
  const state = await loadState();
  if (!state.active) return {ok:true,active:false};
  if (!state.db) return {ok:false,active:true};
  const values = [...new Set((ids || []).map(String).filter(Boolean))];
  const ok = await new Promise(resolve => {
   let tx;
   try {
    tx = state.db.transaction(['items','links'],'readwrite');
    const items = tx.objectStore('items'),links = tx.objectStore('links');
    for (const id of values) {
     items.delete(itemId(id));
     const request = links.index('byAsset').getAll(itemId(id));
     request.onsuccess = () => { for (const row of request.result || []) links.delete(row.id); };
     request.onerror = () => { try { tx.abort(); } catch {} };
    }
    tx.oncomplete = () => resolve(true);
    tx.onerror = () => resolve(false);
    tx.onabort = () => resolve(false);
   } catch { resolve(false); }
  });
  if (ok) invalidate();
  return {ok,active:true};
 }
 async function getStatus() {
  const state = await loadState();
  return {active:!!state.active,assetCount:state.items.size,folderCount:state.folders.filter(row => !row.isDeleted).length,migratedAt:state.migratedAt || ''};
 }
 return Object.freeze({loadState,mergeAssets,mergeFolders,saveAssets,saveFolder,markFolderDeleted,applyFolderDelete,removeAssets,getStatus,invalidate});
})();
window.TextVideoEditerAssetHubOrganization = TextVideoEditerAssetHubOrganization;
'''

source = replace_once(source,
    '<div id="hubLibrarySummary" class="hub-library-summary"></div>',
    '<div id="hubLibrarySummary" class="hub-library-summary"></div><div id="hubLibraryRepositoryMode" class="hub-library-repository-mode" role="status"></div>',
    "repository status node")
source = replace_once(source,
    'window.TextVideoEditerHubLabels = TextVideoEditerHubLabels;',
    'window.TextVideoEditerHubLabels = TextVideoEditerHubLabels;\n' + bridge,
    "repository adapter insertion")

source = replace_once(source,
    "  assetLibraryReadStatus={ok:primary.ok||fallback.length>0,source,reason:primary.reason||''};\n  return records;",
    "  assetLibraryReadStatus={ok:primary.ok||fallback.length>0,source,reason:primary.reason||''};\n  try{return await window.TextVideoEditerAssetHubOrganization.mergeAssets(records)}catch(error){try{OperationDiagnostics?.error?.('asset-common-repository-read',error)}catch{}}\n  return records;",
    "asset read overlay")

source = replace_once(source,
    "async function getLibraryFolders(){\n const rows=await idbGetAll('assetFolders');if(rows.length)return rows;\n try{const legacy=JSON.parse(localStorage.getItem(LIBRARY_FOLDERS_FALLBACK_KEY)||'[]');return Array.isArray(legacy)?legacy:[]}catch{return []}\n}",
    "async function getLibraryFolders(){\n const rows=await idbGetAll('assetFolders');let legacy=rows;\n if(!legacy.length){try{const parsed=JSON.parse(localStorage.getItem(LIBRARY_FOLDERS_FALLBACK_KEY)||'[]');legacy=Array.isArray(parsed)?parsed:[]}catch{legacy=[]}}\n try{return await window.TextVideoEditerAssetHubOrganization.mergeFolders(legacy)}catch(error){try{OperationDiagnostics?.error?.('asset-folder-common-repository-read',error)}catch{}}\n return legacy;\n}",
    "folder read overlay")

source = replace_scoped(source,
 "async function saveLibraryFolder(folder){","function flattenLibraryFolders(folders){",
 "async function saveLibraryFolder(folder){\n const db=await openDB();if(!db){try{const rows=await getLibraryFolders(),next=rows.filter(x=>x.id!==folder.id);next.push(folder);localStorage.setItem(LIBRARY_FOLDERS_FALLBACK_KEY,JSON.stringify(next));return true}catch{return false}}\n return new Promise(resolve=>{try{const tx=db.transaction('assetFolders','readwrite');tx.objectStore('assetFolders').put(folder);tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}})\n}\n",
 "async function saveLibraryFolder(folder){\n const db=await openDB();let saved=false;\n if(!db){try{const rows=await getLibraryFolders(),next=rows.filter(x=>String(x.id)!==String(folder.id));next.push(folder);localStorage.setItem(LIBRARY_FOLDERS_FALLBACK_KEY,JSON.stringify(next));saved=true}catch{saved=false}}\n else saved=await new Promise(resolve=>{try{const tx=db.transaction('assetFolders','readwrite');tx.objectStore('assetFolders').put(folder);tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}});\n if(!saved)return false;\n try{const common=await window.TextVideoEditerAssetHubOrganization.saveFolder(folder);if(!common.ok)OperationDiagnostics?.error?.('asset-folder-common-write',new Error('Common repository write failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-folder-common-write',error)}catch{}}\n return true;\n}\n",
 "save asset folder mirror")

source = replace_scoped(source,
 "async function deleteLibraryFolderRecord(folderId){","function flattenLibraryFolders(folders){",
 "async function deleteLibraryFolderRecord(folderId){\n const db=await openDB();if(db)await new Promise(resolve=>{try{const tx=db.transaction('assetFolders','readwrite');tx.objectStore('assetFolders').delete(folderId);tx.oncomplete=resolve;tx.onerror=resolve;tx.onabort=resolve}catch{resolve()}});\n try{const rows=await getLibraryFolders();localStorage.setItem(LIBRARY_FOLDERS_FALLBACK_KEY,JSON.stringify(rows.filter(x=>x.id!==folderId)))}catch{}\n}\n",
 "async function deleteLibraryFolderRecord(folderId){\n const db=await openDB();if(db){const ok=await new Promise(resolve=>{try{const tx=db.transaction('assetFolders','readwrite');tx.objectStore('assetFolders').delete(folderId);tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}});if(!ok)return false}\n try{const rows=await getLibraryFolders();localStorage.setItem(LIBRARY_FOLDERS_FALLBACK_KEY,JSON.stringify(rows.filter(x=>String(x.id)!==String(folderId))))}catch{}\n try{const common=await window.TextVideoEditerAssetHubOrganization.markFolderDeleted(folderId);if(!common.ok)OperationDiagnostics?.error?.('asset-folder-common-delete',new Error('Common repository tombstone failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-folder-common-delete',error)}catch{}}\n return true;\n}\n",
 "folder tombstone mirror")

source = replace_scoped(source,
 "async function saveAssetLibraryRecord(asset){","function assetLibraryRecordEquivalent(a,b){",
 "async function saveAssetLibraryRecord(asset){\n if(!asset?.id)return false;\n const now=new Date().toISOString(),db=await openDB(),old=await idbGet('assetLibrary',asset.id),record=buildAssetLibraryRecord(asset,old,now);\n if(db)await new Promise(resolve=>{try{const tx=db.transaction('assetLibrary','readwrite');tx.objectStore('assetLibrary').put(record);tx.oncomplete=resolve;tx.onerror=resolve;tx.onabort=resolve}catch{resolve()}});\n try{const items=JSON.parse(localStorage.getItem(LIBRARY_INDEX_KEY)||'[]').filter(x=>x.id!==record.id);items.push(record);localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify(items))}catch{}\n return !!db;\n}\n",
 "async function saveAssetLibraryRecord(asset){\n if(!asset?.id)return false;\n const now=new Date().toISOString(),db=await openDB(),old=await idbGet('assetLibrary',asset.id),record=buildAssetLibraryRecord(asset,old,now);\n let saved=false;\n if(db)saved=await new Promise(resolve=>{try{const tx=db.transaction('assetLibrary','readwrite');tx.objectStore('assetLibrary').put(record);tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}});\n try{const items=JSON.parse(localStorage.getItem(LIBRARY_INDEX_KEY)||'[]').filter(x=>String(x.id)!==String(record.id));items.push(record);localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify(items))}catch{}\n if(saved){try{const common=await window.TextVideoEditerAssetHubOrganization.saveAssets([record]);if(!common.ok)OperationDiagnostics?.error?.('asset-common-save',new Error('Common repository write failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-common-save',error)}catch{}}}\n return saved;\n}\n",
 "single asset metadata mirror")

source = replace_once(source,
 " if(!persisted){\n  try{localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify([...byId.values()]));completed=updates.length;try{onProgress?.(completed,updates.length)}catch{}}\n  catch(error){console.warn('Asset library batch index could not be persisted:',error)}\n }\n return completed;",
 " if(!persisted){\n  try{localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify([...byId.values()]));completed=updates.length;try{onProgress?.(completed,updates.length)}catch{}}\n  catch(error){console.warn('Asset library batch index could not be persisted:',error)}\n }else{\n  try{const common=await window.TextVideoEditerAssetHubOrganization.saveAssets(updates);if(!common.ok)OperationDiagnostics?.error?.('asset-common-batch-save',new Error('Common repository batch write failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-common-batch-save',error)}catch{}}\n }\n return completed;",
 "asset batch common mirror")

source = replace_once(source,
 "if(db){const ok=await new Promise(resolve=>{try{const tx=db.transaction('assetLibrary','readwrite');tx.objectStore('assetLibrary').put(next);tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}});if(!ok)return false}try{const items=records.filter(x=>x.id!==assetId);items.push(next);localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify(items))}catch{}await renderHubLibrary();return true}",
 "if(db){const ok=await new Promise(resolve=>{try{const tx=db.transaction('assetLibrary','readwrite');tx.objectStore('assetLibrary').put(next);tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}});if(!ok)return false}try{const items=records.filter(x=>x.id!==assetId);items.push(next);localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify(items))}catch{}try{const common=await window.TextVideoEditerAssetHubOrganization.saveAssets([next]);if(!common.ok)OperationDiagnostics?.error?.('asset-common-meta-update',new Error('Common repository update failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-common-meta-update',error)}catch{}}await renderHubLibrary();return true}",
 "asset favorite/tag/name common mirror")

source = replace_scoped(source,
 "async function persistAssetFolderChanges(rows){","function updateLibraryBulkUi(visibleIds=[]){",
 " const db=await openDB();if(db){const ok=await new Promise(resolve=>{try{const tx=db.transaction('assetLibrary','readwrite');const store=tx.objectStore('assetLibrary');rows.forEach(row=>store.put(row));tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}});if(!ok)return false}\n try{localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify(merged))}catch{return false}\n return true;",
 " const db=await openDB();if(db){const ok=await new Promise(resolve=>{try{const tx=db.transaction('assetLibrary','readwrite');const store=tx.objectStore('assetLibrary');rows.forEach(row=>store.put(row));tx.oncomplete=()=>resolve(true);tx.onerror=()=>resolve(false);tx.onabort=()=>resolve(false)}catch{resolve(false)}});if(!ok)return false}\n try{localStorage.setItem(LIBRARY_INDEX_KEY,JSON.stringify(merged))}catch{return false}\n try{const common=await window.TextVideoEditerAssetHubOrganization.saveAssets(rows);if(!common.ok)OperationDiagnostics?.error?.('asset-common-folder-move',new Error('Common repository folder move failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-common-folder-move',error)}catch{}}\n return true;",
 "asset move common mirror")

source = replace_scoped(source,
 "async function commitAssetFolderDelete(folderId){","async function moveLibraryFolder(folderId,targetParentId){",
 " const db=await openDB();let ok=false;",
 " const bridge=window.TextVideoEditerAssetHubOrganization;\n const common=await bridge.applyFolderDelete(folderId,parentId,changed,movedChildren);\n if(!common.ok)throw new Error('共通管理へのフォルダー変更を保存できませんでした。元データを保持して処理を中止しました。');\n const db=await openDB();let ok=false;",
 "asset folder delete common transaction")

source = replace_scoped(source,
 "async function bulkRenameLibraryAssets(){","async function bulkMoveLibraryAssets(){",
 "selectedLibraryAssetIds.clear();await renderHubLibrary();toast(",
 "try{const common=await window.TextVideoEditerAssetHubOrganization.saveAssets(changed);if(!common.ok)OperationDiagnostics?.error?.('asset-common-bulk-rename',new Error('Common repository rename failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-common-bulk-rename',error)}catch{}}selectedLibraryAssetIds.clear();await renderHubLibrary();toast(",
 "bulk rename common write")

source = replace_scoped(source,
 "async function removeLibraryAsset(assetId){","function normalizeTimelineTrackLayout(value){",
 "await deleteBlob(assetId);await deleteBlob(HUB_ASSET_THUMB_PREFIX+assetId);clearHubThumbCache(assetId);",
 "await deleteBlob(assetId);await deleteBlob(HUB_ASSET_THUMB_PREFIX+assetId);clearHubThumbCache(assetId);try{const common=await window.TextVideoEditerAssetHubOrganization.removeAssets([assetId]);if(!common.ok)OperationDiagnostics?.error?.('asset-common-delete',new Error('Common repository cleanup failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-common-delete',error)}catch{}}",
 "single asset common cleanup")

source = replace_scoped(source,
 "async function bulkDeleteUnusedLibraryAssets(){","async function readGenericStoreZip(file){",
 "if(!deleted){toast('削除処理に失敗しました。選択した素材は保持されています');return}for(const id of eligible)",
 "if(!deleted){toast('削除処理に失敗しました。選択した素材は保持されています');return}try{const common=await window.TextVideoEditerAssetHubOrganization.removeAssets(eligible);if(!common.ok)OperationDiagnostics?.error?.('asset-common-bulk-delete',new Error('Common repository cleanup failed'))}catch(error){try{OperationDiagnostics?.error?.('asset-common-bulk-delete',error)}catch{}}for(const id of eligible)",
 "bulk asset common cleanup")

source = replace_scoped(source,
 "async function saveAssetFingerprintPatches(patches){","async function stageMediaFilesForImport(",
 "  return ok?unique.size:0;",
 "  if(ok){try{const snapshot=await readAssetLibraryRowsSnapshot(),ids=new Set(unique.keys());if(snapshot.ok){const common=await window.TextVideoEditerAssetHubOrganization.saveAssets(snapshot.rows.filter(row=>ids.has(String(row.id))));if(!common.ok)OperationDiagnostics?.error?.('asset-common-fingerprint',new Error('Common repository fingerprint update failed'))}}catch(error){try{OperationDiagnostics?.error?.('asset-common-fingerprint',error)}catch{}}}\n  return ok?unique.size:0;",
 "fingerprint common sync")

source = replace_once(source,
 "  return {report,inserted,issues:built.issues,counts:{items:inserted.items.length,folders:inserted.folders.length,labels:inserted.labels.length,links:inserted.links.length},sourceCounts:snapshot.counts};",
 "  try{localStorage.setItem('textvideoediter.repository.initialized.v1','1')}catch{}\n  try{window.TextVideoEditerAssetHubOrganization?.invalidate?.()}catch{}\n  return {report,inserted,issues:built.issues,counts:{items:inserted.items.length,folders:inserted.folders.length,labels:inserted.labels.length,links:inserted.links.length},sourceCounts:snapshot.counts};",
 "migration initialization flag")

source = replace_once(source,
 "  let labelState={labels:[],items:new Map(),available:false};\n  try{labelState=await TextVideoEditerHubLabels.load()}catch(error){try{OperationDiagnostics?.error?.('hub-library-label-load',error)}catch{}}",
 "  let labelState={labels:[],items:new Map(),available:false};\n  try{labelState=await TextVideoEditerHubLabels.load()}catch(error){try{OperationDiagnostics?.error?.('hub-library-label-load',error)}catch{}}\n  try{const mode=await TextVideoEditerAssetHubOrganization.getStatus(),node=$('#hubLibraryRepositoryMode');if(node){node.dataset.mode=mode.active?'common':'legacy';node.textContent=mode.active?'共通管理：移行済み — 素材の管理情報を共通リポジトリと同期中。素材ファイル本体は従来DBに保存します。':'共通管理：未移行 — 従来の保存方式で動作中です。共通管理は完全バックアップ検証・端末保存確認後の初回移行で有効になります。';}}catch{}",
 "repository mode status")

style = """<style id="tve-v3093-asset-repository-bridge">
.hub-library-repository-mode{padding:2px 0 6px;color:var(--muted);font-size:12px;line-height:1.5}
.hub-library-repository-mode[data-mode="common"]{color:var(--text)}
</style>
"""
source = replace_once(source,"</head>",style+"</head>","repository status style")

for token in ["TextVideoEditerAssetHubOrganization","mergeAssets","mergeFolders","saveAssets","applyFolderDelete","hubLibraryRepositoryMode"]:
    if token not in source:
        raise RuntimeError("V3.0.093 implementation missing " + token)
if source.count('id="hubLibraryRepositoryMode"') != 1:
    raise RuntimeError("Unexpected repository mode status ID count.")
if source.count("3.0.093") != 6:
    raise RuntimeError("Unexpected V3.0.093 version-reference count.")

OUTPUT.write_text(source,encoding="utf-8")
MARKER.unlink()
subprocess.run(["git","add",str(OUTPUT.relative_to(ROOT)),str(MARKER.relative_to(ROOT))],cwd=ROOT,check=True)
if subprocess.run(["git","diff","--cached","--quiet"],cwd=ROOT).returncode == 0:
    raise SystemExit("V3.0.093 generated no staged changes.")
subprocess.run(["git","-c","user.name=github-actions[bot]","-c","user.email=41898282+github-actions[bot]@users.noreply.github.com","commit","-m","Generate TextVideoEditer V3.0.093 asset repository bridge"],cwd=ROOT,check=True)
subprocess.run(["git","push","origin","HEAD:main"],cwd=ROOT,check=True)
print("Created " + OUTPUT.name + " (" + str(len(source)) + " characters).")
